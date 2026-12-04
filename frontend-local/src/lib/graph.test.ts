import { describe, expect, it } from "vitest";
import type { MetricInfo } from "../api/types";
import { buildGraph, chain, chainHighlight, groupNodeId, neighbourhood } from "./graph";
import { formatNumber, formatSpec, headline } from "./format";

function metric(group: string, deps: Record<string, number | null>, used_by: string[] = []): MetricInfo {
  return {
    kind: "formula",
    axis: null,
    unit: null,
    scope: "all",
    folder: null,
    description: null,
    formula: null,
    deps,
    used_by,
    relation: { kind: Object.keys(deps).length ? "arithmetic" : "input" },
    status: null,
    value: null,
    fingerprint: null,
    circularity: null,
    group,
  };
}

const metrics: Record<string, MetricInfo> = {
  a: metric("inputs", {}, ["b", "c"]),
  b: metric("is", { a: 0 }, ["c", "d"]),
  c: metric("is", { a: 1, b: 0 }, ["d"]),
  d: metric("returns", { b: null, c: 0 }),
};

describe("buildGraph", () => {
  it("draws metrics and dependency edges", () => {
    const g = buildGraph(metrics);
    expect(g.nodes.map((n) => n.id)).toEqual(["a", "b", "c", "d"]);
    expect(g.edges.map((e) => e.id).sort()).toEqual(["a->b", "a->c", "b->c", "b->d", "c->d"]);
    expect(g.edges.find((e) => e.id === "a->c")?.lagged).toBe(true);
    expect(g.edges.find((e) => e.id === "b->d")?.whole).toBe(true);
  });

  it("merges edges into collapsed groups", () => {
    const g = buildGraph(metrics, ["is"]);
    expect(g.nodes.map((n) => n.id)).toEqual(["a", "d"]);
    const is = groupNodeId("is");
    expect(g.edges.map((e) => [e.id, e.count])).toEqual([
      [`a->${is}`, 2],
      [`${is}->d`, 2],
    ]);
    expect(g.groups.find((x) => x.id === "is")?.collapsed).toBe(true);
  });

  it("finds neighbourhoods", () => {
    expect([...neighbourhood(metrics, "c", "upstream")].sort()).toEqual(["a", "b", "c"]);
    expect([...neighbourhood(metrics, "b", "downstream")].sort()).toEqual(["b", "c", "d"]);
    const only = neighbourhood(metrics, "d", "upstream");
    expect(buildGraph(metrics, [], new Set(["c", "d"])).edges.map((e) => e.id)).toEqual(["c->d"]);
    expect(only.size).toBe(4);
  });
});

// c is calculated from b, which is calculated from a; e is calculated from a alone
const line: Record<string, MetricInfo> = {
  a: metric("inputs", {}, ["b", "e"]),
  b: metric("is", { a: 0 }, ["c"]),
  c: metric("is", { b: 0 }, ["d"]),
  d: metric("returns", { c: 0 }),
  e: metric("returns", { a: 0 }),
};

describe("chain", () => {
  it("follows a metric's chain in both directions, and nothing beside it", () => {
    const { upstream, downstream } = chain(line, "c");
    expect([...upstream].sort()).toEqual(["a", "b"]);
    expect([...downstream]).toEqual(["d"]);
    expect([...neighbourhood(line, "c", "both")].sort()).toEqual(["a", "b", "c", "d"]);
  });

  it("lights up the nodes and edges on the chain", () => {
    const lit = chainHighlight(line, "b");
    expect([...lit.nodes].sort()).toEqual(["a", "b", "c", "d"]);
    // a->e leaves the chain: e is calculated from a, but not through b
    expect([...lit.edges].sort()).toEqual(["a->b", "b->c", "c->d"]);
    expect([...chainHighlight(line, "e").edges]).toEqual(["a->e"]);
  });

  it("lights up a collapsed group instead of the metrics inside it", () => {
    const is = groupNodeId("is");
    const lit = chainHighlight(line, "d", ["is"]);
    expect([...lit.nodes].sort()).toEqual(["a", "d", is].sort());
    expect([...lit.edges].sort()).toEqual([`a->${is}`, `${is}->d`].sort());
    // every edge it names is one the graph draws
    const drawn = new Set(buildGraph(line, ["is"]).edges.map((e) => e.id));
    expect([...lit.edges].every((id) => drawn.has(id))).toBe(true);
    // a chain that stays inside one collapsed group lights up that group only
    const inside = chainHighlight({ b: metric("is", {}, ["c"]), c: metric("is", { b: 0 }) }, "c", ["is"]);
    expect([...inside.nodes]).toEqual([is]);
    expect(inside.edges.size).toBe(0);
  });

  it("keeps to the metrics that are shown", () => {
    const lit = chainHighlight(line, "c", [], new Set(["b", "c"]));
    expect([...lit.nodes].sort()).toEqual(["b", "c"]);
    expect([...lit.edges]).toEqual(["b->c"]);
  });

  it("follows what reads a loop from every member of it", () => {
    const loop: Record<string, MetricInfo> = {
      x: metric("m", { y: 0 }, ["y"]),
      y: metric("m", { x: 0 }, ["x", "z"]),
      z: metric("m", { y: 0 }),
    };
    expect([...chain(loop, "x").downstream].sort()).toEqual(["y", "z"]);
    expect([...neighbourhood(loop, "x", "both")].sort()).toEqual(["x", "y", "z"]);
    expect([...chainHighlight(loop, "x").edges].sort()).toEqual(["x->y", "y->x", "y->z"]);
  });
});

describe("format", () => {
  it("formats by unit", () => {
    expect(formatNumber(0.1735, "%")).toBe("17.4%");
    expect(formatNumber(2.2251, "x")).toBe("2.23x");
    expect(formatNumber(2070.04)).toBe("2,070.0");
    expect(formatNumber(null)).toBe("—");
    expect(formatSpec(0.1735, ".1%")).toBe("17.4%");
    expect(formatSpec(1234.5, ",.0f")).toBe("1,235");
  });

  it("picks the headline value", () => {
    expect(headline({ axis: null, value: 3 })).toEqual({ label: null, value: 3 });
    expect(headline({ axis: "fy", values: { "2024": 1, "2025": 2, "2026": null } })).toEqual({ label: "2025", value: 2 });
  });
});
