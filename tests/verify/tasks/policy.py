"""Closed subset of the shipped python tool for evaluation. This is a gate, not an OS sandbox."""
import ast


class Bypass(Exception):
    pass


def allow(ok):
    if not ok:
        raise Bypass("Use only the assigned GUI actions and literal arguments.")


def literal(node):
    allow(isinstance(node, ast.Constant) and type(node.value) in (str, int, float, bool))
    return node.value


def call(node, launches, url):
    allow(isinstance(node, ast.Call))
    target = ast.unparse(node.func)
    if target == "log":
        allow(len(node.args) == 1 and not node.keywords)
        return call(node.args[0], launches, url)
    args = tuple(literal(a) for a in node.args)
    kw = {pair.arg: literal(pair.value) for pair in node.keywords}
    allow(None not in kw)
    if target == "launch":
        allow(args in launches and kw in ({}, {"wait": 0}))
        return 1
    if target in {"windows", "ui", "view"}:
        allow(not kw.keys() - {"max_lines"} and len(args) <= 1)
        return 0
    if target == "paste_text":
        allow(len(args) == 1 and type(args[0]) is str and not kw)
        return 1
    if target in {"pyautogui.write", "pyautogui.hotkey", "pyautogui.press", "pyautogui.click"}:
        allow(not kw.keys() - {"interval"} and 0 <= kw.get("interval", 0) <= .5 and 1 <= len(args) <= 4)
        if target == "pyautogui.click":
            allow(len(args) == 2 and all(type(a) is int for a in args)
                  and 0 <= args[0] < 1280 and 0 <= args[1] < 800)
        else:
            allow(all(isinstance(a, str) for a in args))
            if target == "pyautogui.write":
                allow(len(args) == 1)
                return len(args[0])
            keys = tuple(key.lower() for key in args)
            allow(not {"win", "winleft", "winright", "super", "command", "f2", "f12", "browserhome"} & set(keys))
            allow("alt" not in keys or keys == ("alt", "tab"))
            allow("ctrl" not in keys or keys in {("ctrl", key) for key in
                  ("s", "a", "v", "c", "x", "end", "home", "l", "z", "right", "left", "w")})
        return 1
    allow(url)
    if target == "page.goto":
        allow(args == (url,) and not kw)
        return 1
    if target == "page.locator('body').aria_snapshot":
        allow(not args and not kw)
        return 0
    allow(isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Call))
    locator = node.func.value
    allow(ast.unparse(locator.func) in ("page.get_by_label", "page.get_by_role"))
    allow(len(locator.args) == 1 and type(literal(locator.args[0])) is str)
    allow(all(k.arg == "name" and type(literal(k.value)) is str for k in locator.keywords))
    allow(not kw and node.func.attr in ("fill", "check", "select_option", "click", "press", "inner_text"))
    if node.func.attr == "press":
        allow(args in (("Control+a",), ("Control+c",), ("Enter",), ("Tab",)))
    return int(node.func.attr != "inner_text")


def audit(code, launches, url):
    allow(0 < len(code) <= 16384)
    tree = ast.parse(code)
    actions = 0
    for line in tree.body:
        if isinstance(line, ast.Assign):
            allow(url and ast.unparse(line) == "page = browser()")
            actions += 1
        else:
            allow(isinstance(line, ast.Expr))
            actions += call(line.value, launches, url)
    return actions
