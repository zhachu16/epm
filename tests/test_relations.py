"""How metrics are classified: an input, plain arithmetic, or something more."""

import pytest

from epm import Workspace, load_model
from epm.engine.relations import beyond_arithmetic, flat_terms
from epm.formula import parse_formula

FUNCTIONS = """from epm import function


@function
def double(x):
    return x * 2
"""


def relations(metrics: dict, **extra) -> dict:
    model = load_model(
        {
            "axes": {"fy": {"values": [2024, 2025, 2026], "historical": [2024]}},
            "settings": {"default_axis": "fy"},
            "metrics": metrics,
            **extra,
        }
    )
    ws = Workspace(model, functions=FUNCTIONS if "doubled" in metrics else None)
    try:
        return {name: r.to_dict() for name, r in ws.engine.relations.items()}
    finally:
        ws.close()


def test_inputs_arithmetic_and_complex():
    found = relations(
        {
            "a": {"value": 1.5},
            "series": {"value": {"2024": 1, "2025": 2, "2026": 3}},
            "b": {"formula": "2 + 3"},
            "c": {"formula": "b - a"},
            "power": {"formula": "(1 + a) ** 2 / -b"},
            "growth": {"formula": "prev(growth, init=1) * 1.1"},
            "capped": {"formula": "min(series, 2)"},
            "flag": {"formula": "series > 1"},
            "either": {"formula": "a if flag else b"},
            "whole": {"formula": "series // 2 + series % 2"},
            "doubled": {"formula": "double(series)"},
            "broken": {"formula": "nothing + 1"},
        }
    )
    assert found["a"] == {"kind": "input"} and found["series"] == {"kind": "input"}
    assert found["b"]["kind"] == found["c"]["kind"] == found["power"]["kind"] == "arithmetic"
    assert (found["growth"]["reason"], found["growth"]["detail"]) == ("function", "uses prev()")
    assert found["capped"]["detail"] == "uses min()"
    assert (found["flag"]["reason"], found["flag"]["detail"]) == ("logic", "uses >")
    assert found["either"]["detail"] == "uses where()"  # a conditional is where()
    assert found["whole"] == {"kind": "complex", "reason": "logic", "detail": "uses %, //"}
    assert found["doubled"]["reason"] == "custom_function"
    assert found["doubled"]["detail"] == "uses the custom function double()"
    assert found["broken"] == {"kind": "complex", "reason": "error", "detail": "has errors"}


def test_loops_are_complex_even_when_their_formulas_are_arithmetic():
    found = relations(
        {
            "opening": {"formula": "prev(closing, init=100)", "axis": "fy"},
            "flow": {"value": 10},
            "closing": {"formula": "opening + flow"},
            "debt": {"value": 1000},
            "interest": {"formula": "0.05 * (debt - cash_after)"},
            "cash_after": {"formula": "200 - interest"},
            "outside": {"formula": "closing + interest"},
        },
        circularities={"interest_loop": {"metrics": ["interest", "cash_after"]}},
    )
    assert found["opening"]["detail"] == "uses prev()"
    assert found["closing"]["reason"] == "recurrence"
    assert found["interest"]["reason"] == found["cash_after"]["reason"] == "circular"
    assert found["interest"]["detail"] == "solved in circularity 'interest_loop'"
    assert found["outside"]["kind"] == "arithmetic"  # reads loops, but is not in one
    # a loop member's formula is still a sum, so its operands can be shown with their signs
    assert found["closing"]["terms"] == [
        {"op": "+", "metric": "opening"},
        {"op": "+", "metric": "flow"},
    ]
    assert found["cash_after"]["terms"] == [
        {"op": "+", "value": 200.0},
        {"op": "-", "metric": "interest"},
    ]
    assert "terms" not in found["interest"]  # a product of a sum is neither
    assert "terms" not in found["opening"]  # nor is a function call


@pytest.mark.parametrize(
    ("formula", "terms"),
    [
        ("a - b", [("+", "a"), ("-", "b")]),
        ("a - (b - c) + 2", [("+", "a"), ("-", "b"), ("+", "c"), ("+", 2.0)]),
        ("-a + b", [("-", "a"), ("+", "b")]),
        ("-(a + b)", [("-", "a"), ("-", "b")]),
        ("a", [("+", "a")]),
        ("a * b / 365", [("*", "a"), ("*", "b"), ("/", 365.0)]),
        ("a / (b * c)", [("*", "a"), ("/", "b"), ("/", "c")]),
        ("a / (b / c)", [("*", "a"), ("/", "b"), ("*", "c")]),
        ("a * b + c", None),
        ("a * (b + c)", None),
        ("a ** 2", None),
        ("-a * b", None),
    ],
)
def test_flat_terms(formula, terms):
    found = flat_terms(parse_formula(formula))
    if terms is None:
        assert found is None
    else:
        assert [(t.op, t.metric if t.metric is not None else t.value) for t in found] == terms


def test_beyond_arithmetic_names_what_it_found():
    assert beyond_arithmetic(parse_formula("a + b * (c - 1) / d ** 2")) is None
    assert beyond_arithmetic(parse_formula("max(prev(a), 0)")) == ("function", "uses max(), prev()")
    assert beyond_arithmetic(parse_formula("a > 0 and not b")) == ("logic", "uses >, and, not")


def test_the_example_lbo():
    ws = Workspace.open("examples/lbo")
    try:
        found = ws.engine.relations
    finally:
        ws.close()
    assert found["tax_rate"].kind == "input"
    assert found["gross_profit"].kind == "arithmetic"
    assert [t.to_dict() for t in found["gross_profit"].terms] == [
        {"op": "+", "metric": "revenue"},
        {"op": "-", "metric": "cogs"},
    ]
    assert found["financing_fees"].kind == "arithmetic" and found["financing_fees"].terms is None
    assert found["revenue"].detail == "uses prev()"
    assert found["tlb_amortization"].reason == "custom_function"
    assert found["net_income"].detail == "solved in circularity 'average_balance_interest'"
    assert [(t.op, t.metric) for t in found["net_income"].terms] == [("+", "ebt"), ("-", "taxes")]
    assert found["equity_irr"].detail == "uses irr()"
