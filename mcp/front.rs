//! Stdio supervisor for the one Python tool. Only the worker executes agent
//! code. The supervisor owns both process groups and serializes the requests.
use serde_json::{json, Value as Json};
use signal_hook::iterator::Signals;
use std::collections::VecDeque;
use std::env;
use std::ffi::OsString;
use std::fs::{DirBuilder, File, OpenOptions};
use std::io::{self, BufRead, BufReader, BufWriter, Read, Write};
use std::os::fd::{AsFd, AsRawFd};
use std::os::linux::net::SocketAddrExt;
use std::os::unix::net::{SocketAddr, UnixStream};
use std::os::unix::ffi::OsStringExt;
use std::os::unix::fs::{DirBuilderExt, OpenOptionsExt};
use std::os::unix::process::CommandExt;
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::mpsc::{channel, sync_channel, RecvTimeoutError, Sender, SyncSender};
use std::thread;
use std::time::{Duration, Instant};

const PROTOCOL: [&str; 4] = ["2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"];
const RESTARTED: &str = "The desktop was restarted. Open apps and Python variables were reset.";
const RESET: &str = "The Python worker stopped. Python variables were reset.";
const EXITED: &str = "The Python worker exited during the call. Python variables were reset. Check windows() before retrying.";

enum Event {
    Command(Option<Json>),
    Shutdown,
    Flushed,
    Environment(u64, io::Result<(Vec<u8>, Vec<u8>)>),
    Reply(u64, Option<Json>),
}

struct Request {
    id: Json,
    code: String,
    deadline: Instant,
}

struct Active {
    call: Request,
    _batch: File,
    started: bool,
    retried: bool,
}

#[derive(PartialEq)]
enum Handshake {
    New,
    Negotiated,
    Ready,
}

// A pipe and the last input state only make sense for the child that owns them.
enum Process {
    Local(Child),
    Managed(UnixStream),
}

impl Process {
    fn stop(self) {
        match self {
            Self::Local(mut child) => {
                kill_group(child.id());
                let _ = child.wait();
            }
            Self::Managed(mut control) => {
                // Keep batch.lock until the parent has reaped this worker.
                let _ = control.shutdown(std::net::Shutdown::Write);
                let _ = control.read_exact(&mut [0]);
            }
        }
    }
}

struct Worker {
    child: Process,
    writer: SyncSender<Vec<u8>>,
    held: bool,
}

struct Server {
    root: PathBuf,
    python: PathBuf,
    state: PathBuf,
    invalid: String,
    limit: Duration,
    client: Option<File>,
    handshake: Handshake,
    queue: VecDeque<Request>,
    current: Option<Active>,
    worker: Option<Worker>,
    launcher: Option<(Child, Instant)>,
    warming: Option<Child>,
    managed: Option<(UnixStream, UnixStream)>,
    lease: Option<OsString>,
    environment: Vec<(OsString, OsString)>,
    notice: Option<&'static str>,
    epoch: u64,
    events: SyncSender<Event>,
    output: Sender<Json>,
    unflushed: usize,
}

impl Server {
    fn write(&mut self, id: Json, mut response: Json) {
        response["jsonrpc"] = json!("2.0");
        response["id"] = id;
        let _ = self.output.send(response);
        self.unflushed += 1;
    }

    fn reject(&mut self, id: Json, code: i32, message: &str) {
        self.write(id, json!({"error":{"code":code,"message":message}}));
    }

    fn response(&mut self, id: Json, value: Json) {
        let mut body = Json::Null;
        body["result"] = value;
        self.write(id, body);
    }

    fn error(&mut self, id: Json, text: &str) {
        self.response(
            id,
            json!({"content":[{"type":"text", "text":text}], "isError":true}),
        );
    }
}

fn kill_group(pid: u32) {
    // Only processes spawned by this front in a fresh process group.
    unsafe {
        libc::kill(-(pid as i32), libc::SIGKILL);
    }
}

// EOF is not proof of exit. Wait off the supervisor thread without reaping:
// until the owner calls Child::wait the PID cannot be reused for another child.
fn await_exit(pid: u32) -> io::Result<()> {
    let mut status = std::mem::MaybeUninit::uninit();
    loop {
        if unsafe {
            libc::waitid(
                libc::P_PID,
                pid,
                status.as_mut_ptr(),
                libc::WEXITED | libc::WNOWAIT,
            )
        } == 0
        {
            return Ok(());
        }
        let error = io::Error::last_os_error();
        if error.kind() != io::ErrorKind::Interrupted {
            return Err(error);
        }
    }
}

impl Server {
    fn lock(&self, name: &str, operation: i32) -> io::Result<File> {
        let file = OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .mode(0o600)
            .custom_flags(libc::O_NOFOLLOW)
            .open(self.state.join(name))?;
        if unsafe { libc::flock(file.as_raw_fd(), operation) } < 0 {
            return Err(io::Error::last_os_error());
        }
        Ok(file)
    }

    fn command(&mut self, message: Json) {
        let method = message["method"].as_str();
        if method.is_none() || message["jsonrpc"] != "2.0" {
            return self.reject(Json::Null, -32600, "Invalid request");
        }
        let params = &message["params"];
        let Some(id) = message.get("id").cloned() else {
            if method == Some("notifications/initialized")
                && self.handshake == Handshake::Negotiated
            {
                self.handshake = Handshake::Ready;
            } else if method == Some("notifications/cancelled") {
                let target = &params["requestId"];
                if self.current.as_ref().is_some_and(|r| r.call.id == *target) {
                    self.stop(true);
                    self.current.take();
                } else if let Some(i) = self.queue.iter().position(|r| r.id == *target) {
                    self.queue.remove(i);
                } else {
                    return;
                }
                self.reject(target.clone(), -32800, "Request cancelled");
            }
            return;
        };
        if !id.is_string() && !id.is_i64() && !id.is_u64() {
            return self.reject(Json::Null, -32600, "Invalid request id");
        }
        if self.current.as_ref().is_some_and(|r| r.call.id == id)
            || self.queue.iter().any(|r| r.id == id)
        {
            return self.reject(id, -32600, "Duplicate request id");
        }
        if message.get("params").is_some_and(|p| !p.is_object()) {
            return self.reject(id, -32602, "Invalid request parameters");
        }
        match method.unwrap() {
            "ping" => self.response(id, json!({})),
            "initialize" if self.handshake == Handshake::New => {
                let requested = params["protocolVersion"].as_str();
                if requested.is_none()
                    || !params["clientInfo"].is_object()
                    || !params["capabilities"].is_object()
                {
                    return self.reject(id, -32602, "Invalid initialization");
                }
                self.handshake = Handshake::Negotiated;
                self.response(
                    id,
                    json!({
                        "protocolVersion":requested.filter(|v| PROTOCOL.contains(v)).unwrap_or(PROTOCOL[3]),
                        "capabilities":{"tools":{"listChanged":false},"experimental":{}},
                        "serverInfo":{"name":"pyautogui","version":"1.0.0"}
                    }),
                );
            }
            _ if self.handshake != Handshake::Ready => {
                self.reject(id, -32600, "Initialize the MCP session first")
            }
            "tools/list" => {
                let tool: Json = serde_json::from_str(include_str!("tool.json")).unwrap();
                self.response(id, json!({"tools":[tool]}));
            }
            "tools/call" => {
                let args = &params["arguments"];
                if params["name"] != "python" {
                    self.error(
                        id,
                        &format!("Unknown tool: {}", params["name"].as_str().unwrap_or("")),
                    );
                } else if args.as_object().map(|obj| obj.len()) != Some(1)
                    || !args["code"].is_string()
                {
                    self.error(
                        id,
                        "Input validation error: expected exactly one string argument 'code'.",
                    );
                } else {
                    self.queue.push_back(Request {
                        id,
                        code: args["code"].as_str().unwrap().into(),
                        deadline: Instant::now() + self.limit,
                    });
                }
            }
            _ => self.reject(id, -32601, "Method not found"),
        }
    }

    fn begin(&mut self, call: Request) {
        if !self.invalid.is_empty() {
            return self.error(call.id, &self.invalid.clone());
        }
        if Instant::now() >= call.deadline {
            return self.error(
                call.id,
                "An earlier call was still running, so this one did not start. Retry the call.",
            );
        }
        let batch = DirBuilder::new()
            .recursive(true)
            .mode(0o700)
            .create(&self.state)
            .and_then(|_| self.lock("batch.lock", libc::LOCK_EX | libc::LOCK_NB));
        match batch {
            Err(_) => self.error(
                call.id,
                "The desktop is busy. Retry after the current batch or takeover.",
            ),
            Ok(batch) => {
                self.current = Some(Active {
                    call,
                    _batch: batch,
                    started: false,
                    retried: false,
                });
                self.submit();
            }
        }
    }

    fn fail(&mut self, reason: &str) {
        let id = self.current.take().unwrap().call.id;
        self.error(id, reason);
    }

    fn submit(&mut self) {
        if let Some(worker) = &self.worker {
            let mut frame =
                serde_json::to_vec(&json!({"code":self.current.as_ref().unwrap().call.code}))
                    .unwrap();
            frame.push(b'\n');
            if worker.writer.try_send(frame).is_err() {
                self.lost();
            }
            return;
        }
        let cmd = Command::new(self.root.with_file_name("bin").join("agent-desktop"))
            .arg("_env")
            .arg(self.state.file_name().unwrap_or_default())
            .env_remove("AGENT_DESKTOP_ID")
            .process_group(0)
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn();
        match cmd {
            Ok(mut child) => {
                // Retain ownership until the supervisor reaps the process.
                // An old completion must never let us signal a reused PID.
                let mut stdout = child.stdout.take().unwrap();
                let mut stderr = child.stderr.take().unwrap();
                let pid = child.id();
                self.launcher = Some((child, Instant::now() + Duration::from_secs(55)));
                // Import the interpreter and X11 libraries in parallel with
                // allocation. No environment or code until _env succeeds.
                self.managed = self.connect_factory().ok();
                if self.managed.is_none() {
                    self.warming = Command::new(&self.python)
                        .env_clear()
                        .arg("-IBu")
                        .arg(self.root.join("worker.py"))
                        .arg("preload")
                        .process_group(0)
                        .stdin(Stdio::piped())
                        .stdout(Stdio::piped())
                        .spawn()
                        .ok();
                }
                self.epoch += 1;
                let epoch = self.epoch;
                let sender = self.events.clone();
                thread::spawn(move || {
                    let errors = thread::spawn(move || {
                        let mut buf = Vec::new();
                        stderr.read_to_end(&mut buf).map(|_| buf)
                    });
                    let mut buf = Vec::new();
                    let env = stdout.read_to_end(&mut buf);
                    let err = errors.join().unwrap();
                    let _ = sender.send(Event::Environment(
                        epoch,
                        await_exit(pid).and(env).and_then(|_| err.map(|e| (buf, e))),
                    ));
                });
            }
            Err(e) => self.fail(&e.to_string()),
        }
    }

    fn connect_factory(&self) -> io::Result<(UnixStream, UnixStream)> {
        let rev = self.root.parent().and_then(|p| p.file_name()).unwrap_or_default().to_string_lossy();
        let uid = unsafe { libc::getuid() };
        let mut control = UnixStream::connect(format!("/run/user/{uid}/owndesk-workers-{rev}.sock"))?;
        control.set_read_timeout(Some(Duration::from_secs(2)))?;
        let parent = trusted_peer(&control, &format!("owndesk-workers-{rev}"))?;
        // Linux autobinds a NUL followed by five hex digits.
        let mut address = [0; 5];
        control.read_exact(&mut address)?;
        let data = UnixStream::connect_addr(&SocketAddr::from_abstract_name(address)?)?;
        if trusted_peer(&data, &format!("owndesk-workers-{rev}"))? != parent {
            return Err(io::Error::other("Worker manager changed"));
        }
        let mut ack = [0];
        control.read_exact(&mut ack)?;
        if ack != *b"+" {
            return Err(io::Error::other("Worker manager rejected request"));
        }
        Ok((control, data))
    }

    fn python(&self) -> Command {
        let mut cmd = Command::new(&self.python);
        cmd.env_clear()
            .envs(self.environment.iter().map(|(k, v)| (k, v)))
            .arg("-Bu")
            .arg(self.root.join("worker.py"))
            .process_group(0);
        cmd
    }

    fn launch(&mut self, result: io::Result<(Vec<u8>, Vec<u8>)>) -> io::Result<()> {
        let (stdout, stderr) = result.map_err(|e| {
            self.stop(false);
            e
        })?;
        let status = self.launcher.take().unwrap().0.wait()?;
        if !status.success() {
            self.stop(false);
            return Err(io::Error::other(String::from_utf8_lossy(&stderr).trim()));
        }
        if self.client.is_none() {
            self.client = Some(self.lock("client.lock", libc::LOCK_SH)?);
        }
        self.environment.clear();
        let mut lease = None;
        for pair in stdout.split(|&c| c == 0) {
            let Some(i) = pair.iter().position(|&c| c == b'=') else {
                continue;
            };
            let k = OsString::from_vec(pair[..i].to_vec());
            if k == "_" || k == "PWD" || k == "OLDPWD" || k == "SHLVL" {
                continue;
            }
            let v = OsString::from_vec(pair[i + 1..].to_vec());
            if k == "AGENT_DESKTOP_LEASE_ID" {
                lease = Some(v.clone())
            }
            self.environment.push((k, v));
        }
        if lease.is_none() {
            return Err(io::Error::other("Missing desktop lease"));
        }
        let mut header = Vec::new();
        if self.warming.is_some() || self.managed.is_some() {
            // Length prefix, then the NUL-delimited environment. Preserve
            // arbitrary Unix path bytes and exclude shell bookkeeping.
            header.extend_from_slice(&[0; 8]);
            for (k, v) in &self.environment {
                header.extend_from_slice(k.as_encoded_bytes());
                header.push(b'=');
                header.extend_from_slice(v.as_encoded_bytes());
                header.push(0);
            }
            let size = (header.len() - 8) as u64;
            header[..8].copy_from_slice(&size.to_be_bytes());
        }
        type Pipes = (Process, Box<dyn Read + Send>, Box<dyn Write + Send>);
        let (worker, stdout, mut stdin): Pipes = if let Some((control, data)) = self.managed.take() {
            (Process::Managed(control), Box::new(data.try_clone()?), Box::new(data))
        } else {
            let mut local = match self.warming.take() {
                Some(child) => child,
                None => self.python().stdin(Stdio::piped()).stdout(Stdio::piped()).spawn()?,
            };
            let output = local.stdout.take().unwrap();
            let input = local.stdin.take().unwrap();
            (Process::Local(local), Box::new(output), Box::new(input))
        };
        if self.lease.is_some() && lease != self.lease {
            self.notice = Some(RESTARTED)
        }
        self.lease = lease;
        // A suspended worker may block a write larger than its pipe.
        // The supervisor must remain available for deadlines, pings and cancellation.
        let (write, requests) = sync_channel::<Vec<u8>>(1);
        thread::spawn(move || {
            if stdin.write_all(&header).is_err() {
                return;
            }
            drop(header);
            while let Ok(frame) = requests.recv() {
                if stdin.write_all(&frame).is_err() {
                    break;
                }
            }
        });
        self.worker = Some(Worker {
            child: worker,
            writer: write,
            held: false,
        });
        let sender = self.events.clone();
        let epoch = self.epoch;
        thread::spawn(move || {
            let mut answers = BufReader::new(stdout);
            let mut buf = Vec::new();
            while let Ok(1..) = answers.read_until(b'\n', &mut buf) {
                if buf.last() != Some(&b'\n') {
                    break;
                }
                let Ok(reply) = serde_json::from_slice(&buf) else {
                    break;
                };
                if sender.send(Event::Reply(epoch, Some(reply))).is_err() {
                    return;
                }
                buf.clear();
                if buf.capacity() > 65536 {
                    buf = Vec::new()
                }
            }
            let _ = sender.send(Event::Reply(epoch, None));
        });
        self.submit();
        Ok(())
    }

    fn stop(&mut self, recover: bool) {
        self.epoch += 1;
        if let Some((control, _)) = self.managed.take() {
            Process::Managed(control).stop();
        }
        if let Some(mut child) = self.warming.take() {
            kill_group(child.id());
            let _ = child.wait();
        }
        if let Some((mut launcher, _)) = self.launcher.take() {
            kill_group(launcher.id());
            let _ = launcher.wait();
        }
        if let Some(Worker { child, .. }) = self.worker.take() {
            child.stop();
            self.notice = Some(RESET);
            if recover {
                if let Ok(mut child) = self
                    .python()
                    .arg("release")
                    .stdin(Stdio::null())
                    .stdout(Stdio::null())
                    .stderr(Stdio::null())
                    .spawn()
                {
                    let limit = Instant::now() + Duration::from_secs(5);
                    while let Ok(None) = child.try_wait() {
                        if Instant::now() >= limit {
                            let _ = child.kill();
                            let _ = child.wait();
                            break;
                        }
                        thread::sleep(Duration::from_millis(5));
                    }
                }
            }
        }
    }

    fn interrupt(&mut self) {
        // An idle worker can die between a keyDown and the next batch.
        // Only recover under our own batch lock. The recovery worker
        // checks the original lease and human control again before X input.
        let idle_lock = if self.current.is_none() && self.worker.as_ref().is_some_and(|w| w.held) {
            self.lock("batch.lock", libc::LOCK_EX | libc::LOCK_NB).ok()
        } else {
            None
        };
        self.stop(self.current.is_some() || idle_lock.is_some());
    }

    fn lost(&mut self) {
        let started = self.current.as_ref().is_some_and(|r| r.started);
        self.interrupt();
        if let Some(active) = &mut self.current {
            if started {
                self.notice = None;
                self.fail(EXITED);
            } else if active.retried {
                self.fail("The private desktop changed again while attaching. Retry the call.");
            } else {
                active.retried = true;
                self.submit();
            }
        }
    }

    fn reply(&mut self, mut msg: Json) {
        if self.current.is_none() || msg["stale"] == true {
            return self.lost();
        }
        if msg["started"] == true {
            self.current.as_mut().unwrap().started = true;
            return;
        }
        if !msg["text"].is_string() || !msg["error"].is_boolean() || !msg["images"].is_array() {
            return self.lost();
        }
        if let Some(held) = msg["held"].as_bool() {
            self.worker.as_mut().unwrap().held = held;
        }
        let mut text = msg["text"].as_str().unwrap().to_string();
        if let Some(notice) = self.notice.take() {
            text = format!("{notice}\n{text}");
        }
        let mut content = Vec::new();
        if !text.is_empty() {
            content.push(json!({"type":"text","text":text}));
        }
        if let Some(images) = msg["images"].as_array_mut() {
            for image in images {
                let mut block = json!({"type":"image","mimeType":"image/png"});
                block["data"] = image.take();
                content.push(block);
            }
        }
        let mut body = json!({"isError":msg["error"]});
        body["content"] = Json::Array(content);
        let id = self.current.take().unwrap().call.id;
        self.response(id, body);
    }

    fn timeout(&mut self) {
        let attaching = self.launcher.is_some();
        self.stop(true);
        self.notice = None;
        let secs = self.limit.as_secs_f64();
        if attaching {
            let secs = secs.min(55.0);
            self.fail(&format!(
                "The desktop did not start within {secs} s. Retry the call."
            ));
        } else {
            self.fail(&format!("The call ran longer than {secs} s and was stopped. Python variables were reset. The desktop and its apps are still running. Split long waits across calls."));
        }
    }
}

fn trusted_peer(socket: &UnixStream, unit: &str) -> io::Result<i32> {
    let mut cred: libc::ucred = unsafe { std::mem::zeroed() };
    let mut len = std::mem::size_of_val(&cred) as libc::socklen_t;
    let result = unsafe {
        libc::getsockopt(
            socket.as_raw_fd(),
            libc::SOL_SOCKET,
            libc::SO_PEERCRED,
            (&mut cred as *mut libc::ucred).cast(),
            &mut len,
        )
    };
    if result != 0 || cred.uid != unsafe { libc::getuid() } {
        return Err(io::Error::other("Unexpected socket owner"));
    }
    let group = std::fs::read_to_string(format!("/proc/{}/cgroup", cred.pid))?;
    if !group.trim().ends_with(&format!("/agent-desktops.slice/{unit}.service")) {
        return Err(io::Error::other("Unexpected manager service"));
    }
    Ok(cred.pid)
}

// Bridge the existing service to an already-running manager. On rejection
// before acknowledgement, replace this process with the standalone helper.
// Once accepted never replay the operation, even on a broken connection.
fn pool() -> io::Result<()> {
    let mut args = env::args_os().skip(2);
    let path = args.next().unwrap_or_default();
    let op = args.next().unwrap_or_default();
    let token = args.next().unwrap_or_default();
    let request = format!("{} {}\n", op.to_string_lossy(), token.to_string_lossy());
    let connect = || -> io::Result<UnixStream> {
        let mut conn = UnixStream::connect(&path)?;
        let unit = std::path::Path::new(&path).file_stem().unwrap_or_default();
        trusted_peer(&conn, &unit.to_string_lossy())?;
        conn.set_read_timeout(Some(Duration::from_secs(4)))?;
        conn.write_all(request.as_bytes())?;
        let mut ack = [0];
        conn.read_exact(&mut ack)?;
        if ack != *b"+" {
            return Err(io::Error::other("Manager rejected request"));
        }
        Ok(conn)
    };
    let mut conn = match connect() {
        Ok(conn) => conn,
        Err(_) => {
            if let Some(program) = args.next() {
                return Err(Command::new(program).args(args).exec());
            }
            std::process::exit(75)
        }
    };
    if op == "serve" {
        conn.set_read_timeout(None)?;
        let mut buf = [0; 512];
        loop {
            let n = conn.read(&mut buf)?;
            if n == 0 {
                return Ok(());
            }
            io::stdout().write_all(&buf[..n])?;
            io::stdout().flush()?;
        }
    }
    let mut reply = String::new();
    conn.take(4096).read_to_string(&mut reply)?;
    if op == "clean" {
        if reply != "done\n" {
            return Err(io::Error::other("Incomplete cleanup"));
        }
    } else if !reply.ends_with('\n') {
        return Err(io::Error::other("Incomplete manager reply"));
    } else {
        print!("{reply}");
    }
    Ok(())
}

fn main() -> io::Result<()> {
    if env::args_os().nth(1).as_deref() == Some(std::ffi::OsStr::new("--pool")) {
        return pool();
    }
    // Keep large frame buffers out of the persistent heap. Respect operator settings.
    if !env::vars_os()
        .any(|(k, _)| k == "GLIBC_TUNABLES" || k.to_string_lossy().starts_with("MALLOC_"))
    {
        unsafe {
            libc::mallopt(libc::M_MMAP_THRESHOLD, 1 << 20);
        }
    }
    let (send, recv) = sync_channel(128);
    // A full stdout pipe must never block shutdown, cancellation or a deadline.
    // Use a separate file handle so exit doesn't wait on Rust's stdout lock.
    let (output, frames) = channel::<Json>();
    let sent = send.clone();
    let mut stream = BufWriter::new(File::from(io::stdout().as_fd().try_clone_to_owned()?));
    thread::spawn(move || {
        for frame in frames {
            if serde_json::to_writer(&mut stream, &frame).is_err()
                || stream.write_all(b"\n").is_err()
                || stream.flush().is_err()
            {
                let _ = sent.send(Event::Shutdown);
                break;
            }
            if sent.send(Event::Flushed).is_err() {
                break;
            }
        }
    });
    let argv: Vec<OsString> = env::args_os().collect();
    let secs: f64 = argv[3].to_str().unwrap().parse().unwrap();
    let mut server = Server {
        root: PathBuf::from(&argv[0]).parent().unwrap().into(),
        python: argv[1].clone().into(),
        state: argv[2].clone().into(),
        invalid: argv[4].to_string_lossy().into_owned(),
        limit: Duration::from_secs_f64(secs.min(86400. * 365.)),
        client: None,
        handshake: Handshake::New,
        queue: VecDeque::new(),
        current: None,
        worker: None,
        launcher: None,
        warming: None,
        managed: None,
        environment: vec![],
        lease: None,
        notice: None,
        epoch: 0,
        events: send.clone(),
        output,
        unflushed: 0,
    };
    if server.state.is_dir() {
        server.client = server.lock("client.lock", libc::LOCK_SH).ok();
    }
    let mut signals = Signals::new([libc::SIGTERM, libc::SIGINT])?;
    let shutdown = send.clone();
    thread::spawn(move || {
        if signals.forever().next().is_some() {
            let _ = shutdown.send(Event::Shutdown);
        }
    });
    thread::spawn(move || {
        for line in io::stdin().lock().split(b'\n') {
            let Ok(bytes) = line else { break };
            if send
                .send(Event::Command(serde_json::from_slice(&bytes).ok()))
                .is_err()
            {
                return;
            }
        }
        let _ = send.send(Event::Shutdown);
    });
    loop {
        // Keep at most one tool reply (including any PNGs) in flight.
        while server.current.is_none() && server.unflushed == 0 {
            let Some(call) = server.queue.pop_front() else {
                break;
            };
            server.begin(call);
        }
        let event = if let Some(r) = &server.current {
            let mut deadline = r.call.deadline;
            if let Some((_, until)) = &server.launcher {
                deadline = deadline.min(*until);
            }
            let wait = deadline.saturating_duration_since(Instant::now());
            if wait.is_zero() {
                server.timeout();
                continue;
            }
            recv.recv_timeout(wait)
        } else {
            recv.recv().map_err(|_| RecvTimeoutError::Disconnected)
        };
        match event {
            Err(RecvTimeoutError::Timeout) => server.timeout(),
            Ok(Event::Environment(epoch, result)) if epoch == server.epoch => {
                if let Err(e) = server.launch(result) {
                    server.stop(false);
                    server.fail(&e.to_string())
                }
            }
            Ok(Event::Reply(epoch, reply)) if epoch == server.epoch => {
                if let Some(line) = reply {
                    server.reply(line)
                } else {
                    server.lost()
                }
            }
            Ok(Event::Command(Some(request))) => server.command(request),
            Ok(Event::Flushed) => server.unflushed -= 1,
            Ok(Event::Command(None)) => server.reject(Json::Null, -32700, "Parse error"),
            Ok(Event::Shutdown) | Err(RecvTimeoutError::Disconnected) => break,
            _ => (),
        }
    }
    server.interrupt();
    Ok(())
}
