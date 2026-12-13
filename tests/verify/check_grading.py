"""Fast contract tests for the GUI-only evaluation gate and independent result checks."""
from tempfile import TemporaryDirectory
from pathlib import Path

from PIL import Image, ImageDraw
from tasks import catalog, grade, policy

launches = {("mousepad", "/tmp/synthetic.txt")}
url = "http://127.0.0.1:9999/"
allowed = [
    "log(launch('mousepad','/tmp/synthetic.txt'))", "log(ui(max_lines=250))", "view(0)",
    "pyautogui.write('東京')", "pyautogui.hotkey('ctrl','s')", "paste_text('ü')",
    "page = browser()", f"page.goto({url!r})", "page.get_by_label('Memo').fill('Hello')",
    "log(page.locator('body').aria_snapshot())",
]
assert policy.audit("\n".join(allowed), launches, url) == 8
for code in [
    "open('/tmp/a','w')", "log(__import__('os').getcwd())", "import subprocess",
    "launch('sh','-c','echo synthetic')", "page.evaluate('2+2')", "page.goto('file:///etc/issue')",
    "page.request.post('local')", "page.get_by_label('Memo').evaluate('2+2')",
    "page.get_by_role('textbox').fill(open('answers').read())", "browser().context.cookies()",
    "log((1).__class__)", "view(800)", "pyautogui.hotkey('altleft','f2')",
    "pyautogui.hotkey('ctrl','alt','t')", "pyautogui.click(1300,800)", "pyautogui.press('win')",
    "pyautogui.write('x'); log(globals())", "exec('pass')", "while True: pass", "log(ui()",
    "pyautogui.press('ctrl','v')", "pyautogui.write('x',interval=10,interval=0)",
    "page.get_by_role('button').click('not an option')", "page.get_by_label('Memo').fill(True)",
    "launch('mousepad','/tmp/unassigned')", "page = browser(); page.goto('https://example.invalid')",
]:
    try:
        policy.audit(code, launches, url)
    except policy.Bypass:
        continue
    raise AssertionError("bypass allowed")

with TemporaryDirectory() as d:
    p = Path(d) / "note"
    p.write_text("東京 å\n")
    grade.note(p, "東京 å")
    p.write_text("東京 a\n")
    grade.reject(grade.note, p, "東京 å")

records = [{"memo": ["α"]}]
grade.submitted(records, {"memo": "α"})
grade.reject(grade.submitted, records*2, {"memo": "α"})
grade.calculator(" 52", 4, 13)
grade.reject(grade.calculator, "52.1", 4, 13)
items = [("kit", 3, 10)]
expected = [["item", "qty", "rate", "cost"], ["kit", "3", "10", "30"], ["total", "", "", "30"]]
assert grade.expected_sheet(items) == expected
cells = [[grade.Cell(value, "") for value in row] for row in expected]
cells[1][-1].formula = "OF:=[.B2]*[.C2]"
cells[2][-1].formula = "OF:=SUM([.D2:.D2])"
grade.cells(cells, items)
pixels = Image.new("L", (1000, 1200), "white")
words = []
for n, row in enumerate(expected):
    for m, value in enumerate(row):
        if value:
            rect = (80+m*150, 90+n*80, 210+m*150, 140+n*80)
            ImageDraw.Draw(pixels).text(rect[:2], value, fill="black", font_size=28)
            words.append((value, rect))
grade.visible(words, pixels, expected)
grade.challenge_office(cells, words, pixels, items)
grade.reject(grade.visible, words[:-1], pixels, expected)
# Correct words and ink, but the total appears under "qty" instead of "cost".
value, box = words[-1]
misplaced = (box[0] - 300, box[1], box[2] - 300, box[3])
wrong = pixels.copy()
wrong.paste(pixels.crop(box), misplaced)
wrong.paste("white", box)
grade.reject(grade.visible, [*words[:-1], (value, misplaced)], wrong, expected)
print("PASS GUI policy and independent grader controls")


orders = [catalog.order(i, step) for step in range(3) for i in range(2)]
catalog.verify(orders, 2, 3)
for wrong in [orders[1:], orders[::-1], orders+[orders[-1]], orders[1:]+[orders[1]],
              [dict(orders[0], units="2"), *orders[1:]], [orders[1], *orders[1:]]]:
    grade.reject(catalog.verify, wrong, 2, 3)
print("PASS missing, duplicate, reordered and corrupted orders rejected")
