"""Out-of-worker oracles. No model output, claimed paths, success flags or client screenshots as evidence."""
from dataclasses import dataclass
from io import BytesIO
import re
import subprocess
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from PIL import Image


class Wrong(Exception):
    pass


def need(value):
    if not value:
        raise Wrong("wrong or incomplete result")


def note(path, expected):
    need(path.is_file() and not path.is_symlink() and path.stat().st_size < 65536)
    need(path.read_text().removesuffix("\n") == expected)


def submitted(records, fields):
    # The site keeps the whole sequence so a duplicate POST cannot be hidden by a later correction.
    need(records == [{k: [v] for k, v in fields.items()}])


def calculator(display, x, y):
    need(display.strip() == str(x * y))


@dataclass
class Cell:
    value: str
    formula: str


def sheet(path):
    need(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size < 5_000_000)
    with ZipFile(path) as saved:
        need(saved.getinfo("content.xml").file_size < 2_000_000)
        root = ET.fromstring(saved.read("content.xml"))
    table = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
    office = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
    tables = root.findall(f".//{table}table")
    need(len(tables) == 1)
    rows = []
    for row in tables[0].iter(table + "table-row"):
        cells = []
        for item in row.findall(table + "table-cell"):
            number = item.get(office + "value")
            # Quantities, rates and computed amounts must be real spreadsheet numbers.
            if number is not None:
                need(item.get(office + "value-type") == "float")
            value = number if number is not None else "".join(item.itertext())
            # Keep reference syntax intact. Punctuation inside a number is significant.
            formula = item.get(table + "formula", "").upper()
            if formula or value.isdecimal():
                need(number is not None)
            cell = Cell(value, formula)
            cells.extend([cell] * min(8, int(item.get(table + "number-columns-repeated", "1"))))
        while cells and cells[-1] == Cell("", ""):
            cells.pop()
        rows.extend([cells] * min(100, int(row.get(table + "number-rows-repeated", "1"))))
    while rows and not rows[-1]:
        rows.pop()
    return rows


def expected_sheet(items):
    rows = [["item", "qty", "rate", "cost"]]
    total = 0
    for item, qty, rate in items:
        rows.append([item, str(qty), str(rate), str(qty*rate)])
        total += qty*rate
    return [*rows, ["total", "", "", str(total)]]


def cells(rows, items):
    need([[c.value for c in line] for line in rows] == expected_sheet(items))
    for n, row in enumerate(rows[1:-1], 2):
        need(row[-1].formula == f"OF:=[.B{n}]*[.C{n}]")
    need(rows[-1][-1].formula == f"OF:=SUM([.D2:.D{len(items)+1}])")
    need(not rows[0][-1].formula and not any(c.formula for row in rows for c in row[:-1]))


def visible(words, pixels, expected):
    """Pair Poppler's text geometry with the raster. Reject invisible glyphs, clipping and reordered data."""
    width, height = pixels.size
    need(width >= 900 and height >= 900)
    rows = []
    for word, (left, top, right, bottom) in sorted(words, key=lambda w: (w[1][1], w[1][0])):
        need(0 < left < right < width and 0 < top < bottom < height)
        if not rows or top - rows[-1][0][1][1] > 6:
            rows.append([])
        rows[-1].append((word, (left, top, right, bottom)))
        ink = pixels.crop((left, top, right, bottom)).histogram()
        # A hidden text layer can also sit under a filled rectangle.
        need(8 * len(word) <= sum(ink[:170]) <= .8 * sum(ink))
    for row in rows:
        row.sort(key=lambda item: item[1][0])
    # Calc can add a sheet name and page number. Only allow them outside the data.
    if rows and [word for word, _ in rows[0]] == ["Sheet1"]:
        rows.pop(0)
    if rows and [word for word, _ in rows[-1]] == ["Page", "1"]:
        rows.pop()
    # Require a vertical gap between adjacent columns across the whole table.
    # In particular the last row has two empty cells between label and amount.
    need(len(rows) == len(expected))
    columns = [[] for _ in expected[0]]
    for row, line in zip(rows, expected):
        filled = [(i, value) for i, value in enumerate(line) if value]
        need(len(row) == len(filled))
        for (word, box), (index, value) in zip(row, filled):
            need(word == value)
            columns[index].append(box)
    for a, b in zip(columns, columns[1:]):
        need(max(box[2] for box in a) < min(box[0] for box in b))


def pdf(path, items):
    need(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size < 5_000_000)
    xml = subprocess.check_output(["pdftotext", "-bbox", str(path), "-"], timeout=10)
    pages = ET.fromstring(xml).findall(".//{*}page")
    need(len(pages) == 1)
    page, = pages
    data = subprocess.check_output(["pdftoppm", "-scale-to", "2000", "-singlefile", "-gray", str(path)],
                                   timeout=10)
    pixels = Image.open(BytesIO(data)).convert("L")
    sx, sy = pixels.width/float(page.get("width")), pixels.height/float(page.get("height"))
    words = [(w.text, tuple(round(float(w.get(k))*s) for k, s in
                            (("xMin", sx), ("yMin", sy), ("xMax", sx), ("yMax", sy))))
             for w in page.findall(".//{*}word")]
    visible(words, pixels, expected_sheet(items))
    return words, pixels


def reject(grader, *args):
    try:
        grader(*args)
    except Wrong:
        return
    raise AssertionError(f"{grader.__name__} accepted a wrong result")


def challenge_office(rows, words, pixels, items):
    # Keep every cached value correct but hardcode the answer. Also preserve a perfect PDF text layer.
    wrong = [r.copy() for r in rows]
    wrong[-1][-1] = Cell(rows[-1][-1].value, "")
    reject(cells, wrong, items)
    wrong[-1] = rows[-1]
    wrong[1][-1] = Cell(rows[1][-1].value, "OF:=[.B2]*[.C3]")
    reject(cells, wrong, items)
    wrong = [r.copy() for r in rows]
    wrong[0][-1] = Cell("cost", 'OF:="amount"')
    reject(cells, wrong, items)
    expected = expected_sheet(items)
    reject(visible, words, Image.new("L", pixels.size, "white"), expected)
    blocked = pixels.copy()
    blocked.paste(0, next(rect for w, rect in words if w == "total"))
    reject(visible, words, blocked, expected)
    reject(visible, [(("981" if w == "total" else w), rect) for w, rect in words], pixels, expected)
