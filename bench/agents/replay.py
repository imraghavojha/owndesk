#!/usr/bin/env python3
"""Replay fixed tool requests in real Codex processes without inference or credentials."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from functools import partial
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import itertools
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time

import workloads

CODEX = shutil.which("codex")
WORK_TOOL = Path(__file__).resolve().parents[2] / "bin/agent-work"
HOOK_SHA256 = "c35fb8f76ca2529f488f0c5b0b31ff2fa9b2f818a39b0c5d84ca1183a1fad9d2"
clock = time.perf_counter


def ms(seconds):
    return round(seconds * 1000, 3)


def request_item(index, code, profile, task):
    if profile == "work":
        name = "python" if task == "analysis" else "shell"
        tool = dict(namespace="mcp__work", name=name, arguments=json.dumps(dict(code=code)))
    else:
        if task == "analysis":
            code = f"python3 - <<'PY'\n{code}\nPY"
        tool = dict(name="exec_command", arguments=json.dumps(dict(cmd=code, yield_time_ms=10000)))
    return dict(type="function_call", call_id=f"call_{index}", **tool)


def grade(output, expected, shell=False):
    if isinstance(output, str):
        head, _, result = output.partition("Output:\n")
        ok = "Process exited with code 0\n" in head
    else:
        result = "".join(part.get("text", "") for part in output[1:])
        ok = len(output) >= 2
        if shell:
            status, _, result = result.partition("\n")
            ok = ok and status == "exit 0"
    return ok and result.strip() == str(expected), len(result.encode())


class Replay(BaseHTTPRequestHandler):
    """Serve one response per call. Stop timing as soon as the next request arrives."""
    def log_message(self, *args):
        pass

    def do_POST(self):
        run = self.server
        arrived = clock()
        raw = self.rfile.read(int(self.headers["Content-Length"]))
        if self.headers.get("Content-Encoding") == "zstd":
            raw = subprocess.check_output(["zstd", "-qd"], input=raw, timeout=10)
        request = json.loads(raw)
        i = run.index
        if i == 0:
            run.first = arrived
        else:
            name, _, expected = run.steps[i - 1]
            reply = next(x for x in reversed(request["input"]) if x["type"] == "function_call_output")
            if reply["call_id"] != f"call_{i - 1}":
                raise ValueError("unexpected call ID")
            shell = run.profile == "work" and run.task == "coding"
            ok, size = grade(reply["output"], expected, shell)
            if not ok:
                print(f"{run.profile}/{name}: {str(reply['output'])[:500]}", file=sys.stderr)
            run.calls.append(dict(name=name, ms=ms(arrived - run.sent), ok=ok, bytes=size))
        if i < len(run.steps):
            item = request_item(i, run.steps[i][1], run.profile, run.task)
        else:
            item = dict(type="message", role="assistant", content=[dict(type="output_text", text="DONE")])
        item.update(id=f"item_{i}", status="completed")
        run.index += 1
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()

        def event(kind, **fields):
            data = json.dumps(dict(type="response." + kind, **fields)).encode()
            self.wfile.write(b"data: " + data + b"\n\n")

        event("created", response=dict(id=f"resp_{i}", status="in_progress"))
        run.sent = clock()
        event("output_item.done", output_index=0, item=item)
        event("completed", response=dict(id=f"resp_{i}", status="completed", output=[item]))


def client(server, hook):
    sandbox = server.sandbox
    args = [CODEX, "exec", "--skip-git-repo-check", "--ephemeral", "--no-read-memories",
            "--no-subagents", "--ignore-user-config", "--sandbox", sandbox, "--json",
            "--model", "gpt-6.3-astra", "-c", 'approval_policy="never"', "-c", 'model_provider="loopback"',
            "-c", 'model_providers.loopback={name="Fixture",wire_api="responses",'
            f'base_url="http://127.0.0.1:{server.server_port}/v1",request_max_retries=0,stream_max_retries=0}}']
    for feature in ("apps", "plugins", "browser_use", "image_generation", "mcp_connection_sharing"):
        args.extend(["--disable", feature])
    if server.profile == "work":
        command = [str(WORK_TOOL)]
        if sandbox != "danger-full-access":
            command = [CODEX, "sandbox", "-c", f'sandbox_mode="{sandbox}"', "--", *command]
        args.extend(["-c", f'mcp_servers.work={{command={json.dumps(command[0])},args={json.dumps(command[1:])},'
                     'default_tools_approval_mode="approve",required=true,startup_timeout_sec=30}'])
    if server.profile == "t3os":
        args.extend(["-c", "features.shell_snapshot=false", "-c",
                     f'shell_environment_policy.set={{BASH_ENV={json.dumps(str(hook))},T3OS_AGENT="codex"}}'])
    return [*args, "Run the local test steps and finish."]


def session(home, hook, profile, task, seed, barrier, full):
    root = home / f"work-{seed}"
    root.mkdir(parents=True)
    (home / ".codex").mkdir(exist_ok=True)
    for name in (".profile", ".bashrc"):
        rc = Path("/etc/skel") / name
        if rc.exists():
            shutil.copy(rc, home)
    env = dict(HOME=str(home), CODEX_HOME=str(home / ".codex"), LANG="C.UTF-8",
               PATH="/usr/local/bin:/usr/bin:/bin", SHELL="/bin/bash", USER=os.environ["USER"])
    with HTTPServer(("127.0.0.1", 0), Replay) as server:
        server.index, server.calls = 0, []
        server.profile, server.task = profile, task
        server.sandbox = "read-only" if task == "analysis" else "workspace-write"
        if full:
            server.sandbox = "danger-full-access"
        if seed is None:
            server.steps = []
        elif task == "analysis":
            server.steps = list(workloads.analysis(root, seed, full))
        else:
            server.steps = list(workloads.coding(root, seed))
        cmd = client(server, hook)
        thread = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        try:
            barrier.wait(timeout=30)
            start = clock()
            proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True,
                                  cwd=root, env=env, timeout=180)
            end = clock()
        finally:
            server.shutdown()
            thread.join()
        if proc.returncode or len(server.calls) != len(server.steps):
            raise RuntimeError(f"invalid {profile} replay ({proc.returncode}): {proc.stderr[-500:]!r}")
        if task == "coding" and seed is not None:
            workloads.verify(root)
        return start, end, dict(seed=seed, startup_ms=ms(server.first - start),
                                total_ms=ms(end - start), calls=server.calls)


def cpu():
    # Count the whole cohort, including sandboxes whose client has already exited.
    path = Path("/proc/self/cgroup").read_text().strip().removeprefix("0::")
    scope = Path("/sys/fs/cgroup" + path)
    deadline = clock() + 5
    while (scope / "cgroup.procs").read_text().split() != [str(os.getpid())]:
        if clock() > deadline:
            raise RuntimeError("run in a dedicated cgroup with systemd-run --user --scope")
        time.sleep(.01)
    usage = dict(line.split() for line in (scope / "cpu.stat").read_text().splitlines())
    return int(usage["usage_usec"]) / 1e6


def cohort(folder, hook, profile, seed, args):
    agents = args.agents
    baseline = []
    ready = threading.Barrier(agents, action=lambda: baseline.append(cpu()))
    with ThreadPoolExecutor(agents) as pool:
        run = partial(session, hook=hook, profile=profile, task=args.task,
                      barrier=ready, full=args.full_access)
        futures = [pool.submit(run, folder / str(i), seed=None if seed is None else seed + i)
                   for i in range(agents)]
        starts, ends, sessions = zip(*(job.result() for job in futures))
        cost = ms(cpu() - baseline[0])
    return dict(task=args.task, profile=profile, agents=agents, seed=seed,
                full=args.full_access, fresh=args.fresh, wall_ms=ms(max(ends) - min(starts)),
                cpu_ms=cost, sessions=sessions)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--t3os", type=Path, required=True, help="T3 OS v0.0.8 checkout")
    parser.add_argument("--task", choices=["analysis", "coding"], default="analysis")
    parser.add_argument("--agents", type=int, default=1, choices=[1, 2, 4])
    parser.add_argument("--rounds", type=int, default=6)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--fresh", action="store_true", help="use a new Codex home in every round")
    parser.add_argument("--full-access", action="store_true",
                        help="run without client sandboxing on disposable test machines only")
    args = parser.parse_args()
    hook = args.t3os.resolve() / "stick/root/usr/local/lib/t3os/agent-shell.sh"
    if not CODEX or args.rounds < 1 or hashlib.sha256(hook.read_bytes()).hexdigest() != HOOK_SHA256:
        parser.error("need Codex, at least one round and the pinned T3 OS hook")
    profiles = ["t3os", "shell", "work"]
    orders = itertools.cycle(itertools.permutations(profiles))
    passed = True
    with tempfile.TemporaryDirectory(dir=Path.home()) as tmp:
        if not args.fresh:
            for profile in profiles:
                cohort(Path(tmp) / profile, hook, profile, None, args)
        for i in range(args.rounds):
            seed = args.seed + i * args.agents
            for profile in next(orders):
                folder = Path(tmp) / profile
                if args.fresh:
                    folder /= str(i)
                result = cohort(folder, hook, profile, seed, args)
                print(json.dumps(result), flush=True)
                passed &= all(c["ok"] for s in result["sessions"] for c in s["calls"])
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
