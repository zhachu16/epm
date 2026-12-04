import type { AppState, Lag, RelationTerm, ValueDict } from "../api/types";

type Cell = number | boolean | null;

export interface BreakdownLine {
  op: string | null; // + − × ÷ where the formula is one sum or one product; otherwise null
  metric?: string; // absent for a number written in the formula itself
  value: Cell;
  unit: string | null;
  note: string | null; // when the value is not the same period's: "previous period", "all periods"
}

/** What one cell of a calculated metric is made of. */
export interface Breakdown {
  metric: string;
  period: string | null; // null for a scalar
  actual: boolean; // a historical period
  formula: string;
  value: Cell;
  unit: string | null;
  lines: BreakdownLine[];
  exact: boolean; // the lines, with their operators, add or multiply up to the value
  reported: string | null; // the source a historical value was read from, instead of the formula
  note: string; // how the Excel export writes this cell
}

const SYMBOL: Record<RelationTerm["op"], string> = { "+": "+", "-": "−", "*": "×", "/": "÷" };

/** The first operand of a sum or product carries no sign, as on paper. */
const symbol = (op: RelationTerm["op"], first: boolean) => (first && (op === "+" || op === "*") ? null : SYMBOL[op]);

function valueAt(value: ValueDict | null | undefined, period: string | null): Cell {
  if (!value) return null;
  if (value.axis === null) return value.value ?? null;
  return period === null ? null : (value.values?.[period] ?? null);
}

/**
 * Explain the value of metric `name` in `period`: the metrics and numbers its formula
 * combines, with their values there. Null for inputs, empty cells and formulas that read
 * nothing, which have nothing to break down.
 */
export function breakdown(state: AppState, name: string, period: string | null): Breakdown | null {
  const info = state.metrics[name];
  if (!info?.formula) return null;
  const at = info.axis ? period : null;
  const value = valueAt(info.value, at);
  if (value === null) return null;
  const axis = info.axis ? state.model.axes?.[info.axis] : undefined;
  const periods = (axis?.values ?? []).map(String);
  const actual = at !== null && (axis?.historical ?? []).map(String).includes(at);
  const base = { metric: name, period: at, actual, formula: info.formula, value, unit: info.unit };

  const history = state.model.metrics?.[name]?.history;
  if (history && actual) {
    const reported = history.item ? `${history.source} · ${history.item}` : history.source;
    return { ...base, lines: [], exact: false, reported, note: "Exported to Excel as a number." };
  }

  const read = (metric: string, lag: Lag): Pick<BreakdownLine, "value" | "unit" | "note"> => {
    const other = state.metrics[metric];
    const unit = other?.unit ?? null;
    if (!other?.value) return { value: null, unit, note: null };
    if (other.value.axis === null) return { value: other.value.value ?? null, unit, note: null };
    if (lag === null) return { value: null, unit, note: "all periods" };
    const index = at === null ? -1 : periods.indexOf(at) - lag;
    const note = lag === 0 ? null : lag === 1 ? "previous period" : `${lag} periods earlier`;
    return { value: index < 0 ? null : (other.value.values?.[periods[index]] ?? null), unit, note };
  };

  const terms = info.relation?.terms;
  const lines: BreakdownLine[] = terms
    ? terms.map((term, i) =>
        term.metric !== undefined
          ? { op: symbol(term.op, i === 0), metric: term.metric, ...read(term.metric, 0) }
          : { op: symbol(term.op, i === 0), value: term.value ?? null, unit: null, note: null },
      )
    : Object.entries(info.deps).map(([metric, lag]) => ({ op: null, metric, ...read(metric, lag) }));
  if (!lines.length) return null;

  const note =
    info.relation?.kind === "arithmetic"
      ? "Plain arithmetic: exported to Excel as a formula."
      : `Exported to Excel as a number: ${info.relation?.detail ?? "more than plain arithmetic"}.`;
  return { ...base, lines, exact: Boolean(terms), reported: null, note };
}
