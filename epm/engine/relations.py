"""How each metric is calculated from the metrics it reads.

The dependency graph records *that* one metric reads another, and at what lag. This pass
records *how*: plain arithmetic that can be written out as a single expression, or
something that cannot (a function, a comparison, a loop). The Excel export and the UI's
breakdowns follow a chain only through arithmetic metrics; anything else is an end point
that contributes its calculated number.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal

from ..formula.ir import Binary, Call, FnCall, Node, Num, Ref, Unary, walk

if TYPE_CHECKING:
    from .engine import Engine

# Operators with the same meaning in a spreadsheet. `//` and `%` are left out: their
# spreadsheet counterparts are functions that round differently for negative numbers.
ARITHMETIC = frozenset({"+", "-", "*", "/", "**"})

Kind = Literal["input", "arithmetic", "complex"]
Reason = Literal["error", "custom_function", "function", "logic", "circular", "recurrence"]


@dataclass(frozen=True)
class Term:
    """One operand of a flat sum or product: a metric or a number, with its operator."""

    op: str  # "+" | "-" | "*" | "/"
    metric: str | None = None
    value: float | None = None

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"op": self.op}
        if self.metric is not None:
            out["metric"] = self.metric
        else:
            out["value"] = self.value
        return out


@dataclass(frozen=True)
class Relation:
    """``input``: a given number. ``arithmetic``: only + - * / ** on numbers and metrics.

    ``complex`` is everything else, with the ``reason`` and a sentence saying what it is.
    ``terms`` lists the operands of a formula that is one flat sum or product. A member of
    a loop can have them too: its formula is still a sum, though it is not solved as one.
    """

    kind: Kind
    reason: Reason | None = None
    detail: str | None = None
    terms: tuple[Term, ...] | None = None

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"kind": self.kind}
        if self.reason is not None:
            out["reason"] = self.reason
            out["detail"] = self.detail
        if self.terms is not None:
            out["terms"] = [t.to_dict() for t in self.terms]
        return out


def _calls(names: list[str]) -> str:
    return ", ".join(f"{n}()" for n in names)


def beyond_arithmetic(node: Node) -> tuple[Reason, str] | None:
    """Why a formula is more than arithmetic on numbers and metrics, or ``None`` if it isn't."""
    custom: set[str] = set()
    builtins: set[str] = set()
    operators: set[str] = set()
    for n in walk(node):
        if isinstance(n, FnCall):
            custom.add(n.func)
        elif isinstance(n, Call):
            builtins.add(n.func)
        elif isinstance(n, Binary) and n.op not in ARITHMETIC:
            operators.add(n.op)
        elif isinstance(n, Unary) and n.op == "not":
            operators.add("not")
    if custom:
        return "custom_function", f"uses the custom function {_calls(sorted(custom))}"
    if builtins:
        return "function", f"uses {_calls(sorted(builtins))}"
    if operators:
        return "logic", f"uses {', '.join(sorted(operators))}"
    return None


def _flatten(node: Node, ops: tuple[str, str], inverted: bool, out: list[tuple[str, Node]]) -> None:
    """Collect the operands of a chain of ``ops`` (direct, inverse) with their operators.

    Brackets are multiplied out: ``a - (b - c)`` gives ``+a -b +c``.
    """
    direct, inverse = ops
    if isinstance(node, Binary) and node.op in ops:
        _flatten(node.left, ops, inverted, out)
        _flatten(node.right, ops, inverted != (node.op == inverse), out)
    elif direct == "+" and isinstance(node, Unary) and node.op in ("neg", "pos"):
        _flatten(node.operand, ops, inverted != (node.op == "neg"), out)
    else:
        out.append((inverse if inverted else direct, node))


def flat_terms(node: Node) -> tuple[Term, ...] | None:
    """The operands of a formula that is one sum (of + and -) or one product (of * and /).

    Each operand must be a metric or a number; ``a * b + c`` has no flat form.
    """
    for ops in (("+", "-"), ("*", "/")):
        found: list[tuple[str, Node]] = []
        _flatten(node, ops, False, found)
        if all(isinstance(operand, Ref | Num) for _, operand in found):
            return tuple(
                Term(op, metric=operand.name)
                if isinstance(operand, Ref)
                else Term(op, value=float(operand.value))  # type: ignore[union-attr]
                for op, operand in found
            )
    return None


def classify(engine: Engine) -> dict[str, Relation]:
    """The relation of every metric in ``engine``."""
    structural: dict[str, tuple[Reason, str]] = {}
    for step in engine.steps:
        if step.kind == "circular":
            for m in step.members:
                structural[m] = ("circular", f"solved in circularity '{step.circularity}'")
        elif step.kind == "recurrence":
            for block in step.blocks:
                for m in block.members:
                    structural[m] = (
                        ("circular", f"solved in circularity '{block.circularity}'")
                        if block.circularity
                        else ("recurrence", "calculated period by period, through prev()")
                    )
    out: dict[str, Relation] = {}
    for name, cm in engine.metrics.items():
        if cm.kind != "formula":
            out[name] = Relation("input")
        elif cm.error is not None or cm.node is None:
            out[name] = Relation("complex", "error", "has errors")
        else:
            # what the formula itself does says more than the step it ended up in
            own = beyond_arithmetic(cm.node)
            why = own or structural.get(name)
            terms = None if own else flat_terms(cm.node)
            out[name] = (
                Relation("complex", *why, terms=terms)
                if why is not None
                else Relation("arithmetic", terms=terms)
            )
    return out
