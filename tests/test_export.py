"""Excel export: tables as sheets, arithmetic chains as formulas on numbers."""

import io
import re
from pathlib import Path

import openpyxl
import pytest
from typer.testing import CliRunner

from epm import EpmError, Workspace, load_model
from epm.cli import app
from epm.export import Inliner, table_metrics
from epm.export.formulas import MAX_CHARS, MAX_DEPTH
from epm.export.xlsx import HEADER_ROW, _sheet_name

LBO = Path(__file__).parents[1] / "examples" / "lbo"
FIRST = 3  # the first value column, 1-based: label, unit, values


# -- an independent reading of the formulas, with Excel's rules -------------------------------

TOKEN = re.compile(r"\s*(\d+(?:\.\d+)?(?:E[+-]?\d+)?|[-+*/^()])")


def excel(formula: str) -> float:
    """Evaluate ``=…`` as Excel does: a leading minus binds before ``^``, which reads from
    the left; then ``* /``, then ``+ -``."""
    assert formula.startswith("=")
    tokens = TOKEN.findall(formula[1:])
    assert "".join(tokens) == formula[1:], f"unexpected text in {formula}"
    position = 0

    def peek() -> str | None:
        return tokens[position] if position < len(tokens) else None

    def take() -> str:
        nonlocal position
        position += 1
        return tokens[position - 1]

    def atom() -> float:
        token = take()
        if token == "(":
            value = sums()
            assert take() == ")"
            return value
        return float(token)

    def signed() -> float:
        if peek() == "-":
            take()
            return -signed()
        if peek() == "+":
            take()
            return signed()
        return atom()

    def powers() -> float:
        value = signed()
        while peek() == "^":
            take()
            value = value ** signed()
        return value

    def products() -> float:
        value = powers()
        while peek() in ("*", "/"):
            value = value * powers() if take() == "*" else value / powers()
        return value

    def sums() -> float:
        value = products()
        while peek() in ("+", "-"):
            value = value + products() if take() == "+" else value - products()
        return value

    result = sums()
    assert position == len(tokens)
    return result


def test_the_reader_follows_excel_not_python():
    assert excel("=-2^2") == 4 and excel("=2^3^2") == 64
    assert excel("=2-3-4") == -5 and excel("=8/4/2") == 1 and excel("=1+2*3^2") == 19


# -- helpers ----------------------------------------------------------------------------------

AXES = {"fy": {"values": [2023, 2024, 2025, 2026], "historical": [2023, 2024]}}


def make(metrics: dict, tables: dict | None = None, **extra) -> Workspace:
    tables = tables or {"t": {"rows": [{"metric": m} for m in metrics]}}
    inputs = extra.pop("inputs", None)
    model = load_model(
        {"axes": AXES, "settings": {"default_axis": "fy"}, "metrics": metrics, "tables": tables}
        | extra
    )
    return Workspace(model, inputs)


def sheets(ws: Workspace, tables=None) -> tuple[openpyxl.Workbook, openpyxl.Workbook]:
    """The exported workbook twice: as written (formulas), and its stored values."""
    data = ws.export_xlsx(tables)
    return (
        openpyxl.load_workbook(io.BytesIO(data)),
        openpyxl.load_workbook(io.BytesIO(data), data_only=True),
    )


def rows(sheet) -> dict[str, list]:
    """Label → the cells of its value columns."""
    out = {}
    for row in sheet.iter_rows(min_row=HEADER_ROW + 2):
        if row[0].value is not None:
            out[row[0].value] = [c.value for c in row[FIRST - 1 :]]
    return out


def exported(ws: Workspace, table: str = "t") -> tuple[dict[str, list], dict[str, list]]:
    formulas, values = sheets(ws)
    return rows(formulas[table]), rows(values[table])


# -- the mapping ------------------------------------------------------------------------------


def test_an_arithmetic_chain_becomes_one_formula_on_numbers():
    ws = make({"a": {"value": 1.5}, "b": {"formula": "2 + 3"}, "c": {"formula": "b - a"}})
    written, stored = exported(ws)
    assert written["c"] == ["=(2+3)-1.5"] and stored["c"] == [3.5]
    assert written["b"] == ["=2+3"] and stored["b"] == [5]
    assert written["a"] == [1.5]  # an input is a number


def test_values_typed_as_formulas_are_written_as_typed():
    ws = make(
        {
            "a": {"value": {"2023": "=20+30.1", "2024": 5, "2025": "= 2*(3+4)"}},
            "b": {"formula": "a * 2"},
        }
    )
    written, stored = exported(ws)
    assert written["a"] == ["=20+30.1", 5, "=2*(3+4)", None]
    assert stored["a"] == [50.1, 5, 14, None]
    # a chain down to the numbers goes down to what was typed
    assert written["b"] == ["=(20+30.1)*2", "=5*2", "=(2*(3+4))*2", None]
    assert stored["b"] == [100.2, 10, 28, None]

    # a run that overrides the value writes the number it used
    inliner = Inliner(ws.engine, ws.run({"a": {"2023": 7.0, "2024": 5, "2025": 14}}))
    assert inliner.formula("a", 0) is None and inliner.number("a", 0) == 7
    assert inliner.formula("a", 2) == "=2*(3+4)"
    assert inliner.formula("b", 0) == "=7*2"


CSV = b"fy,revenue,cogs\n2023,100,60\n2024,110,66\n"


def test_anything_else_ends_the_chain_with_its_number():
    ws = make(
        {
            "growth": {"value": 0.1},
            "margin": {"value": 0.4},
            "revenue": {
                "formula": "prev(revenue) * (1 + growth)",
                "history": {"source": "actuals", "item": "revenue"},
            },
            "cogs": {
                "formula": "revenue * (1 - margin)",
                "history": {"source": "actuals", "item": "cogs"},
            },
            "gross_profit": {"formula": "revenue - cogs"},
            "capex": {"formula": "revenue * 0.05", "scope": "forecast"},
            "fcf": {"formula": "gross_profit - capex"},
        },
        sources={"actuals": {"file": "inputs/actuals.csv", "orientation": "columns"}},
        inputs={"inputs/actuals.csv": CSV},
    )
    written, stored = exported(ws)
    # prev() is not arithmetic, so revenue is numbers and the chain stops there
    assert written["revenue"] == pytest.approx([100, 110, 121, 133.1])
    # history fills the historical periods; the formula only counts after them
    assert written["cogs"] == [60, 66, "=121*(1-0.4)", "=133.1*(1-0.4)"]
    assert written["gross_profit"] == [
        "=100-60",
        "=110-66",
        "=121-(121*(1-0.4))",
        "=133.1-(133.1*(1-0.4))",
    ]
    # a forecast-only metric has nothing before the forecast, and neither do its dependants
    assert written["capex"] == [None, None, "=121*0.05", "=133.1*0.05"]
    assert written["fcf"][:2] == [None, None]
    assert written["fcf"][2] == "=(121-(121*(1-0.4)))-(121*0.05)"
    assert stored["fcf"][2:] == pytest.approx([121 * 0.4 - 6.05, 133.1 * 0.4 - 6.655])


def test_loops_and_custom_functions_are_numbers():
    ws = Workspace.open(LBO)
    engine = ws.engine
    inliner = Inliner(engine, ws.run())
    forecast = 4  # 2026
    for name in ("net_income", "interest_expense", "tlb_amortization", "revenue", "taxes"):
        assert engine.relations[name].kind == "complex"
        assert inliner.formula(name, forecast) is None
        assert inliner.number(name, forecast) is not None
    # arithmetic on top of them is a formula on their numbers
    debt = [inliner.number(n, forecast) for n in ("tlb_close", "notes_close", "revolver_close")]
    total = inliner.formula("total_debt", forecast)
    assert excel(total) == pytest.approx(sum(debt), rel=1e-12)
    assert total.count("+") == 2 and "(" not in total
    ws.close()


VALUES = {"a": 3, "b": 4, "c": 5, "low": -2.5, "two": 2}


@pytest.mark.parametrize(
    ("formula", "text"),
    [
        ("a - b - c", "=3-4-5"),
        ("a - (b - c)", "=3-(4-5)"),
        ("a + (b + c)", "=3+(4+5)"),  # kept: floating-point sums depend on their order
        ("a / b / c", "=3/4/5"),
        ("a / (b * c)", "=3/(4*5)"),
        ("a * (b + c)", "=3*(4+5)"),
        ("a + b * c", "=3+4*5"),
        ("-a ** two", "=-(3^2)"),  # Excel alone would read -3^2 as 9
        ("(-a) ** two", "=(-3)^2"),
        ("two ** a ** two", "=2^(3^2)"),  # Excel alone would read 2^3^2 as 64
        ("(two ** a) ** two", "=(2^3)^2"),
        ("a ** -two", "=3^(-2)"),
        ("a - low", "=3-(-2.5)"),
        ("low ** two", "=(-2.5)^2"),
        ("-low", "=-(-2.5)"),
        ("low + a", "=-2.5+3"),
        ("a * -b", "=3*(-4)"),
        ("-a * b", "=-3*4"),
        ("-(a + b) * c", "=-(3+4)*5"),
        ("+a - +b", "=3-4"),
        ("a - 1e-7", "=3-1E-07"),
        ("(a + b) * (a - b) / (c ** two - 1)", "=(3+4)*(3-4)/(5^2-1)"),
    ],
)
def test_operators_are_written_as_excel_reads_them(formula, text):
    ws = make({**{k: {"value": v} for k, v in VALUES.items()}, "x": {"formula": formula}})
    written, stored = exported(ws)
    assert written["x"] == [text]
    assert excel(text) == pytest.approx(stored["x"][0], rel=1e-12)
    assert stored["x"][0] == pytest.approx(float(ws.run()["x"]), rel=1e-12)


def test_a_metric_that_is_another_one_takes_its_formula():
    ws = make(
        {"a": {"value": 3}, "b": {"formula": "a * 2"}, "c": {"formula": "b"}, "d": {"formula": "a"}}
    )
    written, _ = exported(ws)
    assert written["c"] == ["=3*2"]  # not =(3*2)
    assert written["d"] == [3]  # a number, not =3


def test_where_excel_would_differ_the_value_is_written():
    ws = make(
        {
            "zero": {"value": 0},
            "one": {"value": 1},
            "infinite": {"formula": "one / zero"},
            "back": {"formula": "one / infinite"},  # 0 here, #DIV/0! in Excel
            "power": {"formula": "zero ** zero"},  # 1 here, #NUM! in Excel
            "root": {"formula": "(zero - 8) ** (one / 3)"},  # not a number in either
            "gaps": {"value": {"2023": 1, "2024": None, "2025": 3, "2026": 4}},
            "more": {"formula": "gaps + one"},
            "fine": {"formula": "one + one"},
        }
    )
    written, _ = exported(ws)
    assert written["infinite"] == [None, None, None, None]
    assert written["back"][-1] == 0
    assert written["power"][-1] == 1
    assert written["root"] == [None, None, None, None]
    assert written["more"] == ["=1+1", None, "=3+1", "=4+1"]
    assert written["fine"][-1] == "=1+1"


def test_a_formula_from_rounded_numbers_must_still_give_the_value():
    # Excel keeps 15 digits of a number in a formula; here that loses the whole difference
    ws = make(
        {
            "big": {"value": 1000000000000000.25},
            "near": {"value": 1000000000000000.0},
            "difference": {"formula": "big - near"},
            "fine": {"formula": "0.1 + 0.2"},
        }
    )
    written, stored = exported(ws)
    assert written["difference"] == [0.25]
    assert written["fine"] == ["=0.1+0.2"] and stored["fine"] == [pytest.approx(0.3)]


def nesting(formula: str) -> int:
    depth = deepest = 0
    for ch in formula:
        depth += (ch == "(") - (ch == ")")
        deepest = max(deepest, depth)
    return deepest


def test_long_chains_stay_within_what_excel_accepts():
    metrics: dict = {"m0": {"value": 1.5}, "x": {"value": 1.123456789}}
    for i in range(1, 200):
        metrics[f"m{i}"] = {"formula": f"m{i - 1} * 1.01 + x"}
    for i in range(80):
        metrics[f"w{i}"] = {
            "formula": " + ".join(f"x * {j}.{i + 1}5 / (x + {j})" for j in range(1, 9))
        }
    metrics["wide"] = {"formula": " + ".join(f"w{i}" for i in range(80))}
    ws = make(metrics, {"t": {"rows": [{"metric": m} for m in ("m60", "m199", "w3", "wide")]}})
    written, stored = exported(ws)
    values = ws.run()
    for name in ("m60", "m199", "w3", "wide"):
        [formula] = written[name]
        assert formula.startswith("=") and len(formula) <= MAX_CHARS
        assert nesting(formula) <= MAX_DEPTH
        assert excel(formula) == pytest.approx(float(values[name]), rel=1e-9)
        assert stored[name] == [pytest.approx(float(values[name]), rel=1e-12)]
    assert nesting(written["m60"][0]) == 59  # the whole chain, down to m0
    assert "(" in written["m199"][0]  # part of the chain, the rest as its number
    assert written["wide"][0].count("(") < written["w3"][0].count("(") * 80  # some as numbers


# -- the workbook -----------------------------------------------------------------------------


def test_the_lbo_workbook():
    ws = Workspace.open(LBO)
    formulas, values = sheets(ws)
    assert formulas.sheetnames == list(ws.model.tables)
    run = ws.run()

    income = formulas["income_statement"]
    assert income["A1"].value == "income_statement" and income["A1"].font.b
    assert income["A2"].value.startswith("Project Atlas LBO")
    header = [c.value for c in income[HEADER_ROW + 1]]
    assert header[:2] == ["fy", "unit"]
    assert header[2:] == [
        "2022A",
        "2023A",
        "2024A",
        "2025E",
        "2026E",
        "2027E",
        "2028E",
        "2029E",
        "2030E",
    ]
    assert income.freeze_panes == "C5"

    count = 0
    for name, table in ws.model.tables.items():
        sheet, stored = formulas[name], values[name]
        for offset, row in enumerate(table.rows):
            r = HEADER_ROW + 2 + offset
            if row.header is not None:
                assert sheet.cell(r, 1).value == row.header.upper()
                continue
            assert sheet.cell(r, 1).value == (row.label or row.metric)
            assert sheet.cell(r, 2).value == (ws.engine.unit(row.metric) or None)
            value = run[row.metric]
            series = hasattr(value, "iloc")
            for c in range(FIRST, sheet.max_column + 1):
                cell, cached = sheet.cell(r, c).value, stored.cell(r, c).value
                want = float(value.iloc[c - FIRST]) if series else float(value)
                if want != want:  # before a forecast-only metric starts
                    assert cell is None
                    continue
                assert cached == pytest.approx(want, rel=1e-12)
                if isinstance(cell, str):
                    count += 1
                    assert excel(cell) == pytest.approx(want, rel=1e-9)
                    assert ws.engine.relations[row.metric].kind == "arithmetic"
    assert count > 100

    cells = rows(formulas["income_statement"])
    assert cells["gross_profit"][0] == "=820-492"
    assert cells["gross_profit"][3] == "=1080-(1080*(1-0.42))"
    assert all(not isinstance(v, str) for v in cells["net_income"])  # solved in the loop
    assert rows(formulas["sources_and_uses"])["Term loan B"] == ["=4*230"]
    ws.close()


def test_layout_of_scalars_units_and_styles():
    ws = make(
        {
            "revenue": {
                "value": {"2023": 900, "2024": 1000, "2025": 1100, "2026": 1250},
                "unit": "USD m",
            },
            "margin": {"value": 0.25, "unit": "%"},
            "profit": {"formula": "revenue * margin", "unit": "USD m"},
            "multiple": {"formula": "12.5 - margin", "unit": "x"},
            "small": {"formula": "margin / 100"},
            "big": {"formula": "revenue > 1000"},
            "weighted": {"formula": "big * revenue"},
        },
        {
            "summary": {
                "description": "Headline numbers",
                "rows": [
                    {"header": "Operations"},
                    {"metric": "revenue", "label": "Revenue"},
                    {"metric": "profit", "label": "Profit", "style": "total"},
                    {"metric": "margin", "style": "subtotal"},
                    {"metric": "multiple"},
                    {"metric": "small"},
                    {"metric": "big"},
                    {"metric": "weighted"},
                ],
            },
            "scalars": {"rows": [{"metric": "margin"}, {"metric": "multiple"}]},
        },
    )
    formulas, values = sheets(ws)
    sheet = formulas["summary"]
    assert sheet["A2"].value == "Untitled model · Headline numbers"
    cells = rows(sheet)
    assert list(cells) == [
        "OPERATIONS",
        "Revenue",
        "Profit",
        "margin",
        "multiple",
        "small",
        "big",
        "weighted",
    ]
    # a scalar in a table of periods sits in the last column, as in the app
    assert cells["margin"] == [None, None, None, 0.25]
    assert cells["multiple"] == [None, None, None, "=12.5-0.25"]
    assert cells["Profit"] == ["=900*0.25", "=1000*0.25", "=1100*0.25", "=1250*0.25"]
    assert cells["big"] == [False, False, True, True]
    assert cells["weighted"] == ["=0*900", "=0*1000", "=1*1100", "=1*1250"]
    by_label = {row[0].value: row for row in sheet.iter_rows(min_row=HEADER_ROW + 2)}
    assert by_label["Revenue"][2].number_format == "#,##0.0"
    assert by_label["Profit"][2].number_format == "#,##0.00"
    assert by_label["margin"][5].number_format == "0.0%"
    assert by_label["multiple"][5].number_format == '0.00"x"'
    assert by_label["small"][5].number_format == "0.0000"
    assert by_label["Profit"][0].font.b and by_label["Profit"][2].font.b
    assert by_label["Profit"][2].border.top.style == "thin"
    assert by_label["margin"][0].font.b and not by_label["Revenue"][0].font.b
    assert by_label["Revenue"][1].value == "USD m"
    # a table of scalars has one column of values
    assert [c.value for c in formulas["scalars"][HEADER_ROW + 1]] == [None, "unit", "value"]
    assert rows(formulas["scalars"]) == {"margin": [0.25], "multiple": ["=12.5-0.25"]}
    assert rows(values["scalars"])["multiple"] == [12.25]


def test_tables_are_chosen_by_name():
    ws = Workspace.open(LBO)
    formulas, _ = sheets(ws, ["returns", "cash_flow"])
    assert formulas.sheetnames == ["returns", "cash_flow"]
    assert "revenue" in table_metrics(ws.engine, ["income_statement"])
    assert "moic" not in table_metrics(ws.engine, ["income_statement"])
    with pytest.raises(EpmError, match="no table 'nope'") as e:
        ws.export_xlsx(["nope"])
    assert e.value.code == "not_found"
    ws.close()
    empty = Workspace(load_model({"metrics": {"a": {"value": 1}}}))
    with pytest.raises(EpmError, match="no tables to export") as e:
        empty.export_xlsx()
    assert e.value.code == "no_tables"


def test_rows_that_cannot_be_shown_stay_empty():
    ws = make(
        {"a": {"value": 2}, "bad": {"formula": "a +"}, "after": {"formula": "bad * 2"}},
        {"t": {"rows": [{"metric": "a"}, {"metric": "bad"}, {"metric": "after"}]}},
    )
    written, _ = exported(ws)
    assert written == {"a": [2], "bad": [None], "after": [None]}


def test_text_from_the_model_stays_text():
    """A unit or a label is never written as the formula or the link it may look like."""
    ws = make(
        {
            "a": {"value": 2, "unit": "=1+1"},
            "b": {"formula": "a * 2", "unit": "http://example.invalid/x"},
            "c": {"formula": "a + b", "unit": "@SUM(1)"},
        },
        {
            "t": {
                "description": "=2+2",
                "rows": [
                    {"header": "=3+3"},
                    {"metric": "a", "label": "=4+4"},
                    {"metric": "b", "label": "+5"},
                    {"metric": "c", "label": "-6"},
                ],
            }
        },
    )
    sheet = openpyxl.load_workbook(io.BytesIO(ws.export_xlsx()))["t"]
    cells = [cell for row in sheet.iter_rows() for cell in row if cell.value is not None]
    text = [cell for cell in cells if cell.column < FIRST]
    assert {cell.data_type for cell in text} == {"s"} and not any(c.hyperlink for c in cells)
    assert [c.value for c in sheet["B"] if c.value][1:] == [
        "=1+1",
        "http://example.invalid/x",
        "@SUM(1)",
    ]
    # below the title and the subtitle; these are scalars, so the header names no axis
    assert [c.value for c in sheet["A"] if c.value][2:] == ["=3+3", "=4+4", "+5", "-6"]
    # the only formulas are the ones made of numbers
    assert [c.value for c in cells if c.data_type == "f"] == ["=2*2", "=2+(2*2)"]


def test_sheet_names_are_made_valid_and_unique():
    used: set[str] = set()
    assert _sheet_name("income_statement", used) == "income_statement"
    assert _sheet_name("Income_Statement", used) == "Income_Statement (2)"  # Excel ignores case
    long = _sheet_name("a" * 40, used)
    assert long == "a" * 31 and _sheet_name("a" * 40, used) == "a" * 27 + " (2)"
    assert _sheet_name("a/b[c]:d*e?f\\g", used) == "a_b_c__d_e_f_g"
    assert _sheet_name("history", used) == "history_"


def test_fm_export(tmp_path):
    runner = CliRunner()
    target = tmp_path / "lbo.xlsx"
    result = runner.invoke(app, ["-m", str(LBO), "export", str(target)], catch_exceptions=False)
    assert result.exit_code == 0 and "exported 6 tables" in result.stdout
    assert openpyxl.load_workbook(target).sheetnames[0] == "sources_and_uses"
    one = runner.invoke(
        app, ["-m", str(LBO), "--json", "export", str(target), "--table", "returns"]
    )
    assert one.exit_code == 0 and '"tables": ["returns"]' in one.stdout
    assert openpyxl.load_workbook(target).sheetnames == ["returns"]
    wrong = runner.invoke(app, ["-m", str(LBO), "export", str(tmp_path / "lbo.xls")])
    assert wrong.exit_code == 1 and "ending in .xlsx" in wrong.stderr
