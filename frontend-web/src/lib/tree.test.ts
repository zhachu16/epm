import { describe, expect, it } from "vitest";
import type { AppState } from "../api/types";
import { buildTree, CLOSED_AT_FIRST, firstView } from "./tree";

function state(model: Partial<AppState["model"]>): AppState {
  return { model: { metrics: {}, ...model }, metrics: {}, checks: {}, functions: [], files: [] } as unknown as AppState;
}

describe("explorer tree", () => {
  it("lists tables, analyses and checks before inputs and calculations", () => {
    const sections = buildTree(state({})).map((s) => s.id);
    expect(sections.slice(0, 5)).toEqual(["tables", "analyses", "checks", "inputs", "metrics"]);
    expect(CLOSED_AT_FIRST.every((id) => sections.indexOf(id) > sections.indexOf("checks"))).toBe(true);
  });

  it("lists the input files with the model's own files", () => {
    const withFile = { ...state({}), files: [{ name: "inputs/budget.csv", bytes: 12 }] } as AppState;
    const files = buildTree(withFile).find((s) => s.id === "files")!.children!;
    expect(files.map((f) => f.label)).toEqual(["model.json", "functions.py", "settings", "inputs/budget.csv"]);
    expect(files.at(-1)!.kind).toBeUndefined(); // listed, not opened
    expect(buildTree(withFile, "budget").map((s) => s.id)).toEqual(["files"]);
  });

  it("opens a model on its first table, else its first analysis, else the graph", () => {
    const tables = { income_statement: { rows: [] }, returns: { rows: [] } };
    const analyses = { tax: { inputs: [], outputs: [] } };
    expect(firstView({ tables, analyses } as never)).toEqual({ kind: "table", name: "income_statement" });
    expect(firstView({ analyses } as never)).toEqual({ kind: "analysis", name: "tax" });
    expect(firstView({ tables: {} })).toBeNull();
  });
});
