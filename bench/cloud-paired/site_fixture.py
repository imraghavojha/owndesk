"""A loopback-only order desk. The browser must send real form POSTs.

Observations are one-way, from the foreground page to the grader. The paint
round also requires visible content before a focused page reports readiness.
"""
import hashlib
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import random
import threading
from urllib.parse import parse_qs

from schedule import PLAN


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Ticket:
    def __init__(self, seed, task, count, index):
        r = random.Random(f"{seed}:{task}:{count}:{index}")
        self.tag = f"p{r.randrange(1000000, 9999999)}{index}"
        self.item = "sku" + str(r.randrange(10000, 99999))
        self.qty = str(r.randrange(11, 90))
        self.receipt = f"Order {self.tag} - {self.item} x{self.qty}"
        self.csv = f"id,product,qty,priority\r\n{self.tag},{self.item},{self.qty},yes\r\n".encode()
        self.hits = []
        self.ready = set()
        self.posts = []
        self.first = set()
        self.downloads = 0
        self.copies = []
        self.remembered = None
        self.wrong_profile = False
        self.untrusted = 0
        self.lock = threading.Lock()

    def drafts(self):
        return (f"Dispatch {self.tag} / Desk QA", f"Orders+{self.qty}@example.org",
                f"Parts & Repair: ${self.qty}.95 (paid)", f"ETA 12:15 - call (555) 010-{self.item[-4:]}",
                f'<Order ref="{self.item}" units="{self.qty}"/>', f"Notes: A < B, C > D. Route #{self.tag}")

    def grade(self):
        with self.lock:
            return dict(ready=sorted(self.ready), hits=list(self.hits), posts=list(self.posts),
                        first=sorted(self.first), copies=list(self.copies), downloads=self.downloads, remembered=self.remembered,
                        wrong_profile=self.wrong_profile, untrusted=self.untrusted)

    def accept(self, step, data, cookie):
        with self.lock:
            if step == "copied":
                received = json.loads(data)
                self.copies.append({k: bool(received.get(k)) for k in ("trusted", "focused", "full")})
                return 204, "", {}
            if step in ("ready", "input"):
                event = json.loads(data)
                stage = event["stage"]
                if step == "ready":
                    self.ready.add(stage)
                elif not event.get("trusted"):
                    self.untrusted += 1
                elif event["value"] == (self.tag if stage in ("start", "identify") else
                                        self.qty if stage == "resume" else self.item):
                    self.first.add(stage)
                return 204, "", {}
            actual = parse_qs(data.decode(), keep_blank_values=True)
            if step == "order":
                expected = dict(item=[self.item], qty=[self.qty], priority=["yes"])
                next_page = "receipt"
            elif step == "join":
                expected, next_page = dict(member=[self.tag]), "enrolled"
            elif step == "confirm":
                expected, next_page = dict(qty=[self.qty]), "confirmed"
                if not self.remembered:
                    expected["member"] = [self.tag]
                if self.remembered and cookie != self.tag:
                    self.wrong_profile = True
            else:
                return 404, "", {}
            exact = actual == expected
            self.posts.append(dict(action=step, exact=exact, sha256=digest(data)))
            if not exact:
                return 422, "Check the submitted fields.", {}
            headers = {}
            if step == "join":
                headers["Set-Cookie"] = f"paired={self.tag}; Path=/; Max-Age=3600; SameSite=Lax; HttpOnly"
            return 200, self.page(next_page), headers

    def get(self, step, cookie):
        with self.lock:
            self.hits.append(step)
            if step == "visit":
                self.remembered = cookie == self.tag
                self.wrong_profile = bool(cookie) and not self.remembered
                step = "resume" if self.remembered else "identify"
            if step == "start" and cookie:
                self.wrong_profile = True
            if step == "download":
                self.downloads += 1
                return 200, self.csv, {"Content-Disposition": f'attachment; filename="{self.tag}.csv"'}
            return 200, self.page(step), {}

    def page(self, stage):
        controls = {
            "form": """<form method=post action=order autocomplete=off>
              <label>Product <input name=item id=target required autofocus></label>
              <label>Quantity <input name=qty required></label>
              <label><input type=checkbox name=priority value=yes> Priority</label>
              <button>Place order</button></form>""",
            "receipt": f"""<p>{self.receipt}</p><a href=download download id=target autofocus>Download CSV</a>""",
            "copy": f"""<label>Copy to the dispatch file<input readonly size=60 id=target autofocus value="{self.receipt}"></label>""",
            "start": """<form method=post action=join autocomplete=off>
              <label>Member code <input name=member id=target required autofocus></label>
              <button>Start visit</button></form>""",
            "resume": """<form method=post action=confirm autocomplete=off>
              <label>Quantity <input name=qty id=target required autofocus></label>
              <button>Confirm</button></form>""",
            "identify": """<form method=post action=confirm autocomplete=off>
              <label>Member code <input name=member id=target required autofocus></label>
              <label>Quantity <input name=qty required></label><button>Confirm</button></form>""",
            "enrolled": "<p>Visit saved.</p>",
            "confirmed": "<p>Order confirmed.</p>",
        }
        return f"""<!doctype html><meta charset=utf-8><title>{stage} {self.tag}</title>
        <style>body {{margin:8%;font:22px sans-serif}} label {{display:block;margin:20px 0}}
        input,button {{font:inherit}} :focus {{outline:3px solid #1c89d2}}</style>
        <h1>Dispatch • {stage}</h1>{controls[stage]}
        <script>
        const box=document.querySelector('#target'), stage="{stage}";
        const waitForPaint={json.dumps(PLAN.get("wait_for_paint", False))};
        let sent=false;
        function signal(path, data) {{
          navigator.sendBeacon(path, JSON.stringify({{stage, ...data}}));
        }}
        function ready() {{
          if (waitForPaint && !performance.getEntriesByName("first-contentful-paint","paint").length) return;
          if (!sent && document.hasFocus() && !document.hidden && (!box || document.activeElement===box)) {{
            sent=true;
            signal("ready", {{}});
          }}
        }}
        if (box) box.addEventListener("input", e=>signal("input",{{trusted:e.isTrusted,value:box.value}}));
        if (stage==="copy") addEventListener("copy",e=>signal("copied",{{
          trusted:e.isTrusted, focused:document.hasFocus(),
          full:box.selectionStart===0 && box.selectionEnd===box.value.length
        }}));
        addEventListener("focus", ready, true);
        addEventListener("visibilitychange", ready);
        addEventListener("load", ready);
        if (waitForPaint) new PerformanceObserver(ready).observe({{type:"paint", buffered:true}});
        requestAnimationFrame(ready);
        </script>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def handle_http(self):
        parts = self.path.split("/")
        if len(parts) != 3 or parts[1] not in self.server.tickets:
            return self.send_error(404)
        ticket = self.server.tickets[parts[1]]
        cookies = SimpleCookie(self.headers.get("Cookie", ""))
        member = cookies["paired"].value if "paired" in cookies else ""
        if self.command == "GET":
            code, body, headers = ticket.get(parts[2], member)
        else:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 <= size <= 4096:
                return self.send_error(413)
            code, body, headers = ticket.accept(parts[2], self.rfile.read(size), member)
        mime = "text/csv" if isinstance(body, bytes) else "text/html"
        if isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for name, value in headers.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_POST = handle_http


class Site(ThreadingHTTPServer):
    request_queue_size = 64

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Handler)
        self.tickets = {}
        self.worker = threading.Thread(target=self.serve_forever, daemon=True)
        self.worker.start()

    def url(self, ticket, step):
        self.tickets[ticket.tag] = ticket
        return f"http://127.0.0.1:{self.server_port}/{ticket.tag}/{step}"
