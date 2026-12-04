import { useRef, useState } from "react";
import { api } from "../api/client";
import { useSubmit, useSubmitFunctions, useSubmitModel } from "../api/hooks";
import type { AppState } from "../api/types";
import { firstView } from "../lib/tree";
import { defines, UPLOAD_ACCEPT, uploadedModel, uploadKind } from "../lib/upload";
import { useStore } from "../store";

/**
 * Add files to the open model: data files for its sources, a functions script, or a
 * model's JSON in place of the definitions. Each is saved into the model's package and can
 * be undone.
 */
export function UploadButton({ state }: { state: AppState }) {
  const picker = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const log = useStore((s) => s.log);
  const submit = useSubmit();
  const submitModel = useSubmitModel();
  const submitFunctions = useSubmitFunctions();

  const add = async (file: File) => {
    const kind = uploadKind(file.name);
    if (kind === "input") {
      const result = await submit(() => api.uploadFile(file.name, file));
      if (result.ok) log("info", `inputs/${file.name} is in the model: choose it as the file of a source to read it`);
    } else if (kind === "functions") {
      if (state.functions_source.trim() && !window.confirm(`Replace this model's functions.py with ${file.name}?`)) return;
      const result = await submitFunctions(await file.text());
      if (result.ok) log("info", `functions.py now holds ${file.name}`);
    } else {
      const model = uploadedModel(await file.text(), state.name);
      if (!model) {
        log("error", `${file.name} does not hold a model: it is not a JSON object`);
        return;
      }
      const question = `Replace this model's definitions (model.json) with ${file.name}? Input files and functions are kept, and the change can be undone.`;
      if (!window.confirm(question)) return;
      const result = await submitModel(model);
      if (result.ok) log("info", result.committed ? `model.json now holds ${file.name}` : `${file.name} holds the same definitions: nothing changed`);
      if (result.committed) useStore.getState().reopen((kind, name) => defines(model, kind, name), firstView(model));
    }
  };

  const upload = async (files: FileList | null) => {
    setBusy(true);
    try {
      for (const file of Array.from(files ?? [])) await add(file);
    } catch {
      // the log says what went wrong
    } finally {
      setBusy(false);
      if (picker.current) picker.current.value = "";
    }
  };

  return (
    <>
      <input ref={picker} type="file" multiple hidden accept={UPLOAD_ACCEPT} onChange={(e) => upload(e.target.files)} data-testid="upload-any" />
      <button
        className="btn small"
        disabled={busy}
        onClick={() => picker.current?.click()}
        title="Add a data file (CSV, XLSX), a functions script (.py) or a model's JSON file to this model"
        data-testid="upload"
      >
        {busy ? "Uploading…" : "Upload…"}
      </button>
    </>
  );
}
