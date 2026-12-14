"""``.epm`` packages: ordinary ZIP archives, or the same layout unpacked in a directory.

::

    model.json      definitions (authoritative)
    inputs/         source files (authoritative)
    functions.py    optional custom functions (authoritative)
    cache/          optional calculated values, keyed by fingerprint (regenerable)

The model file may have another name: without a ``model.json``, the one ``*.json`` file at
the top level that holds a valid model is used, and is written back under its own name.

A model's JSON file can also be opened by itself. When it is its folder's model (as above),
it stands for the folder, so the ``inputs/`` and ``functions.py`` beside it come with it
(:func:`package_root`). Any other model JSON is read on its own, with no inputs or functions.
"""

from __future__ import annotations

import io
import os
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from ..errors import EpmError
from ..model import Model, dump_model

EXTENSION = ".epm"
MODEL_FILE = "model.json"
MAX_ENTRIES = 10_000
MAX_TOTAL_BYTES = 2 * 1024**3
_SKIP_NAMES = {".DS_Store", "__pycache__"}


@dataclass
class Package:
    model: Model
    inputs: dict[str, bytes] = field(default_factory=dict)  # "inputs/..." → bytes
    functions: str | None = None
    cache: dict[str, bytes] = field(default_factory=dict)  # "cache/..." → bytes
    model_file: str = MODEL_FILE  # what the model's file is called in the package


def _safe_name(name: str) -> str:
    p = PurePosixPath(name)
    if p.is_absolute() or ".." in p.parts or "\\" in name or name.startswith("/"):
        raise EpmError("unsafe_archive", f"archive entry '{name}' has an unsafe path")
    return str(p)


def _parse_model(data: bytes) -> Model:
    """Parse a model file; raises ``ValueError`` if it is not one."""
    # utf-8-sig: editors on Windows put a byte-order mark in front of JSON
    return Model.model_validate_json(data.decode("utf-8-sig"))


def _find_model(pkg_files: dict[str, bytes]) -> tuple[str, Model]:
    """The package's model file: ``model.json``, else the one top-level JSON model."""
    if MODEL_FILE in pkg_files:
        try:
            return MODEL_FILE, _parse_model(pkg_files[MODEL_FILE])
        except ValueError as e:
            raise EpmError("invalid_model", f"{MODEL_FILE} is invalid: {e}") from None
    found: list[tuple[str, Model]] = []
    invalid: dict[str, ValueError] = {}
    for name in sorted(n for n in pkg_files if "/" not in n and n.lower().endswith(".json")):
        try:
            found.append((name, _parse_model(pkg_files[name])))
        except ValueError as e:
            invalid[name] = e
    if len(found) == 1:
        return found[0]
    if found:
        names = ", ".join(name for name, _ in found)
        raise EpmError(
            "invalid_package",
            f"the package has several model files ({names}); keep one, or name it {MODEL_FILE}",
        )
    if len(invalid) == 1:
        [(name, error)] = invalid.items()
        raise EpmError("invalid_model", f"{name} is invalid: {error}") from None
    hint = f" (none of {', '.join(invalid)} is a valid model)" if invalid else ""
    raise EpmError("invalid_package", f"the package has no {MODEL_FILE}{hint}")


def _route(pkg_files: dict[str, bytes]) -> Package:
    model_file, model = _find_model(pkg_files)
    pkg = Package(model, model_file=model_file)
    for name, data in pkg_files.items():
        if name.startswith("inputs/"):
            pkg.inputs[name] = data
        elif name.startswith("cache/"):
            pkg.cache[name] = data
        elif name == "functions.py":
            pkg.functions = data.decode("utf-8")
    return pkg


def _model_candidates(folder: Path) -> list[Path]:
    """The files that may hold a folder's model: model.json, else its top-level JSON files."""
    if (folder / MODEL_FILE).is_file():
        return [folder / MODEL_FILE]
    found = [p for p in folder.iterdir() if p.suffix.lower() == ".json" and p.is_file()]
    return sorted(p for p in found if not p.is_symlink())


def folder_models(folder: str | Path) -> list[str]:
    """The names of the files in ``folder`` that would be read as its model.

    One name is the folder's model. None means it has no model; several, that it has no
    clear one (no model.json, and more than one model JSON).
    """
    folder = Path(folder)
    if not folder.is_dir():
        return []
    if (folder / MODEL_FILE).is_file():
        return [MODEL_FILE]
    names = []
    for candidate in _model_candidates(folder):
        try:
            _parse_model(candidate.read_bytes())
        except (OSError, ValueError):
            continue
        names.append(candidate.name)
    return names


def is_model_json(path: str | Path, limit: int = 16 * 1024**2) -> bool:
    """Whether ``path`` is a JSON file that holds a valid model (larger files are not read)."""
    path = Path(path)
    try:
        if path.suffix.lower() != ".json" or not path.is_file() or path.stat().st_size > limit:
            return False
        _parse_model(path.read_bytes())
    except (OSError, ValueError):
        return False
    return True


def locate_model(path: str | Path) -> Path:
    """The model a person means by ``path``, as :func:`package_root` gives it.

    ``path`` may name a model's JSON file, a folder with one model, or a ``.epm`` file.
    Raises ``EpmError`` when it does not exist, or is a folder with no model or several.
    """
    path = Path(path).expanduser()
    if not path.exists():
        raise EpmError("missing_file", f"'{path}' does not exist")
    if path.is_dir():
        models = folder_models(path)
        if not models:
            raise EpmError("no_model", f"'{path}' has no model.json or other model JSON file")
        if len(models) > 1:
            raise EpmError(
                "ambiguous_model",
                f"'{path}' holds several models ({', '.join(models)}): open one of them",
            )
        return path.resolve()
    # a folder's model JSON stands for the folder, with its inputs/ and functions.py
    return package_root(path.resolve())


def package_root(path: str | Path) -> Path:
    """Where the model at ``path`` lives as a package, which is where it is saved and served.

    A model's JSON file that is its folder's model stands for the folder: the ``inputs/``
    and ``functions.py`` beside it are part of the model. Any other path is its own root.
    """
    path = Path(path)
    if path.suffix.lower() != ".json" or not path.is_file():
        return path
    if path.name == MODEL_FILE or folder_models(path.parent) == [path.name]:
        return path.parent
    return path


def read_package(path: str | Path) -> Package:
    """Read a ``.epm`` archive, a directory with the same layout, or a model's JSON file."""
    path = package_root(path)
    if path.is_dir():
        # Only the package's own files: a model may sit in a folder full of other things
        # (Downloads, or next to epm.exe), which are neither read nor kept.
        candidates = [*_model_candidates(path), path / "functions.py"]
        for sub in ("inputs", "cache"):
            if (path / sub).is_dir():
                candidates += sorted((path / sub).rglob("*"))
        files = {}
        for f in candidates:
            rel = f.relative_to(path).as_posix()
            if f.is_file() and not f.is_symlink() and not set(f.parts) & _SKIP_NAMES:
                files[rel] = f.read_bytes()
        return _route(files)
    if not path.exists():
        raise EpmError("missing_file", f"'{path}' does not exist")
    if zipfile.is_zipfile(path):
        return _route(_unzip(path, f"'{path}'"))
    return _single_model(path.read_bytes(), f"'{path}'")


def read_package_bytes(data: bytes) -> Package:
    """Read a ``.epm`` archive, or a single model file, held in memory."""
    if zipfile.is_zipfile(io.BytesIO(data)):
        return _route(_unzip(io.BytesIO(data), "the data"))
    return _single_model(data, "the data")


def is_model_file(path: str | Path) -> bool:
    """Whether ``path`` is a single model file rather than an archive or a directory."""
    path = Path(path)
    return path.is_file() and not zipfile.is_zipfile(path)


def _single_model(data: bytes, what: str) -> Package:
    """A package of just a model, from the JSON of one."""
    if not data.lstrip(b"\xef\xbb\xbf \t\r\n").startswith(b"{"):
        raise EpmError("invalid_package", f"{what} is not a ZIP archive or a JSON model")
    try:
        return Package(_parse_model(data))
    except ValueError as e:
        raise EpmError("invalid_model", f"{what} is not a valid model: {e}") from None


def _unzip(source, what: str) -> dict[str, bytes]:
    try:
        with zipfile.ZipFile(source) as zf:
            infos = [i for i in zf.infolist() if not i.is_dir()]
            if len(infos) > MAX_ENTRIES:
                raise EpmError("unsafe_archive", f"archive has more than {MAX_ENTRIES} entries")
            if sum(i.file_size for i in infos) > MAX_TOTAL_BYTES:
                raise EpmError("unsafe_archive", "archive is larger than 2 GiB uncompressed")
            return {_safe_name(i.filename): zf.read(i) for i in infos}
    except zipfile.BadZipFile:
        raise EpmError("invalid_package", f"{what} is not a ZIP archive") from None


def package_files(pkg: Package, include_cache: bool = True) -> dict[str, bytes]:
    files = {pkg.model_file: dump_model(pkg.model).encode("utf-8")}
    if pkg.functions is not None:
        files["functions.py"] = pkg.functions.encode("utf-8")
    files.update(sorted(pkg.inputs.items()))
    if include_cache:
        files.update(sorted(pkg.cache.items()))
    return files


def write_package(pkg: Package, path: str | Path, include_cache: bool = True) -> None:
    """Write atomically: to a temporary file next to ``path``, then rename over it.

    If ``path`` is an existing directory, write the unpacked layout there instead.
    """
    path = Path(path)
    files = package_files(pkg, include_cache)
    if path.is_dir():
        _write_dir(files, path)
        return
    _replace_file(path, lambda fh: _zip(files, fh))


def write_model_file(model: Model, path: str | Path) -> None:
    """Write a single model file, atomically."""
    data = dump_model(model).encode("utf-8")
    _replace_file(Path(path), lambda fh: fh.write(data))


def _replace_file(path: Path, write) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as fh:
            write(fh)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def package_bytes(pkg: Package, include_cache: bool = True) -> bytes:
    """The ``.epm`` archive as bytes, identical to what :func:`write_package` writes."""
    buffer = io.BytesIO()
    _zip(package_files(pkg, include_cache), buffer)
    return buffer.getvalue()


def _zip(files: dict[str, bytes], fh) -> None:
    # fixed timestamps and modes keep archives deterministic
    with zipfile.ZipFile(fh, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in files.items():
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, data)


def _write_dir(files: dict[str, bytes], root: Path) -> None:
    """Write the unpacked layout, replacing cache/ and removed inputs."""
    for sub in ("cache", "inputs"):
        folder = root / sub
        if folder.is_dir():
            for f in folder.rglob("*"):
                if f.is_file() and f.relative_to(root).as_posix() not in files:
                    f.unlink()
    if "functions.py" not in files:
        (root / "functions.py").unlink(missing_ok=True)
    for name, data in files.items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name(f".{target.name}.tmp")
        tmp.write_bytes(data)
        os.replace(tmp, target)


def unpack(archive: str | Path, directory: str | Path) -> None:
    target = Path(directory)
    if target.exists() and any(target.iterdir()):
        raise EpmError("not_empty", f"'{target}' is not empty")
    target.mkdir(parents=True, exist_ok=True)
    _write_dir(package_files(read_package(archive)), target)


def pack(directory: str | Path, archive: str | Path, include_cache: bool = True) -> None:
    """Zip a model directory, or a single model file, into an archive."""
    write_package(read_package(directory), archive, include_cache)
