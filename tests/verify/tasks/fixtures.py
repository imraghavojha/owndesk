"""Synthetic inputs only. None of these fixtures performs the assigned edits."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import secrets
import threading
from urllib.parse import parse_qs
from zipfile import ZipFile


@contextmanager
def form(receipt=None):
    records = []
    if receipt is None:
        receipt = secrets.token_hex(6)
    if len(receipt) != 12 or receipt != bytes.fromhex(receipt).hex():
        raise ValueError("invalid synthetic receipt")

    class Handler(BaseHTTPRequestHandler):
        def page(self, html):
            body = ('<!doctype html><meta charset="utf-8"><title>Order form</title>' + html).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            self.page("""<form method="post">
<label>Customer<input required name="customer"></label>
<label>Contact<input required type="email" name="contact"></label>
<label>Delivery<select name="delivery"><option>Bus</option><option>Rail</option><option>Sea</option></select></label>
<label>Memo<textarea name="memo"></textarea></label>
<label>Confirm<input type="checkbox" name="confirm" value="yes"></label>
<button>Submit order</button></form>""")

        def do_POST(self):
            n = int(self.headers.get("Content-Length", "0"))
            if self.path != "/" or not 0 < n < 4096:
                return self.send_error(400)
            records.append(parse_qs(self.rfile.read(n).decode(), keep_blank_values=True))
            self.page(f'<label>Receipt<input readonly value="{receipt}"></label>')

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as httpd:
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{httpd.server_port}/", records, receipt
        finally:
            httpd.shutdown()
            thread.join(5)


def blank_sheet(path):
    mime = "application/vnd.oasis.opendocument.spreadsheet"
    with ZipFile(path, "x") as book:
        book.writestr("mimetype", mime)
        book.writestr("META-INF/manifest.xml", f"""<manifest:manifest
 xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2">
<manifest:file-entry manifest:media-type="{mime}" manifest:full-path="/"/>
<manifest:file-entry manifest:media-type="text/xml" manifest:full-path="content.xml"/>
</manifest:manifest>""")
        book.writestr("content.xml", """<office:document-content office:version="1.2"
 xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0">
<office:body><office:spreadsheet><table:table table:name="Sheet1">
<table:table-column/><table:table-row><table:table-cell/></table:table-row>
</table:table></office:spreadsheet></office:body></office:document-content>""")
