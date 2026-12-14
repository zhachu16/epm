import { useState } from "react";
import { api, ApiError } from "../api/client";
import { useRefresh } from "../api/hooks";
import type { AppState } from "../api/types";
import { plural } from "../lib/format";
import { useStore } from "../store";
import { ExportMenu } from "./ExportMenu";
import { OpenDialog } from "./OpenDialog";
import { UploadButton } from "./UploadButton";

export function TopBar({ state }: { state: AppState }) {
  const refresh = useRefresh();
  const [opening, setOpening] = useState(false);
  const { setBottom, log, connected } = useStore();
  const checks = Object.values(state.checks);
  const failed = checks.filter((c) => c.state !== "passed");
  const errors = state.diagnostics.filter((d) => d.severity === "error").length;
  const warnings = state.diagnostics.filter((d) => d.severity === "warning").length;
  const tables = Object.keys(state.model.tables ?? {}).length;

  const step = async (action: "undo" | "redo") => {
    try {
      const entry = await api[action]();
      log("info", `${action === "undo" ? "undid" : "redid"}: ${entry.label}`);
    } catch (e) {
      log("error", e instanceof ApiError ? e.message : String(e));
    }
    await refresh();
  };

  return (
    <header className="topbar">
      <span className="title">{state.name}</span>
      <span className="path" title={state.path}>
        {state.path}
      </span>
      <button className="btn small" onClick={() => setOpening(true)} title="Open another model in place of this one" data-testid="open-model">
        Open…
      </button>
      {opening && <OpenDialog state={state} onClose={() => setOpening(false)} />}
      <span className="spacer" />
      <button
        className={`pill ${failed.length ? "error" : "ok"}`}
        onClick={() => setBottom("problems")}
        title="Checks"
        data-testid="checks-pill"
      >
        <span className={`dot ${failed.length ? "failed" : "ok"}`} />
        {failed.length ? `${plural(failed.length, "check")} failing` : `${plural(checks.length, "check")} passing`}
      </button>
      <button
        className={`pill ${errors ? "error" : warnings ? "warn" : ""}`}
        onClick={() => setBottom("problems")}
        title="Problems"
        data-testid="problems-pill"
      >
        {errors} errors · {warnings} warnings
      </button>
      <button className="btn small" disabled={!state.history.length} onClick={() => step("undo")} title={state.history.at(-1)?.label} data-testid="undo">
        ↶ Undo
      </button>
      <button className="btn small" disabled={!state.redo.length} onClick={() => step("redo")} title={state.redo.at(-1)?.label} data-testid="redo">
        ↷ Redo
      </button>
      <UploadButton state={state} />
      <ExportMenu
        items={[
          {
            id: "xlsx",
            label: "Excel workbook (.xlsx)",
            hint: "The tables, one sheet each; plain arithmetic as formulas",
            href: api.exportUrl({ format: "xlsx" }),
            unavailable: tables ? undefined : "Add a table first: each table becomes a sheet",
          },
          {
            id: "epm",
            label: "Model archive (.epm)",
            hint: "The whole model: definitions, input files and functions",
            href: api.exportUrl({ format: "epm" }),
          },
        ]}
      />
      <span className="pill" title={connected ? "Live: changes from the CLI and agents appear here" : "Reconnecting…"}>
        <span className={`dot ${connected ? "ok" : "blocked"}`} />
        {connected ? "live" : "offline"}
      </span>
    </header>
  );
}
