import json
import shutil
import socket
import threading
import time
from pathlib import Path

import pytest
import uvicorn
from fastapi.testclient import TestClient

from epm import EpmError, Workspace
from epm.cli.routing import forward, split_global
from epm.server import Session, create_app
from epm.server.lockfile import live_session, lock_path, read_lock, remove_lock, write_lock

LBO = Path(__file__).parents[1] / "examples" / "lbo"


@pytest.fixture
def model(tmp_path) -> Path:
    target = tmp_path / "lbo"
    shutil.copytree(LBO, target, ignore=shutil.ignore_patterns("cache", ".epm-session.lock"))
    return target


@pytest.fixture
def session(model):
    s = Session(model)
    yield s
    s.close(save_cache=False)


@pytest.fixture
def client(session):
    # the test client's websockets always send Host: testserver
    app = create_app(session, allowed_hosts={"testserver"})
    with TestClient(app, base_url="http://127.0.0.1") as c:
        c.headers["X-EPM-Token"] = session.token
        yield c


def on_disk(model: Path) -> Workspace:
    return Workspace.open(model)


def test_access_control(session):
    app = create_app(session)
    with TestClient(app, base_url="http://127.0.0.1") as c:
        assert c.get("/api/health").json()["model"] == str(session.path)
        assert c.get("/api/state").status_code == 401
        assert c.get("/api/state", headers={"X-EPM-Token": "nope"}).status_code == 401
        assert c.get("/api/state", headers={"X-EPM-Token": session.token}).status_code == 200
    with TestClient(app, base_url="http://evil.example") as c:
        assert c.get("/api/health").status_code == 403


def test_state_snapshot(client):
    state = client.get("/api/state").json()
    assert state["name"] == "Project Atlas LBO"
    irr = state["metrics"]["equity_irr"]
    assert irr["value"]["value"] == pytest.approx(0.1735, abs=1e-4)
    assert irr["unit"] == "%" and irr["status"]["state"] == "ok"
    tlb = state["metrics"]["tlb_close"]
    assert tlb["scope"] == "forecast" and tlb["circularity"] == "average_balance_interest"
    assert tlb["value"]["values"]["2022"] is None
    assert state["metrics"]["ebit"]["deps"] == {"ebitda": 0, "depreciation_amortization": 0}
    assert state["metrics"]["revenue"]["group"] == "income_statement"
    assert all(c["state"] == "passed" for c in state["checks"].values())
    assert {"name": "prev"}.items() <= next(
        b for b in state["builtins"] if b["name"] == "prev"
    ).items()
    assert state["functions"][0]["name"] == "amortization_schedule"
    assert state["metrics"]["tax_rate"]["relation"] == {"kind": "input"}
    assert state["metrics"]["ebit"]["relation"] == {
        "kind": "arithmetic",
        "terms": [
            {"op": "+", "metric": "ebitda"},
            {"op": "-", "metric": "depreciation_amortization"},
        ],
    }
    assert state["metrics"]["revenue"]["relation"] == {
        "kind": "complex",
        "reason": "function",
        "detail": "uses prev()",
    }
    assert tlb["relation"]["reason"] == "circular"


def test_batches_history_and_persistence(client, model):
    edit = {"ops": [{"op": "update", "kind": "metric", "name": "tax_rate", "set": {"value": 0.3}}]}
    preview = client.post("/api/batches", json={**edit, "mode": "dry_run"}).json()
    assert preview["ok"] and not preview["committed"]
    assert preview["impact"]["outputs"]["equity_irr"]["delta"] < 0
    assert on_disk(model).model.metrics["tax_rate"].value == 0.25

    committed = client.post("/api/batches", json=edit).json()
    assert committed["committed"]
    assert on_disk(model).model.metrics["tax_rate"].value == 0.3  # saved straight away
    state = client.get("/api/state").json()
    assert [h["id"] for h in state["history"]] == [committed["id"]]

    client.post("/api/undo")
    assert on_disk(model).model.metrics["tax_rate"].value == 0.25
    client.post("/api/redo")
    assert on_disk(model).model.metrics["tax_rate"].value == 0.3
    assert client.post(f"/api/rollback/{committed['id']}").json() == {"undone": []}

    bad = client.post(
        "/api/batches", json={"ops": [{"op": "delete", "kind": "metric", "name": "tax_rate"}]}
    ).json()
    assert not bad["ok"] and bad["errors"][0]["code"] == "in_use"
    r = client.post("/api/undo")
    r = client.post("/api/undo")
    assert r.status_code == 400 and r.json()["errors"][0]["code"] == "nothing_to_undo"


def test_pending_proposals(client):
    edit = {
        "ops": [{"op": "update", "kind": "metric", "name": "exit_multiple", "set": {"value": 10}}],
        "mode": "propose",
    }
    proposed = client.post("/api/batches", json=edit).json()
    state = client.get("/api/state").json()
    assert [p["id"] for p in state["pending"]] == [proposed["id"]]
    assert state["pending"][0]["preview"]["impact"]["outputs"]["equity_irr"]["delta"] > 0
    result = client.post(f"/api/pending/{proposed['id']}/commit").json()
    assert result["committed"]
    assert client.get("/api/state").json()["pending"] == []
    other = client.post("/api/batches", json=edit).json()
    assert client.post(f"/api/pending/{other['id']}/reject").json() == {"ok": True}


def test_text_edits_of_model_and_functions(client, model):
    state = client.get("/api/state").json()
    edited = json.loads(json.dumps(state["model"]))
    edited["metrics"]["tax_rate"]["value"] = 0.2
    edited["metrics"]["new_metric"] = {"formula": "ebitda * 2"}
    r = client.put("/api/model", json={"model": edited}).json()
    assert r["committed"], r
    assert {c["name"] for c in r["changes"]} == {"tax_rate", "new_metric"}
    del edited["metrics"]["ebitda"]
    r = client.put("/api/model", json={"model": edited}).json()
    assert not r["ok"] and r["errors"][0]["code"] == "in_use"

    code = state["functions_source"].replace("principal * annual_pct", "principal * annual_pct * 2")
    r = client.put("/api/functions", json={"code": code}).json()
    assert r["committed"]
    assert "* 2" in (model / "functions.py").read_text()
    after = client.get("/api/state").json()
    assert after["metrics"]["tlb_amortization"]["value"]["values"]["2025"] == pytest.approx(18.4)
    r = client.put("/api/functions", json={"code": "def broken(:"}).json()
    assert not r["ok"] and "syntax error" in r["errors"][0]["message"]


def test_calculation_endpoints(client):
    run = client.post(
        "/api/run", json={"overrides": {"interest_rate": 0.08}, "outputs": ["equity_irr"]}
    ).json()
    assert run["values"]["equity_irr"]["value"] < 0.1735
    sweep = client.post(
        "/api/sweep", json={"inputs": {"exit_multiple": [8, 10]}, "outputs": ["moic"]}
    ).json()
    assert len(sweep["rows"]) == 2
    analysis = client.post("/api/analyses/entry_exit_irr/run").json()
    assert analysis["chart"]["kind"] == "heatmap" and len(analysis["sweep"]["rows"]) == 25
    preview = client.get("/api/sources/is/preview").json()
    assert preview["periods"] == ["2022", "2023", "2024"]
    assert preview["rows"][0] == {"item": "Revenue", "values": [820.0, 900.0, 1000.0]}
    assert client.get("/api/trace/ebit?direction=upstream&depth=1").json()["metrics"] == [
        "ebitda",
        "depreciation_amortization",
    ]
    assert client.get("/api/sources/nope/preview").status_code == 400


def test_events_and_terminal(client, session):
    with client.websocket_connect(f"/api/events?token={session.token}") as events:
        assert events.receive_json()["type"] == "hello"
        client.post(
            "/api/batches",
            json={
                "ops": [
                    {"op": "update", "kind": "metric", "name": "minimum_cash", "set": {"value": 35}}
                ]
            },
        )
        seen = []
        for _ in range(10):  # bounded, so a missing event fails instead of hanging
            seen.append(events.receive_json())
            if seen[-1]["type"] == "model_changed":
                break
        changed = next(e for e in seen if e["type"] == "model_changed")
        assert changed["source"] == "ui" and changed["version"] == session.ws.version

    with client.websocket_connect(f"/api/terminal?token={session.token}") as term:
        term.send_json({"command": "fm show minimum_cash"})
        out = term.receive_json()
        assert out["exit_code"] == 0 and "metric minimum_cash" in out["stdout"]
        term.send_json({"command": "undo"})
        assert "undid" in term.receive_json()["stdout"]
        term.send_json({"command": "serve"})
        assert term.receive_json()["exit_code"] == 2
        term.send_json({"command": "metric delete tax_rate"})
        result = term.receive_json()
        assert result["exit_code"] == 1 and "still used" in result["stderr"]
        term.send_json({"command": "--help"})
        assert "Usage" in term.receive_json()["stdout"]

    rejected = pytest.raises(Exception)  # noqa: B017 - starlette raises on a rejected socket
    with rejected, client.websocket_connect("/api/events?token=wrong") as bad:
        bad.receive_json()


def test_a_cancelled_events_socket_raises_the_cancellation_it_was_given(session):
    """Whoever cancels the handler (a server shutting down, the test client closing a socket)
    recognises its own CancelledError, also while the handler winds up after a disconnect."""
    import asyncio

    app = create_app(session, allowed_hosts={"testserver"})
    scope = {
        "type": "websocket",
        "path": "/api/events",
        "raw_path": b"/api/events",
        "root_path": "",
        "scheme": "ws",
        "query_string": f"token={session.token}".encode(),
        "headers": [(b"host", b"testserver")],
        "subprotocols": [],
        "client": ("127.0.0.1", 50000),
        "server": ("testserver", 80),
    }

    async def cancelled_after(steps: int) -> tuple | None:
        inbox: asyncio.Queue = asyncio.Queue()
        sent: list[dict] = []

        async def send(message: dict) -> None:
            sent.append(message)

        handler = asyncio.create_task(app(scope, inbox.get, send))
        await inbox.put({"type": "websocket.connect"})
        for _ in range(1000):  # until it has accepted the socket and said hello
            if len(sent) >= 2:
                break
            await asyncio.sleep(0)
        assert [m["type"] for m in sent] == ["websocket.accept", "websocket.send"]
        await inbox.put({"type": "websocket.disconnect", "code": 1000})
        for _ in range(steps):
            await asyncio.sleep(0)
        if not handler.cancel("mine"):
            return None  # it had finished
        try:
            await handler
        except asyncio.CancelledError as e:
            return e.args
        return None

    async def at_every_step() -> list[tuple | None]:
        return [await cancelled_after(steps) for steps in range(12)]

    outcomes = asyncio.run(at_every_step())
    assert ("mine",) in outcomes and None in outcomes  # cancelled early, and too late
    assert set(outcomes) == {("mine",), None}, outcomes


def test_outside_edits_are_reloaded(session, model):
    other = Workspace.open(model)
    other.apply([{"op": "update", "kind": "metric", "name": "tax_rate", "set": {"value": 0.22}}])
    time.sleep(0.01)
    other.save()
    assert session.check_disk()
    assert session.ws.model.metrics["tax_rate"].value == 0.22
    assert session.ws.history == []
    assert not session.check_disk()  # nothing new


def test_export_and_upload(client, model):
    import io
    import zipfile

    import openpyxl

    workbook = client.get("/api/export?format=xlsx")
    assert workbook.status_code == 200
    assert workbook.headers["content-type"].endswith("spreadsheetml.sheet")
    assert "lbo.xlsx" in workbook.headers["content-disposition"]
    sheets = openpyxl.load_workbook(io.BytesIO(workbook.content))
    assert sheets.sheetnames[:2] == ["sources_and_uses", "income_statement"]
    assert sheets["income_statement"]["C7"].value == "=820-492"  # gross profit, 2022
    one = client.get("/api/export?format=xlsx&table=returns&table=cash_flow")
    assert openpyxl.load_workbook(io.BytesIO(one.content)).sheetnames == ["returns", "cash_flow"]

    archive = client.get("/api/export")
    assert archive.headers["content-type"] == "application/zip"
    assert "lbo.epm" in archive.headers["content-disposition"]
    names = zipfile.ZipFile(io.BytesIO(archive.content)).namelist()
    assert names[:2] == ["model.json", "functions.py"] and not any("cache/" in n for n in names)

    bad = client.get("/api/export?format=pdf")
    assert bad.status_code == 400 and bad.json()["errors"][0]["code"] == "invalid_argument"
    missing = client.get("/api/export?format=xlsx&table=nope")
    assert missing.status_code == 400 and missing.json()["errors"][0]["code"] == "not_found"

    # an uploaded file goes into the package through a batch, so it can be undone
    uploaded = client.put("/api/files/budget.csv", content=b"item,2025\ncapex,12\n").json()
    assert uploaded["committed"] and uploaded["label"] == "upload inputs/budget.csv"
    assert (model / "inputs" / "budget.csv").read_bytes() == b"item,2025\ncapex,12\n"
    files = [f["name"] for f in client.get("/api/state").json()["files"]]
    assert "inputs/budget.csv" in files
    client.post("/api/undo")
    assert not (model / "inputs" / "budget.csv").exists()

    # a path that names no file is refused, and the session carries on saving
    for path in ("", "sub/", "%20"):
        nameless = client.put(f"/api/files/{path}", content=b"x").json()
        assert not nameless["ok"] and nameless["errors"][0]["code"] == "invalid_name", path
    assert client.put("/api/files/sub/later.csv", content=b"x").json()["committed"]
    assert (model / "inputs" / "sub" / "later.csv").read_bytes() == b"x"
    client.post("/api/undo")


def test_uploads_are_added_to_an_archive(model, tmp_path):
    """Data files, the functions script and a model's JSON all end up in the .epm file."""
    import zipfile

    from epm.package import pack

    archive = tmp_path / "deal.epm"
    pack(model, archive)
    session = Session(archive)
    try:
        app = create_app(session, allowed_hosts={"testserver"})
        with TestClient(app, base_url="http://127.0.0.1") as c:
            c.headers["X-EPM-Token"] = session.token
            assert c.put("/api/files/budget.csv", content=b"item,2025\ncapex,12\n").json()["ok"]
            # a download link cannot send the header, so it carries the token instead
            c.headers.pop("X-EPM-Token")
            assert c.get("/api/export?format=xlsx").status_code == 401
            link = c.get(f"/api/export?format=epm&token={session.token}")
            assert link.status_code == 200 and "deal.epm" in link.headers["content-disposition"]
            c.headers["X-EPM-Token"] = session.token

            code = (
                model / "functions.py"
            ).read_text() + "\n\n@function\ndef twice(x):\n    return x * 2\n"
            assert c.put("/api/functions", json={"code": code}).json()["committed"]
            definitions = c.get("/api/state").json()["model"]
            definitions["metrics"]["tax_rate"]["value"] = 0.31
            assert c.put("/api/model", json={"model": definitions}).json()["committed"]
    finally:
        session.close(save_cache=False)

    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        assert z.read("inputs/budget.csv") == b"item,2025\ncapex,12\n"
        assert b"def twice(x)" in z.read("functions.py")
        assert json.loads(z.read("model.json"))["metrics"]["tax_rate"]["value"] == 0.31
    assert "inputs/historicals.xlsx" in names  # what was there stays
    assert Workspace.open(archive).run(outputs=["equity_irr"]).ok


def test_a_single_model_file_is_imported_into_an_archive(model, tmp_path):
    from epm import EpmError
    from epm.server.session import import_model_file

    source = tmp_path / "any_name.json"
    source.write_text((model / "model.json").read_text())
    said: list[str] = []
    archive = import_model_file(source, said.append)
    assert archive == tmp_path / "any_name.epm" and "imported any_name.json" in said[0]
    session = Session(archive)
    try:
        assert session.ws.model.settings.name == "Project Atlas LBO"
        session.mutate(lambda ws: ws.set_input("inputs/new.csv", b"a,b\n"))
    finally:
        session.close(save_cache=False)
    assert Workspace.open(archive).inputs == {"inputs/new.csv": b"a,b\n"}
    assert source.read_text() == (model / "model.json").read_text()  # the file is left alone
    with pytest.raises(EpmError, match="any_name.epm already exists") as e:
        import_model_file(source, said.append)
    assert e.value.code == "exists"


def test_a_directory_with_its_model_under_another_name(model):
    (model / "model.json").rename(model / "atlas.json")
    session = Session(model)
    try:
        edit = [{"op": "update", "kind": "metric", "name": "tax_rate", "set": {"value": 0.3}}]
        session.mutate(lambda ws: ws.apply(edit))
        assert not (model / "model.json").exists()
        assert json.loads((model / "atlas.json").read_text())["metrics"]["tax_rate"]["value"] == 0.3
        # an edit to that file from outside is noticed
        other = Workspace.open(model)
        other.apply([{**edit[0], "set": {"value": 0.2}}])
        time.sleep(0.01)
        other.save()
        assert session.check_disk()
        assert session.ws.model.metrics["tax_rate"].value == 0.2
    finally:
        session.close(save_cache=False)


def test_opening_another_model(client, session, model, tmp_path):
    from epm.package import pack

    other = tmp_path / "deal.epm"
    pack(model, other)
    edit = {"ops": [{"op": "update", "kind": "metric", "name": "tax_rate", "set": {"value": 0.3}}]}
    client.post("/api/batches", json=edit)
    before = session.ws.version
    with client.websocket_connect(f"/api/events?token={session.token}") as ws:
        assert ws.receive_json()["type"] == "hello"
        r = client.post("/api/open", json={"path": "deal.epm"})  # beside the open model
        assert r.status_code == 200, r.json()
        assert r.json() == {"ok": True, "path": str(other), "version": before + 1}
        event = ws.receive_json()
        assert {"type": "model_opened", "version": before + 1, "path": str(other)}.items() <= (
            event.items()
        )
    state = client.get("/api/state").json()
    assert state["path"] == str(other) and state["history"] == []
    assert state["metrics"]["tax_rate"]["value"]["value"] == 0.25  # packed before the edit
    assert client.get("/api/health").json()["model"] == str(other)
    assert on_disk(model).model.metrics["tax_rate"].value == 0.3  # the first one was kept
    client.post("/api/batches", json=edit)
    assert on_disk(other).model.metrics["tax_rate"].value == 0.3  # edits go to the new one

    # opening the open model again changes nothing
    version = session.ws.version
    assert client.post("/api/open", json={"path": str(other)}).json()["version"] == version

    def error(path):
        r = client.post("/api/open", json={"path": str(path)})
        assert r.status_code == 400
        return r.json()["errors"][0]["code"]

    assert error(tmp_path / "nope.json") == "missing_file"
    (tmp_path / "empty").mkdir()
    assert error(tmp_path / "empty") == "no_model"
    (tmp_path / "bad.json").write_text("{")
    assert error(tmp_path / "bad.json") == "invalid_model"
    assert not (tmp_path / "bad.epm").exists()
    assert session.path == other  # a failed open leaves the model open


def test_opening_moves_the_lock(model, tmp_path):
    from epm.package import pack

    other = tmp_path / "deal.epm"
    pack(model, other)
    with ServerThread(model) as srv:
        srv.session.claim("127.0.0.1", srv.port)
        assert live_session(model)["port"] == srv.port
        srv.session.open(other)
        assert live_session(model) is None and not lock_path(model).exists()
        assert live_session(other)["port"] == srv.port
        # fm commands for the new model run in the session; for the old one, on its files
        r = forward(["-m", str(other), "--json", "metric", "set", "tax_rate", "--value", "0.3"])
        assert r is not None and r["exit_code"] == 0
        assert forward(["-m", str(model), "--json", "list"]) is None
        assert len(srv.session.ws.history) == 1
        # a model another session serves is not opened twice
        with ServerThread(model) as second:
            second.session.claim("127.0.0.1", second.port)
            with pytest.raises(EpmError, match="already open at") as e:
                srv.session.open(model)
            assert e.value.code == "already_serving"
        srv.session.release()
    assert not lock_path(other).exists()


def test_a_model_json_beside_another_is_imported_when_opened(session, model, tmp_path):
    folder = tmp_path / "downloads"
    folder.mkdir()
    (folder / "model.json").write_text((model / "model.json").read_text())
    (folder / "deal.json").write_text((model / "model.json").read_text())
    assert session.open(folder / "model.json") == folder
    assert session.open(folder / "deal.json") == folder / "deal.epm"
    assert (folder / "deal.json").exists()  # left alone; the archive holds the work


def test_browsing_for_a_model(client, model, tmp_path):
    from epm.package import pack

    pack(model, tmp_path / "deal.epm")
    (tmp_path / "loose.json").write_text((model / "model.json").read_text())
    (tmp_path / "package.json").write_text('{"name": "not a model"}')
    (tmp_path / "notes").mkdir()
    (tmp_path / ".hidden").mkdir()
    listing = client.get("/api/browse").json()  # the open model's folder
    assert listing["path"] == str(tmp_path) and listing["parent"] == str(tmp_path.parent)
    assert [(e["name"], e["kind"], e.get("model", False)) for e in listing["entries"]] == [
        ("lbo", "folder", True),
        ("notes", "folder", False),
        ("deal.epm", "archive", False),
        ("loose.json", "model", False),
    ]
    inside = client.get("/api/browse", params={"path": str(model)}).json()
    assert [e["name"] for e in inside["entries"]] == ["inputs", "model.json"]
    assert client.get("/api/browse", params={"path": str(model / "model.json")}).json() == inside
    r = client.get("/api/browse", params={"path": str(tmp_path / "nope")})
    assert r.status_code == 400 and r.json()["errors"][0]["code"] == "missing_file"


# -- CLI forwarding against a real server --------------------------------------------------


class ServerThread:
    def __init__(self, model: Path):
        self.session = Session(model)
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.port = self.sock.getsockname()[1]
        app = create_app(self.session)
        self.server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
        self.thread = threading.Thread(
            target=self.server.run, kwargs={"sockets": [self.sock]}, daemon=True
        )

    def __enter__(self):
        self.thread.start()
        while not self.server.started:
            time.sleep(0.05)
        write_lock(self.session.path, "127.0.0.1", self.port, self.session.token)
        return self

    def __exit__(self, *exc):
        remove_lock(self.session.path, self.session.token)
        self.server.should_exit = True
        self.thread.join(10)
        self.session.close(save_cache=False)


def test_cli_commands_run_in_the_session(model):
    argv = ["-m", str(model), "--json"]
    assert forward([*argv, "list"]) is None  # no server: run locally
    with ServerThread(model) as srv:
        assert live_session(model)["port"] == srv.port
        r = forward([*argv, "metric", "set", "tax_rate", "--value", "0.3"])
        assert r["exit_code"] == 0 and json.loads(r["stdout"])["data"]["committed"]
        r = forward([*argv, "history"])
        assert len(json.loads(r["stdout"])["data"]["history"]) == 1
        r = forward([*argv, "apply", "-", "--propose"])  # stdin is not forwarded: empty batch
        assert r["exit_code"] == 1
        r = forward([*argv, "undo"])
        assert r["exit_code"] == 0
        assert on_disk(model).model.metrics["tax_rate"].value == 0.25
        assert forward([*argv, "metric", "--help"]) is None  # help is local
        assert forward([*argv, "pack", str(model), "x.epm"]) is None
        assert forward([*argv, "export", "x.xlsx"]) is None  # writes where it is typed
    assert live_session(model) is None
    assert not lock_path(model).exists()


def test_lock_helpers(model):
    assert read_lock(model) is None and live_session(model) is None
    write_lock(model, "127.0.0.1", 1, "secret")
    assert (lock_path(model).stat().st_mode & 0o777) == 0o600
    assert live_session(model) is None  # nothing listens there
    remove_lock(model, "other-token")
    assert lock_path(model).exists()
    remove_lock(model, "secret")
    assert not lock_path(model).exists()
    assert split_global(["-m", "x.epm", "--json", "run", "-o", "a"]) == (
        "x.epm",
        ["run", "-o", "a"],
    )
    assert split_global(["--model=y", "list"]) == ("y", ["list"])


def test_shutdown_does_not_wait_on_open_event_streams(model):
    from websockets.sync.client import connect

    with ServerThread(model) as srv:
        url = f"ws://127.0.0.1:{srv.port}/api/events?token={srv.session.token}"
        with connect(url) as ws:
            assert json.loads(ws.recv(timeout=5))["type"] == "hello"
            srv.server.should_exit = True
            srv.thread.join(10)
            assert not srv.thread.is_alive()
