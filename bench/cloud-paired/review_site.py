"""A local stock review queue. Each action must commit once in order.

Use the two visible stock states to route the pick. The action buttons swap
places. The client gets a list of product codes, but not a button coordinate,
stock flag or layout. The browser is the only writer to the queue.
"""
import json
import random
import threading
from urllib.parse import parse_qs

from site_fixture import Ticket, digest

COUNT = 8
ROUTES = ("ship", "hold")
BUTTONS = dict(ship="126b47", hold="7131a9")
BADGES = dict(ship="29c4b3", hold="ffaf42")


def accent(index):
    return f"3a{70 + index * 18:02x}e6"


def code(number):
    """A fixed keyboard-friendly picking code, including possible repeated digits."""
    return f"pk{number:05d}"


class Board:
    def __init__(self, seed, n, i):
        self.tag = Ticket(seed, "review", n, i).tag
        rng = random.Random(f"stock/{seed}/{n}/{i}")
        self.skus = [code(k) for k in rng.sample(range(10000, 100000), COUNT)]
        self.stock = [(rng.randrange(3, 30), rng.randrange(3, 30)) for _ in range(COUNT)]
        self.flipped = [bool(rng.getrandbits(1)) for _ in range(COUNT)]
        self.lock = threading.Lock()
        self.gets = 0
        self.posts, self.clicks = [], []
        self.ready, self.first = set(), set()
        self.invalid = 0

    def route(self, index):
        on_hand, requested = self.stock[index]
        return "ship" if on_hand >= requested else "hold"

    def fields(self, index):
        return dict(row=str(index), item=self.skus[index], route=self.route(index))

    def evidence(self):
        with self.lock:
            return dict(gets=self.gets, posts=self.posts.copy(), clicks=self.clicks.copy(),
                        ready=sorted(self.ready), first=sorted(self.first), invalid=self.invalid)

    def matches(self, index):
        """Wait for trusted click and successor page regardless of beacon ordering."""
        e = self.evidence()
        return (e["gets"] == 1 and not e["invalid"] and len(e["posts"]) == index + 1
                and e["posts"][-1]["exact"] and index in e["first"] and index + 1 in e["ready"]
                and e["clicks"] == [dict(row=k, route=self.route(k)) for k in range(index + 1)])

    def get(self, step, cookie):
        if step != "review":
            return 404, "", {}
        with self.lock:
            self.gets += 1
            return 200, self.page(0), {}

    def accept(self, step, data, cookie):
        with self.lock:
            if step in ("ready", "input", "clicked"):
                obj = json.loads(data)
                index = obj["row"]
                if step == "ready" and 0 <= index <= COUNT:
                    self.ready.add(index)
                elif not (0 <= index < COUNT and obj.get("trusted") and obj.get("focused")):
                    self.invalid += 1
                elif step == "clicked":
                    self.clicks.append(dict(row=index, route=obj["route"]))
                elif step == "input" and obj.get("value") == self.skus[index]:
                    self.first.add(index)
                return 204, "", {}
            if step != "submit":
                return 404, "", {}
            fields = parse_qs(data.decode(), keep_blank_values=True)
            index = len(self.posts)
            exact = index < COUNT and fields == {k: [v] for k, v in self.fields(index).items()}
            self.posts.append(dict(exact=exact, sha256=digest(data)))
            if not exact:
                return 422, "Order did not match the pick list.", {}
            return 200, self.page(index + 1), {}

    def page(self, index):
        if index == COUNT:
            content = f"<h1>All {COUNT} orders reviewed</h1><p>Queue complete.</p>"
        else:
            qty, requested = self.stock[index]
            route = self.route(index)
            color = BADGES[route]
            state = "In stock" if route == "ship" else "Restock required"
            order = ROUTES[::-1] if self.flipped[index] else ROUTES
            buttons = "".join(f'<button name=route value={name} style="background:#{BUTTONS[name]}">'
                              f'{name.capitalize()}</button>' for name in order)
            content = f"""<div style="height:9px;width:{(index+1)*56}px;background:#{accent(index)}"></div>
            <h1>Pick {index + 1} of {COUNT} · {self.skus[index]}</h1>
            <p><span style="background:#{color}">{state}</span> &nbsp; {qty} on hand · {requested} requested</p>
            <form method=post action=submit autocomplete=off>
            <input type=hidden name=row value={index}>
            <label>Confirm code <input id=target name=item required autofocus></label>
            <div>{buttons}</div></form>"""
        return f"""<!doctype html><meta charset=utf-8><title>Review {index} {self.tag}</title>
        <style>body {{margin:35px auto;width:530px;color:#152849;font:18px sans-serif}}
        span {{display:inline-block;font-weight:bold;padding:12px 20px}}
        input {{font:inherit;padding:5px}} h1 {{font-size:26px}}
        button {{margin:22px 14px 0 0;border:0;color:white;font:bold 20px sans-serif;
        width:200px;height:62px}}</style>{content}
        <script>
        const row={index}, box=document.querySelector("#target");
        const send=(to, data)=>navigator.sendBeacon(to,JSON.stringify({{row,...data}}));
        let sent=false;
        function ready() {{
            if (!sent && document.hasFocus() && !document.hidden && (!box || box===document.activeElement)) {{
                sent=true; send("ready",{{}});
            }}
        }}
        if(box) box.addEventListener("input", e=>send("input",{{
            trusted:e.isTrusted,focused:document.hasFocus(),value:box.value
        }}));
        for(const b of document.querySelectorAll("button")) b.addEventListener("click", e=>
            send("clicked",{{trusted:e.isTrusted, focused:document.hasFocus(),route:b.value}}));
        addEventListener("focus", ready, true);
        addEventListener("visibilitychange", ready); addEventListener("load", ready);
        requestAnimationFrame(ready);
        </script>"""
