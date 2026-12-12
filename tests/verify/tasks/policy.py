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
    allow(None not in kw and len(kw) == len(node.keywords))
    if target == "launch":
        allow(args in launches and kw in ({}, {"wait": 0}))
        return 1
    if target == "windows":
        allow(not kw and not args)
        return 0
    if target == "ui":
        allow(not kw.keys() - {"max_lines"} and len(args) <= 1)
        allow(not args or type(args[0]) in (str, int))
        allow(type(kw.get("max_lines", 1)) is int and 1 <= kw.get("max_lines", 1) <= 250)
        return 0
    if target == "view":
        allow(not kw and args in ((), (0,)))
        return 0
    if target == "paste_text":
        allow(len(args) == 1 and type(args[0]) is str and not kw)
        return 1
    if target in {"pyautogui.write", "pyautogui.hotkey", "pyautogui.press", "pyautogui.click"}:
        allow(not kw.keys() - {"interval"} and type(kw.get("interval", 0)) in (int, float))
        allow(0 <= kw.get("interval", 0) <= .5 and 1 <= len(args) <= 4)
        if target == "pyautogui.click":
            allow(len(args) == 2 and all(type(a) is int for a in args)
                  and 0 <= args[0] < 1280 and 0 <= args[1] < 800)
        else:
            allow(all(isinstance(a, str) for a in args))
            if target == "pyautogui.write":
                allow(len(args) == 1)
                return len(args[0])
            allow(target == "pyautogui.hotkey" or len(args) == 1)
            keys = tuple(key.lower() for key in args)
            allow((len(keys) == 1 and (len(keys[0]) == 1 or keys[0] in (
                "backspace", "delete", "down", "end", "enter", "esc", "home", "left", "right", "space",
                "tab", "up"))) or keys == ("alt", "tab") or
                (len(keys) == 2 and keys[0] == "shift" and keys[1] in ("home", "end", "left", "right", "tab")) or
                (len(keys) == 2 and keys[0] == "ctrl" and keys[1] in (
                    "s", "a", "v", "c", "x", "end", "home", "z", "right", "left", "w")))
        return 1
    allow(url)
    # The web view is confined to the assigned loopback page.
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
    allow(len(locator.keywords) <= 1 and all(k.arg == "name" and type(literal(k.value)) is str
                                            for k in locator.keywords))
    allow(not kw and node.func.attr in ("fill", "check", "select_option", "click", "press", "inner_text"))
    if node.func.attr in ("fill", "select_option", "press"):
        allow(len(args) == 1 and type(args[0]) is str)
    else:
        allow(not args)
    if node.func.attr == "press":
        allow(args in (("Control+a",), ("Control+c",), ("Enter",), ("Tab",)))
    return int(node.func.attr != "inner_text")


def audit(code, launches, url):
    allow(isinstance(code, str) and 0 < len(code) <= 16384)
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError, RecursionError):
        raise Bypass("Expected valid GUI actions.") from None
    allow(0 < len(tree.body) <= 80)
    actions = 0
    for line in tree.body:
        if isinstance(line, ast.Assign):
            allow(url and ast.unparse(line) == "page = browser()")
            actions += 1
        else:
            allow(isinstance(line, ast.Expr))
            actions += call(line.value, launches, url)
    return actions
