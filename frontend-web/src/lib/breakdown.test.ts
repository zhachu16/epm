import { describe, expect, it } from "vitest";
import type { AppState, MetricInfo, Relation, ValueDict } from "../api/types";
import { breakdown } from "./breakdown";

function metric(formula: string | null, value: ValueDict, deps: MetricInfo["deps"], relation: Relation, unit: string | null = null): MetricInfo {
  return {
    kind: formula ? "formula" : "value",
    axis: value.axis,
    unit,
    scope: "all",
    folder: null,
    description: null,
    formula,
    deps,
    used_by: [],
    relation,
    status: null,
    value,
    fingerprint: null,
    circularity: null,
    group: "g",
  };
}

const series = (values: number[]): ValueDict => ({ axis: "fy", values: Object.fromEntries(values.map((v, i) => [String(2024 + i), v])) });
const scalar = (value: number): ValueDict => ({ axis: null, value });
const plus = (metric: string) => ({ op: "+" as const, metric });

const state = {
  model: {
    axes: { fy: { values: [2024, 2025, 2026], historical: [2024] } },
    metrics: { revenue: { formula: "prev(revenue) * (1 + growth)", history: { source: "is", item: "Revenue" } } },
  },
  metrics: {
    a: metric(null, scalar(1.5), {}, { kind: "input" }),
    b: metric("2 + 3", scalar(5), {}, { kind: "arithmetic", terms: [{ op: "+", value: 2 }, { op: "+", value: 3 }] }),
    c: metric("b - a", scalar(3.5), { b: 0, a: 0 }, { kind: "arithmetic", terms: [plus("b"), { op: "-", metric: "a" }] }),
    growth: metric(null, scalar(0.1), {}, { kind: "input" }, "%"),
    revenue: {
      ...metric("prev(revenue) * (1 + growth)", series([100, 110, 121]), { revenue: 1, growth: 0 }, { kind: "complex", reason: "function", detail: "uses prev()" }),
      kind: "formula+history",
    },
    cogs: metric("revenue * (1 - 0.6)", series([40, 44, 48.4]), { revenue: 0 }, { kind: "arithmetic" }),
    profit: metric("revenue - cogs", series([60, 66, 72.6]), { revenue: 0, cogs: 0 }, { kind: "arithmetic", terms: [plus("revenue"), { op: "-", metric: "cogs" }] }),
    margin: metric("profit / revenue", series([0.6, 0.6, 0.6]), { profit: 0, revenue: 0 }, { kind: "arithmetic", terms: [{ op: "*", metric: "profit" }, { op: "/", metric: "revenue" }] }, "%"),
    net: {
      ...metric("profit - tax", series([50, 55, 60.5]), { profit: 0, tax: 0 }, { kind: "complex", reason: "circular", detail: "solved in circularity 'loop'", terms: [plus("profit"), { op: "-", metric: "tax" }] }),
      circularity: "loop",
    },
    tax: metric("net * 0.2", series([10, 11, 12.1]), { net: 0 }, { kind: "complex", reason: "circular", detail: "solved in circularity 'loop'", terms: [{ op: "*", metric: "net" }, { op: "*", value: 0.2 }] }),
    peak: metric("max(revenue)", scalar(121), { revenue: null }, { kind: "complex", reason: "function", detail: "uses max()" }),
    year: metric("period()", series([2024, 2025, 2026]), {}, { kind: "complex", reason: "function", detail: "uses period()" }),
    late: metric("revenue * 1", { axis: "fy", values: { "2024": null, "2025": 110, "2026": 121 } }, { revenue: 0 }, { kind: "arithmetic", terms: [{ op: "*", metric: "revenue" }, { op: "*", value: 1 }] }),
  },
} as unknown as AppState;

const lines = (name: string, period: string | null) => breakdown(state, name, period)?.lines.map((l) => [l.op, l.metric ?? "number", l.value, l.note]);

describe("breakdown", () => {
  it("lists the operands of a sum with their signs and values", () => {
    const found = breakdown(state, "profit", "2025")!;
    expect(lines("profit", "2025")).toEqual([
      [null, "revenue", 110, null],
      ["−", "cogs", 44, null],
    ]);
    expect([found.value, found.period, found.actual, found.exact]).toEqual([66, "2025", false, true]);
    expect(found.note).toContain("as a formula");
    expect(breakdown(state, "profit", "2024")!.actual).toBe(true);
  });

  it("lists the operands of a product, and numbers written in the formula", () => {
    expect(lines("margin", "2026")).toEqual([
      [null, "profit", 72.6, null],
      ["÷", "revenue", 121, null],
    ]);
    expect(lines("b", null)).toEqual([
      [null, "number", 2, null],
      ["+", "number", 3, null],
    ]);
    expect(lines("c", "2026")).toEqual([
      [null, "b", 5, null],
      ["−", "a", 1.5, null],
    ]);
  });

  it("lists what a formula reads when it is not one sum or product", () => {
    const found = breakdown(state, "cogs", "2025")!;
    expect(found.exact).toBe(false);
    expect(lines("cogs", "2025")).toEqual([[null, "revenue", 110, null]]);
  });

  it("reads lagged and whole-series dependencies where the formula does", () => {
    const found = breakdown(state, "revenue", "2026")!;
    expect(lines("revenue", "2026")).toEqual([
      [null, "revenue", 110, "previous period"],
      [null, "growth", 0.1, null],
    ]);
    expect(found.note).toBe("Exported to Excel as a number: uses prev().");
    expect(found.lines[1].unit).toBe("%");
    expect(lines("peak", "2026")).toEqual([[null, "revenue", null, "all periods"]]);
  });

  it("keeps the signs of a loop member's formula, though Excel gets its number", () => {
    const found = breakdown(state, "net", "2026")!;
    expect(lines("net", "2026")).toEqual([
      [null, "profit", 72.6, null],
      ["−", "tax", 12.1, null],
    ]);
    expect(found.exact).toBe(true);
    expect(found.note).toBe("Exported to Excel as a number: solved in circularity 'loop'.");
  });

  it("says where a reported value comes from", () => {
    const found = breakdown(state, "revenue", "2024")!;
    expect(found.reported).toBe("is · Revenue");
    expect(found.lines).toEqual([]);
  });

  it("has nothing to say about inputs, empty cells and formulas that read nothing", () => {
    expect(breakdown(state, "a", null)).toBeNull();
    expect(breakdown(state, "growth", "2025")).toBeNull();
    expect(breakdown(state, "late", "2024")).toBeNull();
    expect(breakdown(state, "late", "2025")).not.toBeNull();
    expect(breakdown(state, "year", "2025")).toBeNull();
    expect(breakdown(state, "nope", "2025")).toBeNull();
  });
});
