import type { Lag, MetricInfo } from "../api/types";

export interface GraphNode {
  id: string;
  group: string;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  lagged: boolean; // read through prev()
  whole: boolean; // reads the whole series (reductions)
  count: number; // edges merged into this one when groups are collapsed
}

export interface GroupInfo {
  id: string;
  members: string[];
  collapsed: boolean;
}

export interface GraphModel {
  nodes: GraphNode[]; // visible metric nodes (members of expanded groups)
  groups: GroupInfo[];
  edges: GraphEdge[]; // between visible nodes and/or collapsed groups
}

export const groupNodeId = (group: string) => `group:${group}`;

/** The node a metric is drawn as: itself, or its group's node while the group is collapsed. */
const endpointOf = (metrics: Record<string, MetricInfo>, closed: Set<string>) => (name: string) => {
  const g = metrics[name].group;
  return closed.has(g) ? groupNodeId(g) : name;
};

/**
 * Metrics as nodes inside groups (tables, else top-level folders). Collapsing a group
 * replaces its members with one node and merges the edges that touch them.
 */
export function buildGraph(
  metrics: Record<string, MetricInfo>,
  collapsed: string[] = [],
  only?: Set<string>,
): GraphModel {
  const closed = new Set(collapsed);
  const names = Object.keys(metrics).filter((n) => !only || only.has(n));
  const visible = new Set(names);
  const groups = new Map<string, string[]>();
  for (const name of names) {
    const g = metrics[name].group;
    groups.set(g, [...(groups.get(g) ?? []), name]);
  }
  const endpoint = endpointOf(metrics, closed);
  const edges = new Map<string, GraphEdge>();
  for (const target of names) {
    for (const [source, lag] of Object.entries(metrics[target].deps) as [string, Lag][]) {
      if (!visible.has(source)) continue;
      const s = endpoint(source);
      const t = endpoint(target);
      if (s === t) continue;
      const id = `${s}->${t}`;
      const existing = edges.get(id);
      const lagged = typeof lag === "number" && lag > 0;
      const whole = lag === null;
      if (existing) {
        existing.count += 1;
        existing.lagged &&= lagged;
        existing.whole ||= whole;
      } else {
        edges.set(id, { id, source: s, target: t, lagged, whole, count: 1 });
      }
    }
  }
  return {
    nodes: names.filter((n) => !closed.has(metrics[n].group)).map((id) => ({ id, group: metrics[id].group })),
    groups: [...groups.entries()].map(([id, members]) => ({ id, members, collapsed: closed.has(id) })),
    edges: [...edges.values()],
  };
}

export interface Chain {
  upstream: Set<string>; // everything `start` is calculated from, however many steps away
  downstream: Set<string>; // everything calculated from it
}

/**
 * Every chain of calculation through a metric. The two directions are walked separately:
 * in a loop a metric is both above and below `start`, and what reads it still belongs.
 */
export function chain(metrics: Record<string, MetricInfo>, start: string): Chain {
  const walk = (next: (name: string) => string[]) => {
    const seen = new Set<string>();
    const stack = [start];
    while (stack.length) {
      const n = stack.pop()!;
      for (const m of next(n)) {
        if (m !== start && !seen.has(m) && metrics[m]) {
          seen.add(m);
          stack.push(m);
        }
      }
    }
    return seen;
  };
  return {
    upstream: walk((n) => Object.keys(metrics[n]?.deps ?? {})),
    downstream: walk((n) => metrics[n]?.used_by ?? []),
  };
}

/** A metric and everything it depends on, or everything that depends on it. */
export function neighbourhood(
  metrics: Record<string, MetricInfo>,
  start: string,
  direction: "upstream" | "downstream" | "both",
): Set<string> {
  const { upstream, downstream } = chain(metrics, start);
  return new Set([start, ...(direction === "downstream" ? [] : upstream), ...(direction === "upstream" ? [] : downstream)]);
}

export interface Highlight {
  nodes: Set<string>; // drawn nodes: metrics, or the collapsed groups that hold them
  edges: Set<string>; // drawn edges, by id
}

/**
 * The drawn nodes and edges on a chain of calculation through `start`. A metric inside a
 * collapsed group lights up the group's node, so nothing has to be expanded to see where
 * a chain goes.
 */
export function chainHighlight(
  metrics: Record<string, MetricInfo>,
  start: string,
  collapsed: string[] = [],
  only?: Set<string>,
): Highlight {
  const { upstream, downstream } = chain(metrics, start);
  const above = new Set([start, ...upstream]);
  const below = new Set([start, ...downstream]);
  const shown = (name: string) => Boolean(metrics[name]) && (!only || only.has(name));
  const endpoint = endpointOf(metrics, new Set(collapsed));
  const nodes = new Set<string>();
  const edges = new Set<string>();
  for (const name of [...above, ...below]) if (shown(name)) nodes.add(endpoint(name));
  for (const target of Object.keys(metrics)) {
    if (!shown(target)) continue;
    for (const source of Object.keys(metrics[target].deps)) {
      // an edge is on a chain through `start` when it leads to it or away from it
      if (!shown(source) || !(above.has(target) || below.has(source))) continue;
      const s = endpoint(source);
      const t = endpoint(target);
      if (s !== t) edges.add(`${s}->${t}`);
    }
  }
  return { nodes, edges };
}

/** A key that changes only when the drawn structure changes (not when values do). */
export function structureKey(model: GraphModel): string {
  return JSON.stringify([
    model.nodes.map((n) => n.id),
    model.groups.map((g) => [g.id, g.collapsed]),
    model.edges.map((e) => e.id),
  ]);
}
