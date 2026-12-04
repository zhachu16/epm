import json
import zipfile
from pathlib import Path

import numpy as np
import pytest

from epm import EpmError, Workspace, load_model
from epm.cli.app import find_model
from epm.engine.cache import ValueCache
from epm.package import (
    Package,
    folder_models,
    pack,
    package_bytes,
    package_files,
    package_root,
    read_package,
    read_package_bytes,
    unpack,
)

FIXTURE = Path(__file__).parent / "fixtures" / "three_statement.json"


@pytest.fixture
def ws() -> Workspace:
    return Workspace(load_model(FIXTURE))


def edit(ws: Workspace, name: str, **changes) -> None:
    metrics = dict(ws.model.metrics)
    metrics[name] = metrics[name].model_copy(update=changes)
    ws.replace(ws.model.model_copy(update={"metrics": metrics}))


# -- selective recalculation --------------------------------------------------------------


def test_second_run_reuses_everything(ws):
    first = ws.run()
    assert set(first.computed) == set(ws.model.metrics) and first.reused == []
    second = ws.run()
    assert second.computed == [] and set(second.reused) == set(ws.model.metrics)
    for name, value in first.values.items():
        np.testing.assert_array_equal(np.asarray(value), np.asarray(second.values[name]))
    assert second.checks["balance_sheet_balances"].passed


def test_edit_recomputes_only_downstream(ws):
    ws.run()
    edit(ws, "capex_pct_revenue", value=0.07)
    r = ws.run()
    expected = {"capex_pct_revenue", *ws.engine.trace("capex_pct_revenue", "downstream")}
    assert set(r.computed) == expected
    assert {"revenue", "ebitda", "depreciation", "nwc"} <= set(r.reused)
    assert r.checks["balance_sheet_balances"].passed


def test_overrides_reuse_upstream(ws):
    ws.run()
    r = ws.run(overrides={"tax_rate": 0.30}, outputs=["net_income"])
    assert "revenue" in r.reused and "taxes" in r.computed
    assert "ppe" not in r.computed  # not needed for net_income
    base = ws.run(outputs=["net_income"])
    assert base.computed == []
    assert (r["net_income"] < base["net_income"]).all()


def test_results_are_copies(ws):
    r = ws.run(outputs=["revenue"])
    r["revenue"].iloc[0] = -1
    assert ws.run(outputs=["revenue"])["revenue"].iloc[0] > 0


def test_fingerprint_follows_input_files():
    model = load_model(
        {
            "axes": {"fy": {"values": [1, 2]}},
            "settings": {"default_axis": "fy"},
            "sources": {"s": {"file": "inputs/a.csv", "orientation": "columns"}},
            "metrics": {"x": {"input": {"source": "s", "item": "x"}}, "y": {"formula": "x * 2"}},
        }
    )
    ws = Workspace(model, {"inputs/a.csv": b"t,x\n1,10\n2,20\n"})
    assert list(ws.run()["y"]) == [20, 40]
    ws.set_input("inputs/a.csv", b"t,x\n1,1\n2,2\n")
    r = ws.run()
    assert list(r["y"]) == [2, 4] and set(r.computed) == {"x", "y"}


def test_cache_is_bounded():
    cache = ValueCache(max_entries=3)
    ws = Workspace(load_model(FIXTURE))
    ws.cache = cache
    ws.run()
    assert len(cache) == 3


# -- archives -----------------------------------------------------------------------------


def test_archive_roundtrip_with_cache(ws, tmp_path):
    ws.functions = "# no functions yet\n"
    ws.set_input("inputs/notes.csv", b"a,b\n1,2\n")
    before = ws.run()
    path = ws.save(tmp_path / "toy.epm")
    names = zipfile.ZipFile(path).namelist()
    assert names[:3] == ["model.json", "functions.py", "inputs/notes.csv"]
    assert "cache/index.json" in names and "cache/axis-fy.parquet" in names

    reopened = Workspace.open(path)
    assert reopened.model == ws.model
    assert reopened.functions == ws.functions
    assert reopened.inputs == ws.inputs
    after = reopened.run()
    assert after.computed == []  # everything came from the saved cache
    for name, value in before.values.items():
        np.testing.assert_allclose(np.asarray(value, float), np.asarray(after.values[name], float))
    assert after.status["revenue"].state == "ok"


def test_saved_cache_is_ignored_after_external_edit(ws, tmp_path):
    ws.run()
    path = ws.save(tmp_path / "toy.epm")
    pkg = read_package(path)
    data = json.loads(zipfile.ZipFile(path).read("model.json"))
    data["metrics"]["tax_rate"]["value"] = 0.4
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("model.json", json.dumps(data))
        for name, blob in pkg.cache.items():
            zf.writestr(name, blob)
    r = Workspace.open(path).run()
    assert "taxes" in r.computed and "revenue" in r.reused


def test_saving_is_deterministic_and_atomic(ws, tmp_path):
    a = ws.save(tmp_path / "a.epm", include_cache=False).read_bytes()
    b = ws.save(tmp_path / "a.epm", include_cache=False).read_bytes()
    assert a == b
    assert [p.name for p in tmp_path.iterdir()] == ["a.epm"]  # no temporary files left
    with pytest.raises(EpmError, match="extension"):
        ws.save(tmp_path / "a.zip")


def test_directory_layout_pack_and_unpack(ws, tmp_path):
    ws.set_input("inputs/x.csv", b"1")
    archive = ws.save(tmp_path / "m.epm")
    unpack(archive, tmp_path / "dir")
    assert (tmp_path / "dir" / "model.json").is_file()
    assert (tmp_path / "dir" / "inputs" / "x.csv").read_bytes() == b"1"
    opened = Workspace.open(tmp_path / "dir")
    assert opened.model == ws.model
    opened.remove_input("inputs/x.csv")
    opened.save()  # back into the directory
    assert not (tmp_path / "dir" / "inputs" / "x.csv").exists()
    pack(tmp_path / "dir", tmp_path / "packed.epm")
    assert Workspace.open(tmp_path / "packed.epm").inputs == {}
    with pytest.raises(EpmError, match="not empty"):
        unpack(archive, tmp_path / "dir")


def test_archives_in_memory_match_files(ws, tmp_path):
    ws.set_input("inputs/x.csv", b"1")
    on_disk = ws.save(tmp_path / "m.epm", include_cache=False).read_bytes()
    data = package_bytes(Package(ws.model, ws.inputs, ws.functions), include_cache=False)
    assert data == on_disk
    pkg = read_package_bytes(data)
    assert pkg.model == ws.model and pkg.inputs == {"inputs/x.csv": b"1"}
    with pytest.raises(EpmError, match="not a ZIP"):
        read_package_bytes(b"hello")


def test_bad_archives(tmp_path):
    (tmp_path / "plain.epm").write_text("hello")
    with pytest.raises(EpmError, match="not a ZIP"):
        read_package(tmp_path / "plain.epm")
    with zipfile.ZipFile(tmp_path / "empty.epm", "w") as zf:
        zf.writestr("inputs/a.csv", "x")
    with pytest.raises(EpmError, match="no model.json"):
        read_package(tmp_path / "empty.epm")
    with zipfile.ZipFile(tmp_path / "evil.epm", "w") as zf:
        zf.writestr("model.json", "{}")
        zf.writestr("../escape.txt", "x")
    with pytest.raises(EpmError, match="unsafe path"):
        read_package(tmp_path / "evil.epm")
    with zipfile.ZipFile(tmp_path / "invalid.epm", "w") as zf:
        zf.writestr("model.json", '{"metrics": {"x": {}}}')
    with pytest.raises(EpmError, match="model.json is invalid"):
        read_package(tmp_path / "invalid.epm")


def test_input_paths_are_checked(ws):
    with pytest.raises(EpmError, match="under 'inputs/'"):
        ws.set_input("secrets.csv", b"")
    with pytest.raises(EpmError, match="not contain '..'"):
        ws.set_input("inputs/../secrets.csv", b"")
    with pytest.raises(EpmError, match="must name a file"):
        ws.set_input("inputs/", b"")


# -- model files under any name ---------------------------------------------------------------

TAX = {"op": "update", "kind": "metric", "name": "tax_rate", "set": {"value": 0.31}}


def test_the_model_file_in_a_package_can_have_any_name(ws, tmp_path):
    text = FIXTURE.read_text()
    with zipfile.ZipFile(tmp_path / "named.epm", "w") as zf:
        zf.writestr("three_statement.json", text)
        zf.writestr("notes.json", '{"about": "not a model"}')
        zf.writestr("nested/other.json", text)  # only the top level is looked at
        zf.writestr("inputs/a.csv", "x")
    pkg = read_package(tmp_path / "named.epm")
    assert pkg.model == ws.model and pkg.model_file == "three_statement.json"
    assert pkg.inputs == {"inputs/a.csv": b"x"}
    assert read_package_bytes((tmp_path / "named.epm").read_bytes()).model == ws.model

    # saved back under its own name, in an archive and in a directory
    opened = Workspace.open(tmp_path / "named.epm")
    opened.apply([TAX])
    opened.save(include_cache=False)
    assert zipfile.ZipFile(tmp_path / "named.epm").namelist() == [
        "three_statement.json",
        "inputs/a.csv",
    ]
    folder = tmp_path / "dir"
    unpack(tmp_path / "named.epm", folder)
    assert sorted(p.name for p in folder.iterdir()) == ["inputs", "three_statement.json"]
    in_folder = Workspace.open(folder)
    assert in_folder.model.metrics["tax_rate"].value == 0.31
    in_folder.apply([{**TAX, "set": {"value": 0.32}}])
    in_folder.save(include_cache=False)
    assert not (folder / "model.json").exists()
    assert load_model(folder / "three_statement.json").metrics["tax_rate"].value == 0.32

    # model.json, when there is one, is the model
    (folder / "model.json").write_text(text)
    assert read_package(folder).model_file == "model.json"
    assert read_package(folder).model.metrics["tax_rate"].value == 0.25


def test_packages_without_one_clear_model_file(tmp_path):
    text = FIXTURE.read_text()
    with zipfile.ZipFile(tmp_path / "two.epm", "w") as zf:
        zf.writestr("a.json", text)
        zf.writestr("b.json", text)
    with pytest.raises(EpmError, match=r"several model files \(a.json, b.json\)") as e:
        read_package(tmp_path / "two.epm")
    assert e.value.code == "invalid_package"
    with zipfile.ZipFile(tmp_path / "wrong.epm", "w") as zf:
        zf.writestr("deal.json", '{"metrics": {"x": {}}}')
    with pytest.raises(EpmError, match="deal.json is invalid") as e:
        read_package(tmp_path / "wrong.epm")
    assert e.value.code == "invalid_model"
    with zipfile.ZipFile(tmp_path / "none.epm", "w") as zf:
        zf.writestr("a.json", "[1, 2]")
        zf.writestr("b.json", '{"rows": []}')
    with pytest.raises(EpmError, match=r"no model.json \(none of a.json, b.json is a valid model"):
        read_package(tmp_path / "none.epm")
    with zipfile.ZipFile(tmp_path / "text.epm", "w") as zf:
        zf.writestr("model.json", "hello")
    with pytest.raises(EpmError, match="model.json is invalid"):
        read_package(tmp_path / "text.epm")


def test_a_model_json_alone_in_its_folder_brings_the_folder(ws, tmp_path):
    """Like model.json: the inputs/ and functions.py beside it are part of the model."""
    folder = tmp_path / "deal"
    folder.mkdir()
    path = folder / "any_file_name.json"
    path.write_bytes(b"\xef\xbb\xbf" + FIXTURE.read_bytes())  # as saved by some editors
    (folder / "notes.json").write_text('{"about": "not a model"}')
    assert folder_models(folder) == ["any_file_name.json"]
    assert package_root(path) == folder and find_model(path) == folder
    opened = Workspace.open(path)
    assert opened.path == folder and opened.model_file == "any_file_name.json"
    assert opened.model == ws.model and opened.inputs == {} and opened.functions is None
    assert opened.run().checks["balance_sheet_balances"].passed
    assert read_package_bytes(path.read_bytes()).model == ws.model

    # saved in place, with what is added to it beside it
    opened.apply([TAX])
    opened.set_input("inputs/a.csv", b"x")
    assert opened.save(include_cache=False) == folder
    assert sorted(p.name for p in folder.iterdir()) == [
        "any_file_name.json",
        "inputs",
        "notes.json",
    ]
    assert load_model(path).metrics["tax_rate"].value == 0.31
    assert json.loads(path.read_text())["settings"]["name"] == "Toy three-statement model"
    assert Workspace.open(path).inputs == {"inputs/a.csv": b"x"}
    pack(path, tmp_path / "packed.epm")
    assert zipfile.ZipFile(tmp_path / "packed.epm").namelist() == [
        "any_file_name.json",
        "inputs/a.csv",
    ]


def test_a_model_json_beside_another_model_is_read_on_its_own(ws, tmp_path):
    (tmp_path / "model.json").write_text(FIXTURE.read_text())
    (tmp_path / "inputs").mkdir()
    (tmp_path / "inputs" / "a.csv").write_text("x")
    path = tmp_path / "any_file_name.json"
    path.write_text(FIXTURE.read_text())
    assert package_root(path) == path and find_model(path) == path
    opened = Workspace.open(path)
    assert opened.path == path and opened.model == ws.model and opened.inputs == {}

    # the model alone is saved in place; model.json and its inputs are left alone
    opened.apply([TAX])
    assert opened.save() == path
    assert load_model(path).metrics["tax_rate"].value == 0.31
    assert load_model(tmp_path / "model.json").metrics["tax_rate"].value == 0.25

    # anything more needs a package
    opened.set_input("inputs/b.csv", b"y")
    with pytest.raises(EpmError, match="single model file .* fm pack any_file_name.json") as e:
        opened.save()
    assert e.value.code == "invalid_path"
    pack(path, tmp_path / "packed.epm")
    packed = read_package(tmp_path / "packed.epm")
    assert packed.model_file == "model.json" and packed.inputs == {}

    # without model.json, two models in one folder: neither is the folder's
    (tmp_path / "model.json").unlink()
    (tmp_path / "second.json").write_text(FIXTURE.read_text())
    assert folder_models(tmp_path) == ["any_file_name.json", "second.json"]
    assert package_root(tmp_path / "second.json") == tmp_path / "second.json"
    with pytest.raises(EpmError, match=r"several model files \(any_file_name.json, second.json"):
        read_package(tmp_path)

    (tmp_path / "wrong.json").write_text('{"metrics": {"x": {}}}')
    with pytest.raises(EpmError, match="is not a valid model") as e:
        Workspace.open(tmp_path / "wrong.json")
    assert e.value.code == "invalid_model"
    with pytest.raises(EpmError, match="not a ZIP archive or a JSON model"):
        read_package_bytes(b"[1, 2, 3]")


def test_model_folder_reads_only_its_own_files(ws, tmp_path):
    # a model.json may sit in Downloads, or next to epm.exe: nothing else there is read
    ws.set_input("inputs/x.csv", b"1")
    ws.save(tmp_path / "m.epm", include_cache=False)
    unpack(tmp_path / "m.epm", tmp_path / "dir")
    (tmp_path / "dir" / "epm.exe").write_bytes(b"MZ" * 1000)
    (tmp_path / "dir" / "other").mkdir()
    (tmp_path / "dir" / "other" / "notes.txt").write_text("x")
    pkg = read_package(tmp_path / "dir")
    assert set(package_files(pkg)) == {"model.json", "inputs/x.csv"}
    Workspace.open(tmp_path / "dir").save()
    assert (tmp_path / "dir" / "epm.exe").is_file() and (tmp_path / "dir" / "other").is_dir()


def test_cache_without_pyarrow(ws, tmp_path, monkeypatch):
    """The slimmed Windows program has no pyarrow: series are recalculated, not saved."""
    import epm.engine.cache as cache

    ws.run()
    saved = ws.save(tmp_path / "full.epm")  # with pyarrow: series in parquet files
    monkeypatch.setattr(cache, "parquet_available", lambda: False)
    reopened = Workspace.open(saved)  # the parquet files are ignored, not an error
    after = reopened.run()
    assert set(after.computed) >= {"revenue", "ebitda"}
    for name, value in ws.run().values.items():
        np.testing.assert_allclose(np.asarray(value, float), np.asarray(after.values[name], float))
    path = reopened.save(tmp_path / "slim.epm")
    names = zipfile.ZipFile(path).namelist()
    assert "cache/index.json" in names and not [n for n in names if n.endswith(".parquet")]
    assert Workspace.open(path).run().status["revenue"].state == "ok"
