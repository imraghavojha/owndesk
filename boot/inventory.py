"""Capture a small allowlist of whole-guest facts before copying the agent tools."""
import importlib.util, json, os, resource, shutil, subprocess, sys
from pathlib import Path

def cmd(*args):
    return subprocess.check_output(args,stdin=subprocess.DEVNULL,text=True,timeout=40).strip()

def proc(key):
    return int(Path("/proc/sys",key.replace(".","/")).read_text())

tools = """git gh git-lfs curl wget jq rg fdfind fd tmux btop gcc g++ make python python3 pip
unzip bc file column dig time xvfb-run xauth hyperfine convert magick sqlite3 go avahi-daemon
iw ffmpeg ffprobe ps ss ssh tar gzip patch shellcheck node npm pnpm bun uv bwrap codex claude
cargo rustc t3 just delta lazygit tig cloc tokei yt-dlp opencode ccache cmake ninja flock
agent-capacity agent-check owndesk-job""".split()
paths = {"root":"/","home":str(Path.home()),"userdata":str(Path.home()/".t3/userdata"),"tmp":"/tmp"}
controls = ["fs.inotify.max_user_watches","fs.inotify.max_user_instances","vm.max_map_count",
            "kernel.apparmor_restrict_unprivileged_userns","kernel.apparmor_restrict_unprivileged_unconfined"]
modules = "json pathlib sqlite3 re bs4 PIL requests playwright pip venv".split()
os.sync()
mounts={}
for key,path in paths.items():
    if os.path.exists(path):
        mounts[key]=dict(device=os.stat(path).st_dev,fs=cmd("findmnt","-n","-o","FSTYPE","-T",path),
                         used=shutil.disk_usage(path).used,size=shutil.disk_usage(path).total)
print(json.dumps(dict(phase=sys.argv[1],release=os.uname().release, cpus=os.cpu_count(),
        mounts=mounts, sysctl={k:proc(k) for k in controls if Path("/proc/sys",k.replace(".","/")).is_file()},
        limit_nofile=resource.getrlimit(resource.RLIMIT_NOFILE),
        service_nofile=cmd("systemd-run","--user","--wait","--collect","--pipe","--quiet","sh","-c","ulimit -n"),
        memory_kib={k[:-1]:int(v) for k,v,*_ in map(str.split,Path("/proc/meminfo").read_text().splitlines())
                    if k in ("MemTotal:","MemAvailable:","SwapTotal:")},
        packages=sum(s=="installed" for s in cmd("dpkg-query","-W","-f=${db:Status-Status}\\n").splitlines()),
        linger=cmd("loginctl","show-user",os.environ["USER"],"-p","Linger","--value"),
        cli=[p for p in tools if shutil.which(p)],
        modules=[m for m in modules if importlib.util.find_spec(m)])))
