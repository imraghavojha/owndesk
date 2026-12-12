"""Private synthetic compatibility probes for bundled Chrome components."""
from lab import require


def sw():
    return """addEventListener('install',e=>self.skipWaiting())
addEventListener('activate',e=>e.waitUntil(clients.claim()))
addEventListener('fetch',e=>{
  if(new URL(e.request.url).pathname==='/compat/from-worker')
    e.respondWith(new Response('active'))
})"""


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


async def verify(lab, session, row, url):
    import json
    # Record only component names and IDs from the fresh Google package. No
    # user-supplied extensions or other profiles are allowed on this VM.
    data = await lab.ask(session, """
info = ctx.new_page()
info.goto("chrome://extensions-internals")
loaded = json.loads(info.locator('body').inner_text(timeout=5000))
log(json.dumps({item['id']:item['name'] for item in loaded
    if re.fullmatch('[a-p]{32}', item['id']) and re.fullmatch('[A-Za-z0-9 -]{2,72}', item['name'])}))
info.close()
""")
    row["components"] = json.loads(data)
    row["phase"] = "service-worker"
    require(await lab.ask(session, f"""
probe = ctx.new_page()
probe.goto({url+'/compat/'!r})
probe.evaluate('''async () => {{
  await navigator.serviceWorker.register('/compat/sw.js')
  await navigator.serviceWorker.ready
}}''')
probe.wait_for_function("!!navigator.serviceWorker.controller",timeout=10000)
assert probe.evaluate("fetch('from-worker').then(r=>r.text())") == "active"
probe.get_by_role('textbox').fill('City 東京')
with probe.expect_popup() as opened:
    probe.get_by_role("link").click()
popup = opened.value
popup.wait_for_url({url+'/notes'!r})
popup.get_by_text('Ready').wait_for()
popup.close()
assert probe.get_by_role('textbox').inner_text() == 'City 東京'
log('ok')
""") == "ok", "page APIs")
    row["phase"] = "pdf"
    observed = await lab.ask(session, f"""
probe.goto({url+'/shape.pdf'!r})
probe.bring_to_front()
limit = time.monotonic() + 8
ok = False
while time.monotonic() < limit:
    colors = screenshot().convert('RGB').resize((128,80),resample=0).getcolors(128*80)
    if sum(n for n,(r,g,b) in colors if r>225 and b>225 and g<30)>250:
        ok = True
        break
    time.sleep(.1)
log(ok)
""")
    row["pdf"] = observed == "True"
    row["pdf_targets"] = json.loads(await lab.ask(session,"targets()"))
    require(row["pdf"], "missing PDF viewer")
    await lab.ask(session, "probe.close()")
