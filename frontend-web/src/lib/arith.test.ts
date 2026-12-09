import { describe, expect, it } from "vitest";
import { evaluateEntry, isFormulaEntry } from "./arith";

const value = (s: string) => {
  const r = evaluateEntry(s);
  return "value" in r ? r.value : undefined;
};

describe("evaluateEntry", () => {
  it("reads plain numbers", () => {
    expect(value("50.1")).toBe(50.1);
    expect(value(" -3 ")).toBe(-3);
    expect(value(".5")).toBe(0.5);
    expect(value("1e3")).toBe(1000);
    expect(value("")).toBeNull();
    expect(value("   ")).toBeNull();
  });

  it("evaluates spreadsheet formulas", () => {
    expect(value("=20+30.1")).toBe(50.1);
    expect(value("=0.05+0.04")).toBe(0.09);
    expect(value("=10-4/2")).toBe(8);
    expect(value("= 2 * (3 + 4)")).toBe(14);
    expect(value("=-2*-3")).toBe(6);
    expect(value("=100/4/5")).toBe(5);
    expect(value("=10-2-3")).toBe(5);
    expect(value("20+30")).toBe(50);
  });

  it("reports bad entries", () => {
    for (const bad of ["=", "=20+", "abc", "=2**3", "=(1+2", "=1+2)", "=1/0", "1,5", "=SUM(1,2)"]) {
      expect(evaluateEntry(bad)).toHaveProperty("error");
    }
  });

  it("tells formulas from numbers", () => {
    expect(isFormulaEntry("=1+2")).toBe(true);
    expect(isFormulaEntry("3")).toBe(false);
  });
});
