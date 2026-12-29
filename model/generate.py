import fixtures,random

def inputs(task, seed, root):
    rng = random.Random(f"{task}-{seed}")
    number = rng.randint(100, 999)
    fields = dict(customer=f"Team {number}", contact=f"team{number}@example.invalid",
                  delivery=rng.choice(["Rail", "Sea"]), memo=f"Zürich {number} 東京", confirm="yes")
    items = [(f"kit{i}", rng.randint(2, 9), rng.randint(11, 49)) for i in range(1, 9)]
    lines = [f"Revisión {number} — 東京", "Zürich · λ · résumé"]
    lines += [f"line {i} stock {rng.randint(100, 999)} units" for i in range(1, 11)]
    path = root / ("ledger.ods" if task == "office" else "note.txt")
    if task == "office":
        fixtures.blank_sheet(path)
        allowed = {("libreoffice", "--calc", str(path))}
    elif task in ("unicode", "multi", "recovery"):
        path.touch()
        allowed = {("mousepad", str(path))}
    elif task == "calculator":
        allowed = {("galculator",)}
    else:
        allowed = set()
    return path, allowed, fields, items, lines, rng.randint(13, 45), rng.randint(11, 20)
