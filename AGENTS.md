# Working on epm

Notes for agents and people changing this repository. To *use* epm to build models, read
[`docs/agent-guide.md`](docs/agent-guide.md); the design is in [`docs/PLAN.md`](docs/PLAN.md).

## Layout

| Path | What |
| --- | --- |
| `epm/formula/` | Formula language: parser (Python `ast` → IR), shape and unit inference, built-ins, the whole-series compiler (`compiler.py`) and the period-by-period one for recurrences (`point.py`). |
| `epm/engine/` | Planner (dependency components → steps), evaluation, fingerprints and the value cache. `graph.py` is the dependency graph; `relations.py` classifies each metric as an input, plain arithmetic or something more. |
| `epm/ops/` | Edit operations, atomic batches, renames, previews. Every change to a model goes through here. |
| `epm/workspace.py` | One open model: engine, cache, undo history, pending proposals. |
| `epm/functions/` | Custom functions: static discovery, and the sandboxed worker process. |
| `epm/sources/`, `epm/package/`, `epm/analysis/` | CSV/XLSX mapping, `.epm` archives, sweeps and analyses. |
| `epm/export/` | Excel export: each table as a sheet, with plain arithmetic written as formulas on numbers. |
| `epm/cli/`, `epm/server/` | `fm` (Typer) and `fm serve` (FastAPI); the CLI forwards to a running server. |
| `frontend-local/` | The local app's UI, served by `fm serve`. A standalone Vite + React app with its own `package.json`. |
| `epm/desktop.py`, `packaging/windows/` | `epm.exe`: the local app, its UI and the example in one Windows program (PyInstaller), built and checked by `.github/workflows/windows-exe.yml` and released from `local-app` tags. |
| `service/` | The cloud service: project records in SQLite, files in R2, an HTTP API and an MCP endpoint over `epm`. `service/service.py` runs it. |
| `frontend-web/` | The cloud web app, hosted on Vercel. A standalone Vite + React app, separate from `frontend-local`. |
| `examples/lbo/` | The sample LBO, checked by golden tests against an independent calculation. |
| `benchmarks/run.py` | Timings for runs, edits and 1k-scenario sweeps. |
| `skills/` | Agent Skills for working on models through the hosted service's MCP connector: `epm-create-model` and `epm-edit-model`. |
| `scripts/split-branches.sh`, `service/Dockerfile` | Deployment: the generated `local-app`, `web-frontend` and `web-backend` branches, and the service's image. See [`docs/deployment.md`](docs/deployment.md). |

## Checks

```bash
pip install -e ".[dev]"
```

```bash
ruff check . && ruff format --check . && pytest -q
```

```bash
cd frontend-local && npm ci && npm run typecheck && npm test && npm run build
```

```bash
cd frontend-local && EPM_PYTHON=$(which python) npm run e2e
```

```bash
pip install -r service/requirements.txt && pytest -q service/tests
```

```bash
cd frontend-web && npm ci && npm run typecheck && npm test && npm run build
```

```bash
cd frontend-web && EPM_PYTHON=$(which python) npm run e2e
```

```bash
pyinstaller --clean --noconfirm packaging/windows/epm.spec && python packaging/windows/check_exe.py dist/epm
```

CI runs all of these; the last one, which builds and checks the single-file program, runs
on Windows in `.github/workflows/windows-exe.yml`, from the locked dependencies in
[`packaging/windows/`](packaging/windows/README.md). The end-to-end tests need the built UI
and a Chromium for Playwright (`npx playwright install chromium`).

## Conventions

- **Model problems are diagnostics, not exceptions.** Building an engine never raises for a
  bad model; problems are collected with a code, a message and the object they concern, and
  dependants report `blocked`. Raise `EpmError` only for bad requests (unknown names, bad
  arguments).
- **One way to change a model.** The UI, the CLI and agents all apply `Op` batches through
  `Workspace.apply`. Don't add another path that edits `model.json`.
- **Two evaluators, one meaning.** A formula must give identical results evaluated over the
  whole series (`compile_formula`) and period by period (`compile_point`).
  `tests/test_point.py` compares them on awkward values; add new built-ins to it. A built-in
  without a scalar form falls back to whole-series evaluation automatically.
- **Cache keys.** Step fingerprints cover definitions, input files, functions and upstream
  fingerprints. If a change alters results for unchanged definitions, bump
  `ENGINE_VERSION` in `epm/engine/engine.py` so stale caches are ignored.
- **Docs are tested.** `tests/test_docs.py` applies every batch, runs every `fm -m
  examples/lbo …` command and every Python example in `README.md` and the agent guide, and
  checks that every built-in and listed diagnostic code is documented. A new built-in needs a
  row in the guide's formula table. `service/tests/test_docs.py` runs every `curl` and
  Python example in `docs/user-guide.md` against a live in-memory service, and checks that
  every HTTP route and MCP tool is listed there. `service/tests/test_skills.py` builds the
  skills' example models and checks every tool and argument they name, so a new or renamed
  MCP tool needs the skills' `reference.md` updated (both copies).
- **API shapes.** The frontends' types live in `frontend-local/src/api/types.ts` and
  `frontend-web/src/api/types.ts`; keep them in step with what `epm/server/app.py` and
  `service/api.py` return. Both frontends read the snapshot from `workspace_snapshot()`.
- **Requests are stateless.** Each request loads a project version into a fresh
  `Workspace`; a commit saves a new version. Keep per-request state out of `Projects`
  except caches that are safe to lose (version archives, calculated values). What lasts is
  in the stores: records in SQLite (`service/store/sqlite.py`), files in R2. A new store
  must pass the shared tests in `service/tests/test_store.py`.
- **Change `main`, not the deployment branches.** `local-app`, `web-frontend` and
  `web-backend` are rebuilt from `main` after CI passes; edits made on them are overwritten.
  Their READMEs are `scripts/branch-readmes/<branch>.md`; the local-app one is tested like
  `README.md`. `local-app` also carries `packaging/` and `windows-exe.yml`, and releases of
  `epm.exe` are `v*` tags on it (see [deployment](docs/deployment.md#the-windows-program)).
- **No secrets in the repository.** It is public. Credentials and the access token are
  environment variables read by `service/config.py`; everything that isn't secret is in
  `service/deployment.py`.
- **One name per project.** A project's name and its model's `settings.name` are kept
  equal: creating, copying, importing and renaming a project write it into the model, and a
  batch or restore that changes `settings.name` renames the project.
- **Frozen and on Windows.** `epm.exe` is epm frozen by PyInstaller: `sys.executable` is the
  program itself (the function worker starts as `epm.exe --epm-function-worker`), bundled
  files are under `sys._MEIPASS`, and pyarrow is left out (the value cache then keeps series
  in memory only). Don't use POSIX-only calls (`select` on pipes, `os.kill(pid, 0)`,
  `resource`) without a Windows path. A module imported only by name at run time needs a
  `hiddenimports` entry in `packaging/windows/epm.spec`; `check_exe.py` catches what's missed.
  A new runtime dependency in `pyproject.toml` also goes in `packaging/windows/requirements.in`,
  locked again with hashes: the program is built with `--no-deps` from that lock.
- **Style.** Ruff with a line length of 100. Comments explain why, not what.
