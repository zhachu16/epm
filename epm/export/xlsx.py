"""Export a model's tables to an Excel workbook, one sheet per table.

Only tables are exported, with their calculated values. A cell whose metric is plain
arithmetic is written as a formula on the numbers behind it (see :mod:`.formulas`), with
its calculated value stored alongside, so the workbook also reads correctly in viewers
that do not recalculate. Every other cell is a plain number.
"""

from __future__ import annotations

import io
import re
from collections.abc import Iterable
from typing import Any

import numpy as np
import pandas as pd
import xlsxwriter
from xlsxwriter.format import Format
from xlsxwriter.worksheet import Worksheet

from ..engine import Engine, RunResult
from ..errors import EpmError
from ..formula.env import AxisInfo
from ..model.schema import Table, TableRow
from .formulas import Inliner

MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
EXTENSION = ".xlsx"

HEADER_ROW = 3  # below the title, the subtitle and a blank row
LABEL, UNIT, FIRST_VALUE = 0, 1, 2
MUTED = "#6B7280"


def table_metrics(engine: Engine, tables: Iterable[str] | None = None) -> list[str]:
    """The metrics a workbook of ``tables`` (default: all) needs values for.

    That is every metric in the tables and everything they are calculated from, since
    formulas are written out down to the numbers.
    """
    names = _table_names(engine, tables)
    rows = [r.metric for n in names for r in engine.model.tables[n].rows]
    return sorted(engine.graph.closure(m for m in rows if m in engine.metrics))


def export_xlsx(engine: Engine, result: RunResult, tables: Iterable[str] | None = None) -> bytes:
    """The workbook for ``tables`` (default: all of them), from the values in ``result``."""
    names = _table_names(engine, tables)
    inliner = Inliner(engine, result)
    buffer = io.BytesIO()
    book = xlsxwriter.Workbook(buffer, {"in_memory": True})
    book.set_properties({"title": engine.model.settings.name, "comments": "Exported from epm"})
    styles = _Styles(book)
    used: set[str] = set()
    for name in names:
        sheet = book.add_worksheet(_sheet_name(name, used))
        _write_table(sheet, name, engine, result, inliner, styles)
    book.close()
    return buffer.getvalue()


def _table_names(engine: Engine, tables: Iterable[str] | None) -> list[str]:
    known = engine.model.tables
    names = list(known) if tables is None else list(dict.fromkeys(tables))
    for name in names:
        if name not in known:
            raise EpmError("not_found", f"there is no table '{name}'")
    if not names:
        raise EpmError("no_tables", "there are no tables to export; add a table first")
    return names


def _sheet_name(name: str, used: set[str]) -> str:
    """A valid, unused sheet name: at most 31 characters, none of ``[]:*?/\\``."""
    base = re.sub(r"[\[\]:*?/\\]", "_", name).strip("'") or "Table"
    if base.lower() == "history":  # reserved by Excel
        base += "_"
    candidate, n = base[:31], 1
    while candidate.lower() in used:
        n += 1
        suffix = f" ({n})"
        candidate = base[: 31 - len(suffix)] + suffix
    used.add(candidate.lower())
    return candidate


class _Styles:
    """Cell formats, made once per combination (a workbook stores each only once)."""

    def __init__(self, book: xlsxwriter.Workbook):
        self.book = book
        self._made: dict[tuple, Format] = {}
        self.title = book.add_format({"bold": True, "font_size": 13})
        self.subtitle = book.add_format({"font_color": MUTED})
        self.section = book.add_format({"bold": True, "font_color": MUTED, "top": 0})

    def get(self, row: str | None = None, number: str | None = None, **more: Any) -> Format:
        key = (row, number, tuple(sorted(more.items())))
        if key not in self._made:
            spec: dict[str, Any] = dict(more)
            if number is not None:
                spec["num_format"] = number
            if row in ("subtotal", "total"):
                spec["bold"] = True
            if row == "total":
                spec["top"] = 1
            self._made[key] = self.book.add_format(spec)
        return self._made[key]


def _table_axis(engine: Engine, table: Table) -> AxisInfo | None:
    """The axis across the columns: the table's own, else that of its first series."""
    if table.axis in engine.axes:
        return engine.axes[table.axis]  # type: ignore[index]
    for row in table.rows:
        cm = engine.metrics.get(row.metric) if row.metric else None
        if cm is not None and isinstance(cm.shape, str) and cm.shape in engine.axes:
            return engine.axes[cm.shape]
    return None


def _period_label(axis: AxisInfo, position: int) -> str:
    label = str(axis.index[position])
    if axis.kind != "period":
        return label
    return label + ("A" if axis.historical[position] else "E")


def _number_format(unit: str | None, numbers: list[float]) -> str:
    """Decimals by unit and size, as the app shows them, but the same along a row."""
    key = (unit or "").strip().lower()
    if key == "%":
        return "0.0%"
    if key == "x":
        return '0.00"x"'
    largest = max((abs(v) for v in numbers), default=0.0)
    if largest >= 1000:
        return "#,##0.0"
    if largest >= 1 or largest == 0:
        return "#,##0.00"
    return "0.0000"


def _is_bool(value: Any) -> bool:
    if isinstance(value, pd.Series):
        return value.dtype == bool
    return isinstance(value, bool | np.bool_)


def _positions(engine: Engine, name: str, axis: AxisInfo | None) -> list[int | None]:
    """For each column, the metric's own axis position (``None``: nothing to show there).

    A scalar goes in the last column, as in the app; a series on another axis is matched
    by label.
    """
    shape = engine.metrics[name].shape
    if axis is None:
        return [None] if not isinstance(shape, str) else []
    if not isinstance(shape, str):
        return [None] * len(axis)
    if shape == axis.name:
        return list(range(len(axis)))
    own = {str(v): i for i, v in enumerate(engine.axes[shape].index)}
    return [own.get(str(v)) for v in axis.index]


def _write_text(sheet: Worksheet, r: int, column: int, text: str | None, fmt: Format) -> None:
    """Text from the model, as text: never as the formula or the link it may look like."""
    if text:
        sheet.write_string(r, column, text, fmt)
    else:
        sheet.write_blank(r, column, None, fmt)


def _write_table(
    sheet: Worksheet,
    name: str,
    engine: Engine,
    result: RunResult,
    inliner: Inliner,
    styles: _Styles,
) -> None:
    table = engine.model.tables[name]
    axis = _table_axis(engine, table)
    columns = len(axis) if axis is not None else 1
    model_name = engine.model.settings.name
    sheet.write_string(0, LABEL, name, styles.title)
    subtitle = " · ".join(t for t in (model_name, table.description) if t)
    sheet.write_string(1, LABEL, subtitle, styles.subtitle)

    head = styles.get(bold=True, bottom=1)
    _write_text(sheet, HEADER_ROW, LABEL, axis.name if axis is not None else None, head)
    sheet.write_string(HEADER_ROW, UNIT, "unit", head)
    right = styles.get(bold=True, bottom=1, align="right")
    for c in range(columns):
        text = _period_label(axis, c) if axis is not None else "value"
        sheet.write_string(HEADER_ROW, FIRST_VALUE + c, text, right)

    widest = len(name)
    for offset, row in enumerate(table.rows):
        r = HEADER_ROW + 1 + offset
        if row.header is not None:
            sheet.write_string(r, LABEL, row.header.upper(), styles.section)
            continue
        label = row.label or row.metric or ""
        widest = max(widest, len(label))
        _write_metric(sheet, r, row, label, engine, result, inliner, styles, axis, columns)

    sheet.set_column(LABEL, LABEL, min(max(widest + 2, 18), 60))
    sheet.set_column(UNIT, UNIT, 9)
    sheet.set_column(FIRST_VALUE, FIRST_VALUE + columns - 1, 13)
    sheet.freeze_panes(HEADER_ROW + 1, FIRST_VALUE)


def _write_metric(
    sheet: Worksheet,
    r: int,
    row: TableRow,
    label: str,
    engine: Engine,
    result: RunResult,
    inliner: Inliner,
    styles: _Styles,
    axis: AxisInfo | None,
    columns: int,
) -> None:
    name: str = row.metric  # type: ignore[assignment]
    text = styles.get(row.style)
    sheet.write_string(r, LABEL, label, text)
    if name not in engine.metrics:  # reported as a diagnostic; the row stays, empty
        return
    unit = engine.unit(name)
    _write_text(sheet, r, UNIT, unit, styles.get(row.style, font_color=MUTED))
    positions = _positions(engine, name, axis)
    scalar = not isinstance(engine.metrics[name].shape, str)
    if scalar and axis is not None:
        shown: list[int | None] = [len(axis) - 1]
    else:
        shown = [c for c, p in enumerate(positions) if p is not None or scalar]
    numbers = [inliner.number(name, positions[c]) for c in shown]
    fmt = styles.get(row.style, _number_format(unit, [v for v in numbers if v is not None]))
    boolean = _is_bool(result.values.get(name))
    for c in range(columns):
        column = FIRST_VALUE + c
        number = numbers[shown.index(c)] if c in shown else None
        if number is None:
            sheet.write_blank(r, column, None, fmt)
        elif boolean:
            sheet.write_boolean(r, column, bool(number), fmt)
        else:
            formula = inliner.formula(name, positions[c])
            if formula is None:
                sheet.write_number(r, column, number, fmt)
            else:
                sheet.write_formula(r, column, formula, fmt, number)
