"""Write a chain of arithmetic metrics out as one spreadsheet formula on numbers.

``c = b - a``, ``b = 2 + 3``, ``a = 1.5`` gives ``=(2+3)-1.5`` for ``c``: every arithmetic
metric on the way is replaced by its own expression, in brackets, down to the numbers. A
metric that is not plain arithmetic (see :mod:`epm.engine.relations`), or whose value in
that period does not come from its formula, ends the chain and contributes its number. A
per-period value typed as a formula of numbers, ``"=20+30.1"``, is written as that formula.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Any

import numpy as np
import pandas as pd

from ..engine import Engine, RunResult
from ..formula.ir import Binary, Node, Num, Ref, Unary

# Excel accepts 8192 characters of formula text and 16384 bytes once parsed. Brackets
# nested deeper than its limit for functions (64) are not known to be safe either.
MAX_CHARS = 8000
MAX_BYTES = 12000
MAX_DEPTH = 60

# How tightly the outermost operator of a piece of text binds. SIGNED is a leading minus.
SIGNED, SUM, PRODUCT, POWER, ATOM = range(5)
LEVELS = {"+": SUM, "-": SUM, "*": PRODUCT, "/": PRODUCT, "**": POWER}
SYMBOLS = {"**": "^"}


@dataclass(frozen=True)
class Piece:
    """Spreadsheet text for part of a formula."""

    text: str
    level: int
    value: float  # what the text evaluates to
    size: int = 9  # bytes once parsed: 9 for a number, 1 for an operator or a bracket pair
    depth: int = 0  # nested brackets
    number: bool = False  # a single number, with no operator
    inner: Piece | None = None  # what the outermost brackets hold, if they hold all of it

    @property
    def fits(self) -> bool:
        return len(self.text) < MAX_CHARS and self.size <= MAX_BYTES and self.depth <= MAX_DEPTH


def number_text(value: float) -> str:
    """A number as Excel reads it in a formula: 15 significant digits, ``E`` for exponents."""
    return "0" if value == 0 else format(abs(value), ".15g").upper()


def literal(value: float) -> Piece:
    text = number_text(value)
    if value < 0:
        return Piece("-" + text, SIGNED, -float(text), size=10, number=True)
    return Piece(text, ATOM, float(text), number=True)


def bracket(piece: Piece) -> Piece:
    return replace(
        piece,
        text=f"({piece.text})",
        level=ATOM,
        size=piece.size + 1,
        depth=piece.depth + 1,
        number=False,
        inner=piece,
    )


def _apply(op: str, a: float, b: float) -> float:
    """The operator as Excel computes it; raises where Excel would show an error."""
    if op == "+":
        out = a + b
    elif op == "-":
        out = a - b
    elif op == "*":
        out = a * b
    elif op == "/":
        out = a / b
    else:
        if a == 0 and b == 0:
            raise ArithmeticError("0^0")
        out = math.pow(a, b)
    if not math.isfinite(out):
        raise ArithmeticError("not finite")
    return out


def render(node: Node, operands: dict[str, Piece]) -> Piece:
    """Spreadsheet text for an arithmetic formula, each metric replaced by its operand.

    Brackets are added wherever Excel's reading would differ from the formula's: it
    applies a leading minus before ``^`` and reads ``a^b^c`` from the left.
    """
    if isinstance(node, Num):
        return literal(float(node.value))
    if isinstance(node, Ref):
        return operands[node.name]
    if isinstance(node, Unary):
        inner = render(node.operand, operands)
        if node.op == "pos":
            return inner
        if inner.level < ATOM:
            inner = bracket(inner)
        return Piece("-" + inner.text, SIGNED, -inner.value, inner.size + 1, inner.depth)
    assert isinstance(node, Binary)
    level = LEVELS[node.op]
    left, right = render(node.left, operands), render(node.right, operands)
    value = _apply(node.op, left.value, right.value)
    loose_left = left.level < ATOM if level == POWER else SIGNED < left.level < level
    if loose_left:
        left = bracket(left)
    if right.level <= level:
        right = bracket(right)
    return Piece(
        left.text + SYMBOLS.get(node.op, node.op) + right.text,
        level,
        value,
        left.size + right.size + 1,
        max(left.depth, right.depth),
    )


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))


class Inliner:
    """The formulas of one run's values, by metric and axis position."""

    def __init__(self, engine: Engine, result: RunResult):
        self.engine = engine
        self.result = result
        self._arrays: dict[str, np.ndarray | None] = {}  # 0-d for a scalar
        self._pieces: dict[tuple[str, int | None], Piece | None] = {}

    def formula(self, name: str, position: int | None = None) -> str | None:
        """``=…`` for a metric at an axis position (``None`` for a scalar), if it has one.

        ``None`` means the cell is written as a plain value: the metric is not arithmetic
        there, a number in its chain is missing, or Excel would not give the same result.
        """
        piece = self._piece(name, position)
        return None if piece is None or piece.number else "=" + piece.text

    def number(self, name: str, position: int | None = None) -> float | None:
        """The calculated value as a finite number, or ``None``.

        ``position`` picks the period of a series and is ignored for a scalar.
        """
        if name not in self._arrays:
            self._arrays[name] = self._array(name)
        data = self._arrays[name]
        if data is None:
            return None
        if data.ndim == 0:
            value = float(data)
        elif position is None or not 0 <= position < data.size:
            return None
        else:
            value = float(data[position])
        return value if math.isfinite(value) else None

    def _array(self, name: str) -> np.ndarray | None:
        status = self.result.status.get(name)
        value: Any = self.result.values.get(name)
        if value is None or status is None or status.state in ("error", "blocked"):
            return None
        try:
            return (
                value.to_numpy(dtype=float)
                if isinstance(value, pd.Series)
                else np.asarray(float(value))
            )
        except (TypeError, ValueError):
            return None

    def _piece(self, name: str, position: int | None) -> Piece | None:
        key = (name, position)
        if key not in self._pieces:
            self._pieces[key] = None  # a loop is never arithmetic, but never recurse into one
            self._pieces[key] = self._build(name, position)
        return self._pieces[key]

    def _build(self, name: str, position: int | None) -> Piece | None:
        engine = self.engine
        cm = engine.metrics.get(name)
        if cm is not None and position in cm.entries:
            return self._entry(cm.entries[position], self.number(name, position))
        if cm is None or engine.relations[name].kind != "arithmetic":
            return None
        if not engine.computed_at(name, position):
            return None
        want = self.number(name, position)
        if want is None:
            return None
        numbers: dict[str, Piece] = {}
        chains: dict[str, Piece] = {}
        for ref in cm.refs:
            at = position if isinstance(engine.metrics[ref].shape, str) else None
            value = self.number(ref, at)
            if value is None:
                return None
            numbers[ref] = literal(value)
            chain = self._piece(ref, at)
            if chain is not None and not chain.number:
                chains[ref] = bracket(chain)
        while True:
            try:
                piece = render(cm.node, {**numbers, **chains})  # type: ignore[arg-type]
            except (ArithmeticError, ValueError):
                return None
            if piece.fits:
                break
            if not chains:
                return None
            # too much for one cell: the longest (or deepest) chain is written as its number
            deep = piece.depth > MAX_DEPTH
            del chains[max(chains, key=lambda r: (deep and chains[r].depth, len(chains[r].text)))]
        if not _close(piece.value, want):
            return None
        # `b = a` is a's own formula, not that formula in brackets
        return piece.inner if piece.inner is not None else piece

    @staticmethod
    def _entry(node: Node, want: float | None) -> Piece | None:
        """A value typed as ``=20+30.1``, unless the run gave it another value (an override)."""
        if want is None:
            return None
        try:
            piece = render(node, {})
        except (ArithmeticError, ValueError):
            return None
        if not piece.fits or not _close(piece.value, want):
            return None
        return piece.inner if piece.inner is not None else piece
