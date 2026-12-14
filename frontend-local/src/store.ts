import { create } from "zustand";
import type { BatchResult } from "./api/types";

export interface Preview {
  result: BatchResult;
  commit?: () => Promise<unknown>; // re-run the same change for real
}

export type TabKind =
  | "metric"
  | "table"
  | "function"
  | "analysis"
  | "source"
  | "check"
  | "circularity"
  | "axis"
  | "settings"
  | "model.json"
  | "functions.py";

export interface Tab {
  id: string;
  kind: TabKind;
  name: string;
}

export interface Selection {
  kind: TabKind;
  name: string;
}

/** An editor-specific button in the action panel: a link (``href``) or an action. */
export interface ExtraAction {
  id: string;
  label: string;
  title?: string;
  disabled?: boolean;
  href?: string;
  onClick?: () => void;
}

/**
 * What the open editor offers: the action panel above the inspector shows these, and the
 * keyboard shortcuts trigger them.
 */
export interface EditorActions {
  dirty: boolean;
  busy: boolean;
  errors: string[];
  preview: () => void;
  save: () => void;
  revert?: () => void;
  run?: () => void;
  running?: boolean;
  runDisabled?: boolean;
  extras?: ExtraAction[];
}

/** What the action panel shows; handlers are left out, as they change on every render. */
const shown = (a: EditorActions) =>
  JSON.stringify([
    a.dirty,
    a.busy,
    a.errors,
    Boolean(a.revert),
    Boolean(a.run),
    a.running,
    a.runDisabled,
    (a.extras ?? []).map((e) => [e.id, e.label, e.title, e.disabled, e.href]),
  ]);

export interface Point {
  x: number;
  y: number;
}

/** Tabs whose object the inspector can show; the file tabs have nothing to inspect. */
const inspectable = (kind: TabKind) => kind !== "model.json" && kind !== "functions.py";

export type BottomTab = "changes" | "problems" | "terminal" | "logs";

export interface LogEntry {
  at: number;
  level: string;
  message: string;
}

interface Store {
  tabs: Tab[];
  active: string | null; // null shows the dependency graph
  selected: Selection | null;
  bottom: BottomTab;
  logs: LogEntry[];
  preview: Preview | null; // the latest dry-run from an editor, shown in Changes
  collapsed: string[]; // collapsed graph groups
  positions: Record<string, Point>; // graph nodes moved by hand, until reload
  editorActions: EditorActions | null;
  jsonView: Record<string, boolean>; // tabs showing their definition as JSON
  graphInitialised: boolean; // the overview default has been applied once
  highlighted: string | null; // the metric whose chains of calculation are lit up in the graph
  started: boolean; // the tab a model opens on has been chosen
  connected: boolean;
  open: (kind: TabKind, name: string) => void;
  close: (id: string) => void;
  activate: (id: string | null) => void;
  select: (selection: Selection | null) => void;
  setBottom: (tab: BottomTab) => void;
  log: (level: string, message: string, at?: number) => void;
  setPreview: (preview: Preview | null) => void;
  toggleGroup: (group: string) => void;
  setCollapsed: (groups: string[]) => void;
  moveNodes: (positions: Record<string, Point>) => void;
  resetLayout: () => void;
  setHighlighted: (metric: string | null) => void;
  start: (first: Selection | null) => void;
  reopen: (has: (kind: TabKind, name: string) => boolean, first: Selection | null) => void;
  setEditorActions: (actions: EditorActions | null) => void;
  setJsonView: (id: string, json: boolean) => void;
  setConnected: (connected: boolean) => void;
  renameTab: (kind: TabKind, from: string, to: string) => void;
  reset: () => void;
}

export const tabId = (kind: TabKind, name: string) => `${kind}:${name}`;

/** Selecting a tab selects its object, so the inspector shows what the editor shows. */
function follow(tabs: Tab[], id: string | null): { selected?: Selection | null } {
  const tab = id === null ? undefined : tabs.find((t) => t.id === id);
  if (!tab) return {}; // the graph keeps the current selection
  return { selected: inspectable(tab.kind) ? { kind: tab.kind, name: tab.name } : null };
}

/** What belongs to the open model, and starts afresh when another one is opened. */
const perModel = {
  tabs: [] as Tab[],
  active: null as string | null,
  selected: null as Selection | null,
  preview: null as Preview | null,
  collapsed: [] as string[],
  positions: {} as Record<string, Point>,
  editorActions: null as EditorActions | null,
  jsonView: {} as Record<string, boolean>,
  graphInitialised: false,
  highlighted: null as string | null,
  started: false,
};

export const useStore = create<Store>((set) => ({
  ...perModel,
  bottom: "changes",
  logs: [],
  connected: false,
  open: (kind, name) =>
    set((s) => {
      const id = tabId(kind, name);
      const tabs = s.tabs.some((t) => t.id === id) ? s.tabs : [...s.tabs, { id, kind, name }];
      return { tabs, active: id, selected: { kind, name } };
    }),
  close: (id) =>
    set((s) => {
      const index = s.tabs.findIndex((t) => t.id === id);
      const tabs = s.tabs.filter((t) => t.id !== id);
      let active = s.active;
      if (s.active === id) {
        active = tabs.length ? tabs[Math.min(index, tabs.length - 1)].id : null;
      }
      return { tabs, active, ...follow(tabs, active) };
    }),
  activate: (id) => set((s) => ({ active: id, ...follow(s.tabs, id) })),
  select: (selected) => set({ selected }),
  setBottom: (bottom) => set({ bottom }),
  log: (level, message, at) =>
    set((s) => ({ logs: [...s.logs.slice(-499), { level, message, at: at ?? Date.now() / 1000 }] })),
  setPreview: (preview) => set({ preview }),
  toggleGroup: (group) =>
    set((s) => ({
      collapsed: s.collapsed.includes(group) ? s.collapsed.filter((g) => g !== group) : [...s.collapsed, group],
    })),
  setCollapsed: (collapsed) => set({ collapsed }),
  moveNodes: (positions) => set((s) => ({ positions: { ...s.positions, ...positions } })),
  resetLayout: () => set({ positions: {} }),
  setHighlighted: (highlighted) => set({ highlighted }),
  // Once per opened model: show `first` (its first table or analysis) as a tab. The graph
  // stays one click away, and nothing changes if tabs are already open.
  start: (first) =>
    set((s) => {
      if (s.started) return s;
      if (!first || s.tabs.length) return { started: true };
      const id = tabId(first.kind, first.name);
      return { started: true, tabs: [{ id, ...first }], active: id, selected: first };
    }),
  // After a model's definitions are replaced wholesale. A tab on an object that is gone
  // would read as a new, unsaved one, so it closes; if that closes them all, the model
  // opens the way it does at first.
  reopen: (has, first) =>
    set((s) => {
      const tabs = s.tabs.filter((t) => has(t.kind, t.name));
      const highlighted = s.highlighted !== null && has("metric", s.highlighted) ? s.highlighted : null;
      if (tabs.length === s.tabs.length) return { highlighted };
      if (!tabs.length && first) {
        const id = tabId(first.kind, first.name);
        return { tabs: [{ id, ...first }], active: id, selected: first, highlighted };
      }
      const active = s.active !== null && !tabs.some((t) => t.id === s.active) ? (tabs.at(-1)?.id ?? null) : s.active;
      const selected = s.selected && !has(s.selected.kind, s.selected.name) ? null : s.selected;
      return { tabs, active, selected, highlighted, ...follow(tabs, active) };
    }),
  // Editors report their actions on every render. Only a change the panel shows updates the
  // store; otherwise the fresh handlers replace the old ones in place, without re-rendering
  // anything (which would re-render the editor, which would report again).
  setEditorActions: (editorActions) =>
    set((s) => {
      if (editorActions && s.editorActions && shown(editorActions) === shown(s.editorActions)) {
        Object.assign(s.editorActions, editorActions);
        return s;
      }
      return { editorActions };
    }),
  setJsonView: (id, json) => set((s) => ({ jsonView: { ...s.jsonView, [id]: json } })),
  setConnected: (connected) => set({ connected }),
  renameTab: (kind, from, to) =>
    set((s) => {
      const fromId = tabId(kind, from);
      const toId = tabId(kind, to);
      return {
        tabs: s.tabs.map((t) => (t.id === fromId ? { id: toId, kind, name: to } : t)),
        active: s.active === fromId ? toId : s.active,
        selected: s.selected?.kind === kind && s.selected.name === from ? { kind, name: to } : s.selected,
        highlighted: kind === "metric" && s.highlighted === from ? to : s.highlighted,
      };
    }),
  // Another model is open: its tabs, selection and graph layout start from nothing. The
  // log and the bottom panel stay, so what happened before is still there to read.
  reset: () => set({ ...perModel, bottom: "changes" }),
}));
