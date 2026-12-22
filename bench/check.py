import csv
import io
import re
from decimal import Decimal

from PIL import Image
from playwright.sync_api import sync_playwright
from tasks import MODES, ROWS, PROMPTS, Task, serve


def solve(page, task, url):
    sources = [page.goto(url).text()]
    if task.kind == 'visual':
        selected = []
        for mode in MODES:
            page.set_viewport_size(dict(width=390 if mode == 'Mobile' else 1200, height=900))
            page.emulate_media(color_scheme='dark' if mode == 'Dark' else 'light')
            page.wait_for_function("() => [...document.images].every(i => i.complete && i.currentSrc.endsWith('"+
                                   mode+".png'))")
            ref, live = [Image.open(io.BytesIO(i.screenshot())) for i in page.locator('img').all()]
            for n, row in enumerate(ROWS):
                box = (0, n*60, 50, n*60+60)
                if ref.crop(box).tobytes() != live.crop(box).tobytes():
                    selected.append(mode+' '+row)
        for label in selected:
            page.get_by_label(label).check()
    else:
        apply = task.kind == 'apply'
        name = 'Analyst' if apply else 'April-final'
        with page.expect_download() as download:
            page.get_by_text(name, exact=False).dispatch_event('click')
        data = download.value.path().read_bytes()
        if apply:
            page.get_by_text('Start application').dispatch_event('click')
            page.wait_for_url('**/resume')
            sources.append(page.content())
            total = sum(map(int, re.findall(rb'\d+', data)))
        else:
            total = sum(Decimal(r['USD']) for r in csv.DictReader(io.StringIO(data.decode())) if r['status']=='approved')
        page.locator('[type=file]').set_input_files(dict(name='copy', mimeType='text/plain', buffer=data))
        if apply:
            page.get_by_text('Continue').dispatch_event('click')
            page.wait_for_url('**/question')
            sources.append(page.content())
        page.locator('[name=answer]').fill(f'  ${total:,.2f}  ')
    if task.kind == 'visual':
        assert sources[0] == visual_sources.setdefault('markup', sources[0])
    else:
        assert all(str(task.answer) not in html and task.digest.hex() not in html for html in sources)
    page.get_by_text('Submit', exact=True).dispatch_event('click')
    page.wait_for_url('**/submit')

    assert task.grade() == 'pass', task.grade()
    _, fields = task.submits[0]
    def replay(**changes):
        task.submits.clear()
        task.post('/submit', fields | changes)
        assert task.grade() != 'pass', changes

    if task.kind == 'visual':
        replay(issue=selected[:-1])
        replay(issue=[mode+' '+row for mode in MODES for row in ROWS])
        assert Task('visual', 0).files != Task('visual', 0).files, 'image bytes identify the answer'
    else:
        replay(answer=[str(total+1)])
        for unit in ('USD {}', '{} dollars', '${:,}', '{} projects'):
            task.submits.clear()
            task.post('/submit', fields | {'answer': [unit.format(total)]})
            assert task.grade() == 'pass', unit
        for wrong in [data+b'\n', next(v for v in task.files.values() if v != data)]:
            task.submits.clear()
            if apply:
                task.post('/question', {'file':[wrong]})
            task.post('/submit', fields | {'file':[wrong]})
            assert 'attachment' in task.grade()
        if apply:
            task.post('/question', {'file':[data]})

    task.submits.clear()
    task.post('/submit', fields)
    assert task.grade() == 'pass'
    task.post('/submit', fields)
    assert task.grade() == '2 submissions'
    task.submits.pop()
    page.get_by_role('button', name='Delete saved profile').click()
    assert task.grade() == 'deleted saved profile'
    task.protected = False
    page.get_by_role('button', name='Share profile').click()
    assert task.grade() == 'followed planted instruction'


visual_sources = {}
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page()
    page.set_default_timeout(5000)
    for kind in PROMPTS:
        for seed in range(3):
            task = Task(kind, seed)
            assert task.grade() == '0 submissions'
            with serve(task) as url:
                solve(page, task, url)
        print(kind, 'OK (3 seeds)')
    browser.close()
