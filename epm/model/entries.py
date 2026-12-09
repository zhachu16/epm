"""Per-period values typed as in a spreadsheet: ``"=20+30.1"`` as well as ``50.1``.

An entry is ``=`` and then numbers joined by ``+ - * /``, with signs and brackets: no
metrics, functions or powers. The model keeps the text, so the Excel export can write it
back as the formula it was; the engine uses its value.
"""

from __future__ import annotations

import ast
import math
import re
from functools import lru_cache

from ..formula.ir import Binary, Node, Num, Unary

# what may follow the "=": digits, a decimal point, an exponent, operators and brackets.
# Checked before Python reads the text, so 0x10, 1_000 or 2j are not numbers here.
_ALLOWED = re.compile(r"[0-9.eE+\-*/()\s]*")
# Python refuses 007 as a number; a spreadsheet reads it as 7
_LEADING_ZEROS = re.compile(r"(?<![\d.])0+(?=\d)")
_OPS = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/"}


class EntryError(ValueError):
    pass


@lru_cache(maxsize=4096)
def parse_entry(text: str) -> Node:
    """The arithmetic of an entry such as ``"=20+30.1"``; raises :class:`EntryError`."""
    if not text.startswith("="):
        raise EntryError(f"'{text}' is not a number or a formula starting with '='")
    body = text[1:]
    if not body.strip():
        raise EntryError(f"'{text}' has nothing after the '='")
    if not _ALLOWED.fullmatch(body) or "**" in body:
        raise EntryError(f"'{text}' may only hold numbers, + - * / and brackets, as in =20+30.1")
    try:
        tree = ast.parse(_LEADING_ZEROS.sub("", body.strip()), mode="eval")
    except SyntaxError:
        raise EntryError(f"'{text}' is not a valid formula of numbers") from None
    return _lower(tree.body, text)


def _lower(node: ast.AST, text: str) -> Node:
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return Num(float(node.value))
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub | ast.UAdd):
        op = "neg" if isinstance(node.op, ast.USub) else "pos"
        return Unary(op, _lower(node.operand, text))
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return Binary(_OPS[type(node.op)], _lower(node.left, text), _lower(node.right, text))
    raise EntryError(f"'{text}' may only hold numbers, + - * / and brackets, as in =20+30.1")


def _evaluate(node: Node) -> float:
    if isinstance(node, Num):
        return node.value
    if isinstance(node, Unary):
        v = _evaluate(node.operand)
        return -v if node.op == "neg" else v
    assert isinstance(node, Binary)
    a, b = _evaluate(node.left), _evaluate(node.right)
    if node.op == "+":
        return a + b
    if node.op == "-":
        return a - b
    if node.op == "*":
        return a * b
    if b == 0:
        raise EntryError("division by zero")
    return a / b


def entry_value(text: str) -> float:
    """The number an entry gives, to 15 significant digits as a spreadsheet keeps it:
    ``"=0.05+0.04"`` is 0.09, not 0.09000000000000001."""
    try:
        value = _evaluate(parse_entry(text))
    except EntryError as e:
        if str(e) == "division by zero":
            raise EntryError(f"'{text}' divides by zero") from None
        raise
    if not math.isfinite(value):
        raise EntryError(f"'{text}' does not give a finite number")
    return float(f"{value:.15g}")
