import { describe, expect, it } from "vitest";
import { defines, importName, uploadedModel, uploadKind } from "./upload";

describe("uploads", () => {
  it("routes a file by its extension", () => {
    expect(uploadKind("functions.py")).toBe("functions");
    expect(uploadKind("Schedules.PY")).toBe("functions");
    expect(uploadKind("deal_v2.json")).toBe("model");
    expect(uploadKind("budget.csv")).toBe("input");
    expect(uploadKind("historicals.xlsx")).toBe("input");
    expect(uploadKind("notes")).toBe("input");
  });

  it("names an imported project after its file", () => {
    expect(importName("atlas.epm")).toBe("atlas");
    expect(importName("deal_v2.JSON")).toBe("deal_v2");
    expect(importName("archive.zip")).toBe("archive");
    expect(importName("model.v2.json")).toBe("model.v2");
  });

  it("reads a model's JSON, keeping the open model's name when the file has none", () => {
    const metrics = { price: { value: 12 } };
    expect(uploadedModel(JSON.stringify({ metrics }), "Atlas")).toEqual({ metrics, settings: { name: "Atlas" } });
    expect(uploadedModel(JSON.stringify({ metrics, settings: { currency: "EUR", name: " " } }), "Atlas")?.settings).toEqual({
      currency: "EUR",
      name: "Atlas",
    });
    expect(uploadedModel(JSON.stringify({ metrics, settings: { name: "Budget" } }), "Atlas")?.settings?.name).toBe("Budget");
  });

  it("tells which open objects a model's definitions still hold", () => {
    const model = { metrics: { price: { value: 12 } }, tables: {} };
    expect(defines(model, "metric", "price")).toBe(true);
    expect(defines(model, "metric", "volume")).toBe(false);
    expect(defines(model, "table", "budget")).toBe(false);
    expect(defines(model, "analysis", "tax")).toBe(false); // no analyses at all
    expect(defines(model, "function", "twice")).toBe(true); // functions are kept beside them
    expect(defines(model, "model.json", "model.json")).toBe(true);
  });

  it("refuses text that is not a JSON object", () => {
    expect(uploadedModel("{nope", "Atlas")).toBeNull();
    expect(uploadedModel("[1, 2]", "Atlas")).toBeNull();
    expect(uploadedModel("null", "Atlas")).toBeNull();
    expect(uploadedModel('"text"', "Atlas")).toBeNull();
  });
});
