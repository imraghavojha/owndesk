"""Instrument an installed release separately from comparisons. Record only costs and source coordinates."""
import asyncio
from collections import Counter, defaultdict
from contextlib import AsyncExitStack, contextmanager
import hashlib
import json
import os
from pathlib import Path
import random
import re
import resource
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

from bench import action, first, idle, sample, wait_for_color
from isolation import COLORS, PROBE
from lab import HOME, RESULTS, elapsed, require, run_lab
from meter import TICKS, cpu, interval, role, service, snapshot
from report import validate_snapshot
from runtime import DATA, argv, ctl, pids, properties, token, unit, verify_desktop, worker_pid

COORD = HOME / "coordinates"


@contextmanager
def coordinates():
    os.environ["BASH_ENV"] = str(Path(__file__).with_name("timing.sh"))
    ctl("set-environment", f"BASH_ENV={os.environ['BASH_ENV']}")
    try:
        yield
    finally:
        ctl("unset-environment", "BASH_ENV")
        del os.environ["BASH_ENV"]


def cost():
    # Intervals overlap in nested shell functions. Use inclusive times to locate waits, never add them.
    times = defaultdict(list)
    previous = {}
    for line in COORD.read_text().splitlines():
        if not re.fullmatch(r"[0-9.]+ \d+ [a-z.-]+ [a-z_]+ \d+", line):
            continue
        stamp, pid, source, func, n = line.split()
        if source not in ("agent-desktop", "session", "common.sh", "chrome-launch", "handoff.sh"):
            continue
        if pid in previous:
            then, label = previous[pid]
            times[label].append((float(stamp)-then)*1000)
        previous[pid] = float(stamp), f"{source}/{func}/{n}"
    require(len(times) >= 50, "trace missing")
    return {k: [len(v), round(sum(v), 3), round(max(v), 3)]
            for k, v in sorted(times.items(), key=lambda item: -sum(item[1]))[:55]}


def mappings(pid):
    """Distinguish anonymous retention from shared objects, fonts and file-backed data."""
    maps = Counter()
    for line in Path(f"/proc/{pid}/smaps").read_text().splitlines():
        if re.match(r"[a-f0-9]+-", line):
            fields = line.split(maxsplit=5)
            path = fields[5] if len(fields) > 5 else ""
            name = path.split("/")[-1]
            if not path or path.startswith("["):
                bucket = "anonymous"
            elif "font" in path.lower() or name.endswith((".otf", ".ttf", ".ttc")):
                bucket = "font"
            elif "icon" in path:
                bucket = "icon"
            elif path.startswith(("/usr/lib/", "/usr/bin/", "/opt/google/")) and re.fullmatch(r"[A-Za-z0-9.+_-]+", name):
                bucket = name
            else:
                bucket = "file"
        elif line.startswith("Pss:"):
            maps[bucket] += int(line.split()[1])
    return dict(maps.most_common(12))


def tree(lab, group, start):
    result = []
    for pid in pids(group):
        try:
            proc = Path(f"/proc/{pid}")
            stat = (proc / "stat").read_text().rsplit(")", 1)[1].split()
            kind = role(pid, argv(pid))
            info = dict(role=kind, start_ms=round((int(stat[19])/TICKS - start)*1000),
                        cpu_ms=round((int(stat[11])+int(stat[12]))*1000/TICKS))
            if kind in ("xfce4-session", "Xtigervnc", "playwright", "worker", "launcher", "xfwm4"):
                info["pss_kib"] = mappings(pid)
            if kind == "worker":
                info["front_pss_kib"] = mappings(int(stat[1]))
            result.append(info)
        except (FileNotFoundError, ProcessLookupError):
            continue
    return sorted(result, key=lambda row: row["start_ms"])


MICRO = """
import json, io, time, statistics, os
from PIL import Image
def measure(f, repeats=8):
    times = []
    for _ in range(repeats):
        start = time.process_time_ns(), time.perf_counter_ns()
        f()
        times.append(((time.process_time_ns()-start[0])/1e6,(time.perf_counter_ns()-start[1])/1e6))
    return [round(statistics.median(col),3) for col in zip(*times)]
def png(level):
    f = io.BytesIO()
    img.save(f, 'PNG', compress_level=level)
    return f.getbuffer().nbytes
img = screenshot()
log(json.dumps(dict(windows=measure(windows), ui=measure(ui,4),
                    pixel=measure(lambda:pyautogui.pixel(640,450)), screen=measure(screenshot),
                    copy=measure(img.tobytes), png6=measure(lambda:png(6)), png1=measure(lambda:png(1)),
                    bytes6=png(6), bytes1=png(1))))
"""


DESKTOP_DEFAULTS = """
import hashlib, json
def properties(channel):
    lines = subprocess.check_output(['xfconf-query', '-c', channel, '-lv'], text=True).splitlines()
    return dict(line.split(None, 1) for line in lines if len(line.split(None, 1)) == 2)
shortcuts = properties("xfce4-keyboard-shortcuts")
wm = properties("xfwm4")
# Compare the effective settings, including all shortcut targets, without writing any values.
counts = {"wm": len(wm), "digest": hashlib.sha256(
    json.dumps([wm, shortcuts], sort_keys=True).encode()).hexdigest()}
for group in ("xfwm4", "commands"):
    def branch(name):
        prefix = f"/{group}/{name}/"
        return {k[len(prefix):]: v for k,v in shortcuts.items() if k.startswith(prefix)}
    defaults, current = branch("default"), branch("custom")
    assert defaults and current.pop("override") == "true" and current == defaults
    counts[group] = len(current)
log(json.dumps(counts))
"""


BROWSER = """
stage = 0
try:
    p = browser()
    stage = 1
    p.goto('data:text/html,<title>check</title><input autofocus>')
    stage = 2
    p.locator('input').focus()
    stage = 3
    paste_text('東京')
    stage = 4
    p.wait_for_function("document.querySelector('input').value == '東京'")
except Exception:
    # Observe only after failure. Never retry the action or emit the field value.
    active = windows().splitlines()[0].lower()
    flags = [-1] * 3
    if stage >= 2:
        try:
            flags = p.evaluate('''() => [+document.hasFocus(),
              +(document.activeElement === document.querySelector('input')),
              +(document.querySelector('input').value.length > 0)]''')
        except Exception:
            pass
    log("browser-step", stage, int('chrome' in active and '[focused]' in active), *flags)
    raise
"""


# Run in fresh interpreters on the real display, after the measured work.
# The module import includes the SDK's schema setup. The worker also binds PyAutoGUI.
IMPORTS = """
import gc, json, sys, time
from ctypes import CDLL
from runpy import run_path

def stamp():
    with open('/proc/self/smaps_rollup') as file:
        pss = next(int(line.split()[1]) for line in file if line.startswith('Pss:'))
    return (pss, time.process_time_ns(), time.perf_counter_ns())

libc = CDLL(None)
before = stamp()
loaded = run_path(sys.argv[1])
if 'initialize_namespace' in loaded:
    loaded['initialize_namespace']()
after = stamp()
gc.collect()
collected = stamp()
libc.malloc_trim(0)
trimmed = stamp()
print(json.dumps(dict(initial_kib=before[0], loaded_kib=after[0],
                      collected_kib=collected[0], trimmed_kib=trimmed[0],
                      collect_ms=round((collected[1]-after[1])/1e6, 3),
                      trim_ms=round((trimmed[1]-collected[1])/1e6, 3),
                      cpu_ms=round((after[1]-before[1])/1e6, 3),
                      wall_ms=round((after[2]-before[2])/1e6, 3))))
"""


async def module_costs(lab, session):
    costs = {}
    for name in ("server", "worker", "accessibility"):
        exe = "/usr/bin/python3" if name == "accessibility" else str(lab.release / "mcp/.venv/bin/python")
        argv = [exe, "-IB", "-c", IMPORTS, str(lab.release / "mcp" / f"{name}.py")]
        result = await lab.ask(session, f"log(subprocess.check_output({argv!r}, text=True, timeout=10))")
        costs[name] = json.loads(result)
    return costs


async def attachment_costs(lab, session, group):
    # Bound the range of PNG reply sizes without changing the desktop or
    # retaining any screenshot. Generate and compare every decoded byte.
    worker = worker_pid(group, lab.release)
    front = int(Path(f"/proc/{worker}/stat").read_text().rsplit(")", 1)[1].split()[1])

    def ticks(pid):
        fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        return int(fields[11]) + int(fields[12])

    def pss(pid):
        with open(f"/proc/{pid}/smaps_rollup") as stream:
            return next(int(line.split()[1]) for line in stream if line.startswith("Pss:"))

    results = []
    for detailed in (False, True):
        size = 1280 * 800 * 3
        data = random.Random(71).randbytes(size) if detailed else bytes(size)
        await lab.ask(session, f"""import random
from PIL import Image
pattern = Image.frombytes("RGB", (1280,800), random.Random(71).randbytes({size}) if {detailed} else bytes({size}))""")
        initial = (pss(front), pss(worker))
        for i in range(12 if sys.argv[2:] == ["frames"] else 5):
            before = ticks(front), ticks(worker), cpu()
            start = time.monotonic()
            answer, image = await lab.ask(session, f"log({i}); display(pattern)", image=True)
            duration = elapsed(start)
            whole_ms = (cpu() - before[2]) * 1000
            front_ms = (ticks(front) - before[0]) * 1000 / TICKS
            worker_ms = (ticks(worker) - before[1]) * 1000 / TICKS
            require(answer == str(i) and image.mode == "RGB" and image.tobytes() == data, "damaged image reply")
            results.append(dict(detailed=detailed, wall_ms=duration, front_ms=front_ms,
                                front_kib=pss(front), worker_kib=pss(worker),
                                front_growth_kib=pss(front)-initial[0], worker_growth_kib=pss(worker)-initial[1],
                                worker_ms=worker_ms, total_ms=round(whole_ms, 3)))
        # Keep the same source image alive. Does a text-only reply free space
        # the worker held while idle after a screenshot?
        await lab.ask(session, "log(0)")
        results[-1].update(front_after_text_kib=pss(front)-initial[0],
                           worker_after_text_kib=pss(worker)-initial[1])
    return results


async def launch_costs(lab, session):
    # Isolate launch helpers from application CPU. Require a focused mapped
    # window, then close it before the next invocation.
    results = []
    for index in range(6):
        title = f"window-{index}"
        path = HOME / f"{title}.txt"
        before = cpu()
        start = time.monotonic()
        out = await lab.ask(session, f"""import resource
def children():
    u = resource.getrusage(resource.RUSAGE_CHILDREN)
    return u.ru_utime + u.ru_stime
prior = children()
w = launch('/usr/bin/python3', {PROBE!r}, {str(path)!r}, '2056ad')
assert {title!r} in w and '[focused]' in w
log((children()-prior)*1000)""")
        results.append(dict(wall_ms=elapsed(start), cpu_ms=round((cpu()-before)*1000, 3),
                            children_ms=round(float(out), 3)))
        await lab.ask(session, f"""pyautogui.hotkey('alt','f4')
end = time.monotonic() + 4
while {title!r} in windows():
    if time.monotonic() >= end:
        raise TimeoutError('window not closed')
    time.sleep(.02)""")
    return results


async def attachment_trials(lab):
    # A fresh MCP connection per allocator setting on the same installed
    # desktop. Don't change the environment of the display or any apps.
    thread = lab.new("frames")
    lab.command(thread, "start")
    group = lab.observe(thread)
    results = {}
    for label, settings in (("default", {}), ("trim", {"MALLOC_TRIM_THRESHOLD_": "65536"}),
                            ("arena", {"MALLOC_ARENA_MAX": "1"})):
        async with lab.connect(thread, **settings) as session:
            await lab.ask(session, f"""import os
assert all(os.environ.get(k) == v for k, v in {settings!r}.items())""")
            verify_desktop(lab.release, thread)
            results[label] = await attachment_costs(lab, session, group)
    lab.stop(thread)
    return results


async def second_minute(threads, groups, mode):
    """One continuous minute with no input, polling or memory walks in the measured interval."""
    def reaper():
        key = "LastTriggerUSecMonotonic"
        return properties("agent-desktop-reaper.timer", key)[key]

    trigger = reaper()
    before = snapshot(threads, groups)
    start = time.monotonic()
    initial = cpu()
    await asyncio.sleep(60)
    spent = cpu() - initial
    duration = time.monotonic() - start
    after = snapshot(threads, groups)
    require(spent >= 0 and duration >= 60, "invalid long idle interval")
    for reading in (before, after):
        validate_snapshot(reading, len(threads), mode)
    return dict(interval(before, after, spent, duration), reaper_fired=trigger != reaper(),
                start_kib=before["pss_kib"], end_kib=after["pss_kib"])


async def idle_windows(lab, mode):
    """Check whether staggered app ages affect measured idle CPU. Keep every display setting."""
    threads = [lab.new("age") for _ in range(4)]
    files = [HOME / (t + ".txt") for t in threads]
    sessions, ready = [], []
    start = time.monotonic()
    async with AsyncExitStack() as stack:
        for thread, color, path in zip(threads, COLORS, files):
            session, _ = await first(lab, stack, thread, mode, len(threads), color, path)
            ready.append(elapsed(start))
            sessions.append(session)
        groups = [lab.observe(t) for t in threads]
        for thread in threads:
            verify_desktop(lab.release, thread, chrome=mode == "chrome")

        async def observe():
            # Two successive 6 s settle + 8 s idle windows start about 6 and
            # 20 seconds after the last input. No polling while observing.
            _, interval = await idle(lab, threads, groups)
            require(interval["cpu_s"] >= 0 and interval["seconds"] >= 8, "invalid idle interval")
            return interval

        sequential = await observe()
        later = await observe()
        # Give every client equally recent activity, including the earliest
        # one launched. Require all four visible acknowledgments and final values.
        times = await asyncio.gather(*(
            action(lab, session, "pyautogui.press('x')" + wait_for_color(color, False), "ack")
            for session, color in zip(sessions, COLORS)))
        last_input = time.monotonic()
        initial = cpu()
        synchronized = await observe()
        settled = await observe()
        # Short windows can land on different Chrome background tasks. Include
        # the full first minute, then independently observe the following one.
        await asyncio.sleep(max(0, last_input + 60 - time.monotonic()))
        first_cpu = cpu() - initial
        duration = time.monotonic() - last_input
        require(first_cpu >= 0 and duration >= 60, "invalid first minute")
        minute = await second_minute(threads, groups, mode)
        for session, path in zip(sessions, files):
            text = (await lab.ask(session, "log(p.locator('input').input_value())")
                    if mode == "chrome" else path.read_text())
            require(text == "éx", "missing or duplicated input")
    for thread in threads:
        lab.stop(thread)
    windows = dict(sequential=sequential, later=later, synchronized=synchronized, settled=settled)
    lab.event("idle-" + mode, **{name: round(v["cpu_s"]*1000, 3) for name, v in windows.items()})
    lab.event("minutes-" + mode, first_ms=round(first_cpu*1000, 3), second_ms=round(minute["cpu_s"]*1000, 3),
              reaper=int(minute["reaper_fired"]))
    return dict(ready_ms=ready, input_ms=times, **windows, first_minute_cpu_s=first_cpu,
                first_minute_s=duration, second_minute=minute)


def stopped_blocks(threads):
    """Break down allocated bytes without exporting names, paths or profile contents."""
    totals = Counter()
    for thread in threads:
        root = DATA / token(thread)
        for directory, _, files in os.walk(root):
            folder = Path(directory)
            parts = folder.relative_to(root).parts
            for name in ["", *files]:
                if parts[:1] != ("chrome",):
                    kind = "desktop"
                elif any("cache" in p.lower() for p in parts):
                    kind = "cache"
                elif parts[-1] == "Sessions":
                    kind = "sessions"
                elif name in ("Preferences", "Secure Preferences", "Local State"):
                    kind = "settings"
                elif name in ("LOG", "LOG.old") or name.endswith(".log"):
                    kind = "logs"
                elif name.endswith(".ldb") or name.startswith("MANIFEST-"):
                    kind = "leveldb"
                elif name.startswith(("History", "Favicons", "Top Sites")):
                    kind = "history"
                else:
                    kind = "other_chrome"
                totals[kind] += (folder / name).lstat().st_blocks * 512
    return totals


async def repeated_profiles(lab):
    # Match the four-browser benchmark through three further restarts of the
    # same profiles. Retain the original first/second-launch cost in the report.
    threads = [lab.new("disk") for _ in range(4)]
    trials = []
    for index in range(4):
        row = dict(plan="profile")
        await sample(lab, threads, "chrome", bool(index), row)
        totals = stopped_blocks(threads)
        require(sum(totals.values()) == row["disk_after"]["data"], "unaccounted profile blocks")
        lab.event("disk", index=index, total_kib=sum(totals.values()) // 1024)
        trials.append(totals)
    return trials


def preference_costs(release, thread):
    # Only this fixture's own stopped synthetic browser. Never read its content into the report.
    path = DATA / token(thread) / "chrome/Default/Preferences"
    rows = []
    for _ in range(5):
        before = path.stat()
        consumed = resource.getrusage(resource.RUSAGE_CHILDREN)
        start = time.monotonic()
        subprocess.run(["python3", release / "lib/chrome-preferences.py", path], check=True, timeout=5)
        ms = elapsed(start)
        now = resource.getrusage(resource.RUSAGE_CHILDREN)
        cpu = now.ru_utime + now.ru_stime - consumed.ru_utime - consumed.ru_stime
        after = path.stat()
        rows.append(dict(ms=ms, cpu_ms=round(1000*cpu, 3), size=after.st_size,
                         replaced=not os.path.samestat(before, after)))
    return rows


def preferences_digest(thread):
    # xfconf-query reports text only. Also compare persisted types, array
    # contents and nested properties independent of XML serialization order.
    def snapshot(node):
        children = [snapshot(p) for p in node]
        if node.get("type") != "array":
            children.sort()
        return sorted(node.attrib.items()), children

    def digest(node):
        return hashlib.sha256(json.dumps(snapshot(node)).encode()).hexdigest()

    xml = DATA / token(thread) / "config/xfce4/xfconf/xfce-perchannel-xml"
    wm = ET.parse(xml / "xfwm4.xml").getroot()
    keys = ET.parse(xml / "xfce4-keyboard-shortcuts.xml").getroot()
    providers = keys.find("property[@name='providers']")
    return dict(wm=digest(wm), keys=digest(keys), providers=digest(providers),
                first_is_wm=providers[0].get("value") == "xfwm4", count=len(providers),
                shortcuts=digest(keys.find("property[@name='xfwm4']")),
                commands=digest(keys.find("property[@name='commands']")))


def wm_costs(lab, stopped):
    """Attribute first-use work. Only copy these XML files from a stopped synthetic desktop."""
    xml = Path("config/xfce4/xfconf/xfce-perchannel-xml")
    source = DATA / token(stopped) / xml
    keys, wm = "xfce4-keyboard-shortcuts.xml", "xfwm4.xml"
    # Compare initializing only the 14 theme-related properties to initializing the full set.
    # Hold bindings and the two application defaults constant in this pair.
    theme_properties = {
        "theme", "button_layout", "title_alignment", "title_font", "double_click_action", "easy_click",
        "frame_opacity", "inactive_opacity", "popup_opacity", "borderless_maximize", "titleless_maximize",
        "show_dock_shadow", "show_frame_shadow", "show_popup_shadow", "use_compositing", "workspace_count",
    }
    tests = dict(fresh=(), keys=(keys,), wm=(wm,), theme=(keys, wm), both=(keys, wm))
    result = []
    for case in [*tests, *reversed(tests)]:
        t = lab.new("startup")
        dest = DATA / token(t) / xml
        start, before, controller = time.monotonic(), cpu(), time.process_time()
        if tests[case]:
            dest.mkdir(parents=True)
            for filename in tests[case]:
                shutil.copyfile(source / filename, dest / filename)
            if case == "theme":
                tree = ET.parse(dest / wm)
                general = tree.find("property[@name='general']")
                general[:] = [p for p in general if p.get("name") in theme_properties]
                require(len(general) == len(theme_properties), "missing theme setting")
                tree.write(dest / wm, encoding="UTF-8", xml_declaration=True)
        lab.command(t, "start")
        duration = elapsed(start)
        cost = cpu() - before + (time.process_time() - controller)
        group = lab.observe(t)
        stamps = properties(unit(t), "ActiveEnterTimestampMonotonic", "InactiveExitTimestampMonotonic")
        result.append(dict(case=case, start_ms=duration, cpu_ms=round(cost*1000, 3),
                           service_ms=round(service(group)["cpu_us"]/1000, 3),
                           activation_ms=(int(stamps["ActiveEnterTimestampMonotonic"]) -
                                          int(stamps["InactiveExitTimestampMonotonic"]))/1000))
        verify_desktop(lab.release, t, worker=False)
        lab.stop(t)
    return result


async def test(lab):
    if sys.argv[2:] == ["frames"]:
        attachments = await attachment_trials(lab)
        with (RESULTS / "profile.jsonl").open("a") as stream:
            print(json.dumps(dict(sha=lab.release.name, attachment_trials=attachments)), file=stream)
        return
    report = {}
    t = lab.new("profile")
    with coordinates():
        for mode in ("fresh", "returning"):
            COORD.write_text("")
            report[mode] = item = {}
            started = time.clock_gettime(time.CLOCK_BOOTTIME)
            start = time.monotonic()
            async with lab.connect(t) as session:
                item["connected_ms"] = elapsed(start)
                require(await lab.ask(session, "log(windows())") == "No app windows.", "unexpected window")
                item["ready_ms"] = elapsed(start)
                verify_desktop(lab.release, t)
                group = lab.observe(t)
                item["startup"] = tree(lab, group, started)
                graphics = str(Path(__file__).with_name("graphics.py"))
                reply = await lab.ask(session, f"""log(subprocess.check_output(
                    ['/usr/bin/python3', '-IB', {graphics!r}], stderr=subprocess.PIPE, text=True, timeout=10))""")
                item["graphics"] = json.loads(reply)
                item["settings"] = json.loads(await lab.ask(session, DESKTOP_DEFAULTS))
                item["guard_ms"] = []
                for _ in range(10):
                    tick = time.monotonic()
                    await lab.ask(session, "log(1)")
                    item["guard_ms"].append(elapsed(tick))
                title = await lab.ask(session, "log(launch('galculator'))")
                require("Galculator" in title, "did not launch")
                item["native"] = json.loads(await lab.ask(session, MICRO))
                tick = time.monotonic()
                await lab.ask(session, BROWSER)
                item["browser_ms"] = elapsed(tick)
                item["chrome"] = json.loads(await lab.ask(session, MICRO))
                item["browser_tree"] = tree(lab, group, started)
                item["imports"] = await module_costs(lab, session)
                if mode == "returning":
                    item["attachments"] = await attachment_costs(lab, session, group)
                    item["launches"] = await launch_costs(lab, session)
            lab.stop(t)
            item["shell_ms"] = cost()
            lab.event(mode, ready_ms=item["ready_ms"], browser_ms=item["browser_ms"])
    report["returning"]["preference_replays"] = preference_costs(lab.release, t)
    report["returning"]["saved"] = preferences_digest(t)
    saved = report["returning"]["saved"]
    lab.event("registered", count=saved["count"], first_is_wm=int(saved["first_is_wm"]))
    results = RESULTS / "profile.jsonl"
    if results.exists():
        reference = json.loads(results.read_text().splitlines()[0])["costs"]
        for mode in report:
            require(report[mode]["graphics"] == reference[mode]["graphics"], "graphics changed")
            require(report[mode]["settings"] == reference[mode]["settings"], "desktop settings changed")
        control = reference["returning"]["saved"]
        lab.event("settings-diff", **{k: int(v != control[k]) for k, v in saved.items()})
        require(saved == control, "saved types changed")
    trials = wm_costs(lab, t)
    attachments = await attachment_trials(lab)
    windows = {mode: await idle_windows(lab, mode) for mode in ("native", "chrome")}
    disk = await repeated_profiles(lab)
    with results.open("a") as stream:
        print(json.dumps(dict(sha=lab.release.name, costs=report, startup_trials=trials,
                              attachment_trials=attachments, idle_windows=windows, disk_bytes=disk)), file=stream)


if __name__ == "__main__":
    run_lab(test, "profile")
