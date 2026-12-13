"""Repeated real Chrome pastes with an independent X11 observer on each display."""
import asyncio
from contextlib import AsyncExitStack
import json
import os
import subprocess

from lab import no_locks, require, run_lab, runtime
from runtime import verify_desktop


def clipboard(thread, display):
    # Ask the X server from a separate process. Keep all bytes local.
    env = dict(os.environ, DISPLAY=display, XAUTHORITY=str(runtime(thread) / "Xauthority"))

    def get(target):
        return subprocess.check_output(["xclip", "-o", "-selection", "clipboard", "-target", target],
                                       stderr=subprocess.DEVNULL, env=env, timeout=5)

    metadata = {"TARGETS", "TIMESTAMP", "MULTIPLE", "SAVE_TARGETS", "INCR",
                "DELETE", "INSERT_SELECTION", "INSERT_PROPERTY"}
    return {k: get(k) for k in get("TARGETS").decode().splitlines() if k not in metadata}


def restored(thread, display, saved):
    current = clipboard(thread, display)
    require(saved and all(current.get(k) == v for k, v in saved.items()), "lost clipboard target")


async def prepare(lab, session, thread, marker):
    await lab.ask(session, f"""
import json
p = browser()
p.set_content('<div contenteditable><strong>{marker}</strong></div><textarea></textarea>')
p.bring_to_front()
source = p.locator('div')
source.focus()
source.press('Control+a')
source.press('Control+c')
target = p.locator('textarea')
target.focus()
p.evaluate('''() => {{
  for (const name of ['keydown','paste','beforeinput','input','blur']) {{
    addEventListener(name, e => {{
      if (!e.isTrusted || (name === 'keydown' && e.key !== 'v')) return
      seen[name]++
      if (name === 'keydown') seen.start = performance.now()
      if (name === 'paste' && window.read) seen.data = e.clipboardData.getData('text/plain')
      if (name === 'beforeinput') {{
        seen.ready = Math.round(performance.now() - seen.start)
        seen.text = e.data
      }}
    }}, true)
  }}
}}''')""")
    display, _ = verify_desktop(lab.release, thread, chrome=True)
    lab.observe(thread)
    saved = clipboard(thread, display)
    require(saved.get("UTF8_STRING") == marker.encode() and b"<strong" in saved.get("text/html", b""),
            "missing rich copy")
    return display, saved


async def paste(lab, session, cycle, index, step):
    text = f"Édition {cycle}/{index} 行 {step}"
    reply = await lab.ask(session, f"""
target.fill('')
target.focus()
p.evaluate('''read => {{
  window.read = read
  window.seen = {{keydown:0, paste:0, beforeinput:0, input:0, blur:0, ready:0, data:null, text:null}}
}}''', {bool(step % 2)!r})
paste_text({text!r})
log(json.dumps([target.input_value(), p.evaluate('document.hasFocus() && document.activeElement.tagName === "TEXTAREA"'),
                p.evaluate('seen')]))""")
    actual, focused, events = json.loads(reply)
    counts = [events[k] for k in ("keydown", "paste", "beforeinput", "input", "blur")]
    if (actual != text or not focused or counts != [1, 1, 1, 1, 0] or events["text"] != text or
            events["data"] != (text if step % 2 else None)):
        lab.event("wrong-input", cycle=cycle, index=index, step=step, exact=int(actual == text),
                  blank=int(not actual), focus=int(focused), down=counts[0], paste=counts[1],
                  before=counts[2], entered=counts[3], blur=counts[4], ready=events["ready"])
        return False
    return True


async def test(lab):
    threads = [lab.new("copy") for _ in range(4)]
    correct = 0
    for cycle in range(3):
        async with AsyncExitStack() as stack:
            sessions, copies = [], {}
            for i, thread in enumerate(threads):
                session = await stack.enter_async_context(lab.connect(thread, AGENT_DESKTOP_MAX="4"))
                sessions.append(session)
                copies[thread] = await prepare(lab, session, thread, f"Shipment {cycle}/{i} · 東京")
            for step in range(100):
                correct += sum(await asyncio.gather(*(paste(lab, s, cycle, i, step)
                                                       for i, s in enumerate(sessions))))
                for thread in threads:
                    restored(thread, *copies[thread])
        for thread in threads:
            no_locks(thread)
            restored(thread, *copies[thread])
            lab.stop(thread)
        lab.event("copies", cycle=cycle, total=(cycle+1)*400, correct=correct)
    require(correct == 1200, "missing, duplicated or wrong input")


if __name__ == "__main__":
    run_lab(test, "transfers")
