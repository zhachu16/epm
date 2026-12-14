import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError } from "../api/client";
import { showOpenedModel } from "../api/events";
import type { AppState, BrowseResult } from "../api/types";
import { forgetRecent, loadRecent, type RecentModel } from "../lib/recent";
import { useStore } from "../store";

/** Errors that mean "this is a folder to look into", not "this cannot be opened". */
const LOOK_INSIDE = new Set(["no_model", "ambiguous_model"]);

/**
 * Open another model in this session, in place of the open one: by its path, from the
 * models opened before, or by browsing the folders of the computer the session runs on.
 */
export function OpenDialog({ state, onClose }: { state: AppState; onClose: () => void }) {
  const client = useQueryClient();
  const log = useStore((s) => s.log);
  const [path, setPath] = useState("");
  const [folder, setFolder] = useState<BrowseResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [recent, setRecent] = useState<RecentModel[]>(() => loadRecent().filter((m) => m.path !== state.path));
  const input = useRef<HTMLInputElement>(null);

  const browse = useCallback(async (target?: string) => {
    try {
      setFolder(await api.browse(target));
      setError(null);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    }
  }, []);

  useEffect(() => {
    void browse();
    input.current?.focus();
  }, [browse]);

  useEffect(() => {
    const escape = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !busy) onClose();
    };
    document.addEventListener("keydown", escape);
    return () => document.removeEventListener("keydown", escape);
  }, [busy, onClose]);

  const open = async (target: string) => {
    target = target.trim();
    if (!target || busy) return;
    if (useStore.getState().editorActions?.dirty && !window.confirm("The open editor has unsaved changes. Discard them and open another model?")) {
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const result = await api.open(target);
      if (result.path === state.path) {
        onClose();
        return;
      }
      showOpenedModel(client, result.version);
      onClose();
    } catch (e) {
      const errors = e instanceof ApiError ? e.errors : [];
      const message = e instanceof ApiError ? e.message : String(e);
      setError(message);
      if (errors.some((x) => LOOK_INSIDE.has(x.code))) void browse(target).then(() => setError(message));
      if (errors.some((x) => x.code === "missing_file")) {
        forgetRecent(target);
        setRecent((list) => list.filter((m) => m.path !== target));
      }
      log("error", `could not open ${target}: ${message}`);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="modal-backdrop" onMouseDown={(e) => e.target === e.currentTarget && !busy && onClose()}>
      <div className="modal open-dialog" role="dialog" aria-modal="true" aria-labelledby="open-dialog-title" data-testid="open-dialog">
        <div className="modal-header">
          <span id="open-dialog-title">Open a model</span>
          <span className="spacer" />
          <button className="icon-btn" onClick={onClose} disabled={busy} aria-label="Close">
            ✕
          </button>
        </div>
        <p className="muted modal-note">
          It opens in place of <b>{state.name}</b>, which is saved already. Its undo history stays behind.
        </p>
        <form
          className="open-path"
          onSubmit={(e) => {
            e.preventDefault();
            void open(path);
          }}
        >
          <input
            ref={input}
            className="input mono"
            value={path}
            onChange={(e) => setPath(e.target.value)}
            placeholder="Path to a model's JSON file, its folder or a .epm file"
            spellCheck={false}
            data-testid="open-path"
          />
          <button className="btn primary" type="submit" disabled={busy || !path.trim()} data-testid="open-submit">
            {busy ? "Opening…" : "Open"}
          </button>
        </form>
        {error && (
          <div className="open-error" role="alert" data-testid="open-error">
            {error}
          </div>
        )}

        {recent.length > 0 && (
          <section className="open-section">
            <div className="open-section-title">Recent</div>
            <ul className="browse-list" data-testid="open-recent">
              {recent.map((m) => (
                <li key={m.path}>
                  <button className="browse-item" onClick={() => open(m.path)} disabled={busy} title={m.path}>
                    <span className="browse-icon">◆</span>
                    <span className="browse-name">{m.name}</span>
                    <span className="browse-path">{m.path}</span>
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}

        <section className="open-section">
          <div className="open-section-title browse-bar">
            <button className="btn small" disabled={!folder?.parent} onClick={() => folder?.parent && browse(folder.parent)} title="Up one folder" data-testid="browse-up">
              ↑ Up
            </button>
            <button className="btn small" disabled={!folder} onClick={() => folder && browse(folder.home)} title={folder?.home}>
              Home
            </button>
            {folder && folder.roots.length > 1 && folder.roots.map((root) => (
              <button key={root} className="btn small" onClick={() => browse(root)}>
                {root}
              </button>
            ))}
            <span className="browse-current mono" title={folder?.path} data-testid="browse-current">
              {folder?.path ?? "…"}
            </span>
          </div>
          <ul className="browse-list browse-folder" data-testid="browse-list">
            {folder?.entries.map((entry) =>
              entry.kind === "folder" ? (
                <li key={entry.path} className="browse-row">
                  <button className="browse-item" onClick={() => browse(entry.path)} disabled={busy} title={`Look in ${entry.name}`}>
                    <span className="browse-icon">▸</span>
                    <span className="browse-name">{entry.name}</span>
                    {entry.model && <span className="pill">model</span>}
                  </button>
                  {entry.model && (
                    <button className="btn small" onClick={() => open(entry.path)} disabled={busy} data-testid={`open-folder-${entry.name}`}>
                      Open
                    </button>
                  )}
                </li>
              ) : (
                <li key={entry.path}>
                  <button
                    className={`browse-item${entry.path === state.path ? " current" : ""}`}
                    onClick={() => open(entry.path)}
                    disabled={busy}
                    title={`Open ${entry.path}`}
                    data-testid={`open-file-${entry.name}`}
                  >
                    <span className="browse-icon">◆</span>
                    <span className="browse-name">{entry.name}</span>
                    <span className="browse-path">{entry.kind === "archive" ? "model archive" : "model"}</span>
                  </button>
                </li>
              ),
            )}
            {folder && !folder.entries.length && <li className="muted browse-empty">No folders or models here.</li>}
            {folder?.truncated && <li className="muted browse-empty">Not everything here is listed: type a path above.</li>}
          </ul>
        </section>
      </div>
    </div>
  );
}
