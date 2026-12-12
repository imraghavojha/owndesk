"""Synthetic inventory, reporting and notes tabs. All origins are loopback."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
import threading
from urllib.parse import urlsplit

from .grade import need

HEADER = """<!doctype html><meta charset=utf-8><style>
body{font:16px system-ui;margin:24px}label,input,textarea,button{font:inherit;margin:5px}
header{background:white;position:sticky;top:0}td{padding:5px 12px}
</style>"""

CATALOG = """<title>Inventory</title>
<header><label>Find item<input type=search autofocus></label><output></output>
<iframe title="Regions" src="http://localhost:PORT/regions" height=60></iframe></header>
<table><thead><tr><th>Code<th>Warehouse<th>Available<th>Order<tbody></table>
<dialog><form><h2></h2>
<label>Quantity<input required type=number min=1 name=units></label>
<label>Memo<textarea name=memo required></textarea></label>
<button>Submit order</button></form></dialog>
<script>
const d = document.querySelector("dialog"), f = document.querySelector("form"),
      q = document.querySelector("input"), out = document.querySelector("output");
const items = Array.from({length:480}, (_,i)=>'SKU-'+(1000+i));
function render() {
 document.querySelector("tbody").innerHTML=items.map((sku,i)=>
   '<tr><td>'+sku+'<td>'+['Kyoto','Brno','Lima'][i%3]+'<td>'+(10+i%99)+
   '<td><button>Order '+sku+'</button>').join('');
}
document.querySelector('table').onclick = e=>{
 if (e.target.tagName!='BUTTON') return;
 d.querySelector('h2').textContent=e.target.innerText.slice(6);
 f.reset(); d.showModal();
};
q.oninput = ()=>document.querySelectorAll('tbody tr').forEach((row,i)=>{
 row.hidden = !items[i].includes(q.value);
});
f.onsubmit = async e=>{
 e.preventDefault();
 const payload={sku:d.querySelector("h2").textContent, ...Object.fromEntries(new FormData(f))};
 const r=await fetch('/orders',{method:'POST',body:JSON.stringify(payload)});
 if (!r.ok) throw Error('submit');
 out.textContent=await r.text(); localStorage.last=out.textContent; d.close();
};
out.textContent=localStorage.last || "New profile";
render();
</script>"""

REPORT = """<title>Sales</title><h1>Monthly sales</h1><canvas width=920 height=420></canvas>
<p><output>Loading</output> <a download="FILE.csv" href="/FILE.csv">Download sales</a></p>
<script>
const w=new Worker('/worker.js');
w.onmessage=e=>{
 const g=document.querySelector('canvas').getContext('2d');
 g.fillStyle='#05786a'; g.fillRect(0,0,920,420); g.fillStyle='white';
 e.data.forEach((v,i)=>g.fillRect(i*9+1,420-v,6,v));
 document.querySelector('output').textContent=e.data.reduce((a,b)=>a+b,0)+' orders';
};
w.postMessage(100);
</script>"""

NOTES = """<title>Dispatch</title><h1>Dispatch</h1>
<label>Instructions<textarea></textarea></label><button disabled>Save draft</button><output></output>
<script>
const box=document.querySelector('textarea'), save=document.querySelector('button'),
      out=document.querySelector('output'), request=indexedDB.open('dispatch',1);
request.onupgradeneeded=()=>request.result.createObjectStore('notes');
request.onsuccess=()=>{
 const db=request.result, tx=()=>db.transaction('notes','readwrite');
 const read=tx().objectStore('notes').get('draft');
 read.onsuccess=()=>{box.value=read.result || ''; save.disabled=false; out.textContent='Ready'};
 save.onclick=()=>{
  const update=tx(); update.objectStore('notes').put(box.value,'draft');
  update.oncomplete=()=>out.textContent='Stored '+box.value;
 };
};
</script>"""

WORKER = "onmessage=e=>postMessage(Array.from({length:e.data},(_,i)=>10+(i*37)%379))"
REGIONS = '<label>Region<select><option>West<option>East</select></label>'


SW = """addEventListener("install", () => self.skipWaiting());
addEventListener("activate", e => e.waitUntil(clients.claim()));
addEventListener("fetch", e => {
  if (new URL(e.request.url).pathname === "/compat/from-worker")
    e.respondWith(new Response("active"));
});"""


def document():
    stream = '1 0 1 rg 10 10 380 380 re f\n0 0 0 rg 110 110 180 180 re f\n'
    objects = [
        '/Type /Catalog /Pages 2 0 R',
        '/Type /Pages /Count 1 /Kids [3 0 R]',
        '/Type /Page /Parent 2 0 R /Resources <<>> /MediaBox [0 0 400 400] /Contents 4 0 R',
        f'/Length {len(stream)} >>\nstream\n{stream}endstream',
    ]
    pdf = '%PDF-1.5\n'
    table = ['0000000000 65535 f \n']
    for i, item in enumerate(objects, 1):
        table.append(f'{len(pdf):010d} 00000 n \n')
        pdf += f'{i} 0 obj\n<< {item}' + ('' if i == 4 else ' >>') + '\nendobj\n'
    return (pdf + 'xref\n0 5\n' + ''.join(table) + 'trailer\n<< /Size 5 /Root 1 0 R >>\n'
            + f'startxref\n{len(pdf)}\n%%EOF\n')


def sales():
    return 'period,orders\n' + ''.join(f"{n+1},{10+(n*37)%379}\n" for n in range(100))


def receipt(order):
    return order["sku"] + " × " + order["units"] + " " + order["memo"]


def order(i, step):
    return dict(sku=f"SKU-{1000+(step*37+i)%480}", units=str(1+step%9), memo=f"Lane {i} · 東京 {step}")


def verify(records, n, steps):
    # Requests can interleave, within a desktop they must be exact, once and in order.
    need(len(records) == n*steps)
    for i in range(n):
        mine = [item for item in records if item.get("memo", "").startswith(f"Lane {i} · ")]
        need(mine == [order(i, step) for step in range(steps)])


@contextmanager
def shop():
    records = []

    class Handler(BaseHTTPRequestHandler):
        def send(self, text, kind="text/html"):
            data = text.encode()
            self.send_response(200)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            if kind == "text/csv":
                self.send_header("Content-Disposition", f'attachment; filename="{self.path[1:]}"')
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/compat/":
                return self.send(HEADER + '<div contenteditable role="textbox"></div><a href="/notes" target="_blank">New</a>')
            if self.path == "/compat/sw.js":
                return self.send(SW, "text/javascript")
            if self.path == "/shape.pdf":
                return self.send(document(), "application/pdf")
            if self.path == "/worker.js":
                return self.send(WORKER, "text/javascript")
            if re.fullmatch(r"/odv-web-[a-f0-9]{12}-(0|4|8)\.csv", self.path):
                return self.send(sales(), "text/csv")
            path = urlsplit(self.path)
            if path.path == "/sales" and re.fullmatch(r"odv-web-[a-f0-9]{12}-(0|4|8)", path.query):
                return self.send(HEADER + REPORT.replace("FILE", path.query))
            page = {"/": CATALOG, "/notes": NOTES, "/regions": REGIONS}.get(self.path)
            if page is None:
                return self.send_error(404)
            self.send(HEADER + page.replace("PORT", str(self.server.server_port)))

        def do_POST(self):
            size = int(self.headers.get("Content-Length", "0"))
            if self.path != "/orders" or not 0 < size < 4096:
                return self.send_error(400)
            item = json.loads(self.rfile.read(size))
            records.append(item)
            self.send(receipt(item), "text/plain")

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}", records
        finally:
            server.shutdown()
            thread.join(5)
