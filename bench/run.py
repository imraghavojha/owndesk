import argparse
import json
import os
from pathlib import Path
from hashlib import sha256
import shutil
import signal
from statistics import median
import subprocess
import tempfile
from threading import Thread
import time
import uuid

from tasks import Task, PROMPTS, serve

ROOT = Path.home()/'.local/lib/owndesk/current'
RESULTS = Path.home()/'.local/state/owndesk-bench.jsonl'
TRACES = Path.home()/'.local/state/owndesk-bench'
CONFIG = {
    'permission': {'*': 'deny', 'desk_python': 'allow'},
    'mcp': {'desk': {'type': 'local', 'command': [
        str(ROOT/'mcp/.venv/bin/python'), '-u', str(ROOT/'mcp/server.py')]}},
}

# Replies that mean owndesk failed, not the model.
BROKEN = ('desktop did not start', 'desktop slots are busy', 'Could not start the desktop',
          'private desktop display is unavailable', 'did not publish a debug endpoint')


def attempt(args, kind):
    task = Task(kind)
    ident = 'bench-'+uuid.uuid4().hex
    env = os.environ.copy()
    for key in ('T3CODE_THREAD_ID', 'AGENT_DESKTOP_ID'):
        env.pop(key, None)
    env['T3CODE_THREAD_ID'] = ident
    row = dict(model=args.model, version=ROOT.resolve().name, task=kind, id=ident,
               requests=task.requests, calls=0, tokens=0, status='infra')
    with tempfile.TemporaryDirectory(prefix='bench-', dir='/tmp') as folder, serve(task) as url:
        env['PWD'] = folder
        env['OPENCODE_CONFIG'] = str(Path(folder, 'opencode.json'))
        Path(folder, 'opencode.json').write_text(json.dumps(CONFIG))
        prompt = (f'Use desk_python with page = browser() (Playwright sync) and log() to visit {url} '
                  +PROMPTS[kind]+' Submit exactly once. Use only the site UI and downloads.')
        start = time.monotonic()
        timeout, error = False, ''

        def monitor():
            nonlocal error
            for line in proc.stderr:
                if 'mcp' in line.lower() and 'level=ERROR' in line and 'desk' in line:
                    error = 'desktop MCP connection failed'
                if 'stream error' in line:
                    error = line.split('error.error=')[-1]
                    if 'usage limit' in error.lower() or 'rate limit' in error.lower():
                        os.killpg(proc.pid, signal.SIGKILL)
                        return

        try:
            proc = subprocess.Popen(['opencode', 'run', '--print-logs', '--dir', folder, '--format', 'json', '--model', args.model, prompt],
                                    cwd=folder, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, start_new_session=True, text=True)
            watcher = Thread(target=monitor, daemon=True)
            watcher.start()
            events = []
            reader = Thread(target=lambda: events.extend(proc.stdout), daemon=True)
            reader.start()
            try:
                proc.wait(timeout=args.seconds)
            except subprocess.TimeoutExpired:
                timeout = True
            finally:
                if proc.poll() is None:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
                watcher.join(2)
                reader.join(2)
        finally:
            row['seconds'] = round(time.monotonic()-start, 1)
            subprocess.run(['agent-desktop', 'stop'], env=dict(env, AGENT_DESKTOP_ID=ident),
                           check=True, stdout=subprocess.DEVNULL)
            token = sha256(ident.encode()).hexdigest()[:12]
            shutil.rmtree(Path.home()/'Downloads/owndesk'/token, ignore_errors=True)
        TRACES.mkdir(parents=True, exist_ok=True)
        trace = TRACES/f'{ident}.txt'
        row['trace'] = str(trace)
        steps = []
        for line in events:
            if not line.startswith('{'):
                continue
            event = json.loads(line)
            part = event.get('part', {})
            if event['type'] == 'error':
                error = error or str(event['error'])
            if event['type'] == 'tool_use':
                row['calls'] += 1
                if part['tool'] != 'desk_python':
                    row['other_tool'] = part['tool']
                state = part['state']
                steps.append(f"## step {row['calls']} {part['tool']} {state['status']}\n"
                             +str(state['input'].get('code', state['input']))
                             +'\n>> '+str(state.get('output') or state.get('error'))[:4000])
                said = str(state.get('error') or state.get('output'))
                error = next((text for text in BROKEN if text in said), error)
            if event['type'] == 'text':
                steps.append('## model says\n'+part['text'])
            if event['type'] == 'step_finish':
                tokens = part.get('tokens') or {}
                row['tokens'] += tokens.get('total') or sum(tokens.get(k, 0) for k in ('input','output','reasoning'))
        if not error and proc.returncode and not timeout:
            error = 'opencode exited '+str(proc.returncode)
        if timeout and not row['calls']:
            error = error or 'timeout before first call'
        reason = ' '.join(error.split())[:240] or (
            'used '+row['other_tool'] if 'other_tool' in row else
            'timeout' if timeout and not task.submits else task.grade())
        trace.write_text('\n\n'.join(steps+[f'## result: {reason}', 'server saw: '+', '.join(task.requests)]))
        if args.trace:
            print(trace.read_text())
        if not error:
            row['status'] = 'pass' if reason == 'pass' else 'fail'
        return dict(row, reason=reason)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model', required=True)
    parser.add_argument('--tasks', default=','.join(PROMPTS))
    parser.add_argument('--tries', type=int, default=3)
    parser.add_argument('--seconds', type=int, default=360)
    parser.add_argument('--trace', action='store_true')
    args = parser.parse_args()
    tasks = args.tasks.split(',')
    if args.tries < 1 or args.seconds < 1 or not set(tasks) <= PROMPTS.keys():
        parser.error('choose known tasks and positive limits')
    rows = []
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    for kind in tasks*args.tries:
        try:
            row = attempt(args, kind)
        except (OSError, subprocess.CalledProcessError, json.JSONDecodeError) as exc:
            row = dict(model=args.model, version=ROOT.resolve().name, task=kind, status='infra', reason=' '.join(str(exc).split())[:200])
        rows.append(row)
        with RESULTS.open('a') as f:
            print(json.dumps(row), file=f)
        if any(s in row['reason'].lower() for s in ('rate limit','429','quota','usage limit')):
            break
    wins = [r for r in rows if r['status'] == 'pass']
    infra = sum(r['status'] == 'infra' for r in rows)
    n = len(rows)-infra
    perfect = [k for k in tasks if sum(r['task']==k for r in wins)==args.tries]
    print(args.model, 'owndesk', ','.join(sorted({r['version'] for r in rows})))
    print(f'{len(wins)}/{n} passed, {infra} infrastructure errors. Perfect:', ', '.join(perfect) or 'none')
    if wins:
        print('Passing medians:', *(f'{k}={median(r[k] for r in wins)}' for k in ('seconds','calls','tokens')))
    if n < 24:
        print('Too few tries to call a difference.')
    print('Even at 24 tries per side only about a 40 percentage point gap is reliable.')
    for row in rows:
        print(row['task'], row['status'], row['reason'], row.get('trace', ''))


if __name__ == '__main__':
    main()
