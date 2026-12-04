import type { ModelJson } from "../api/types";
import type { TabKind } from "../store";

/** What an uploaded file is for, judged by its name. */
export type UploadKind = "functions" | "model" | "input";

/**
 * A Python file is the model's functions script, a JSON file its definitions, and anything
 * else (CSV, XLSX) a data file for its sources, kept under ``inputs/``.
 */
export function uploadKind(filename: string): UploadKind {
  const name = filename.toLowerCase();
  if (name.endsWith(".py")) return "functions";
  if (name.endsWith(".json")) return "model";
  return "input";
}

const COLLECTIONS: Partial<Record<TabKind, keyof ModelJson>> = {
  metric: "metrics",
  table: "tables",
  analysis: "analyses",
  source: "sources",
  check: "checks",
  circularity: "circularities",
  axis: "axes",
};

/** Whether a model's definitions hold an object. Functions and files are not part of them. */
export function defines(model: ModelJson, kind: TabKind, name: string): boolean {
  const collection = COLLECTIONS[kind];
  return collection === undefined || name in (model[collection] ?? {});
}

/** File types offered by the upload picker. */
export const UPLOAD_ACCEPT = ".csv,.txt,.xlsx,.xlsm,.py,.json";

/** A project name for an imported file: its name without the extension. */
export const importName = (filename: string) => filename.replace(/\.(epm|zip|json)$/i, "");

/**
 * The definitions in a model's JSON file, ready to replace those of an open model, or null
 * when the text is not a JSON object. A file that does not name its model takes the name of
 * the open one: replacing the definitions should not rename it to "Untitled model".
 */
export function uploadedModel(text: string, openName: string): ModelJson | null {
  let data: unknown;
  try {
    data = JSON.parse(text);
  } catch {
    return null;
  }
  if (data === null || typeof data !== "object" || Array.isArray(data)) return null;
  const model = data as ModelJson;
  const own = model.settings?.name;
  return { ...model, settings: { ...model.settings, name: typeof own === "string" && own.trim() ? own : openName } };
}
