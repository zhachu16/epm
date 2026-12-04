"""Access to a model's input files, independent of where they are stored."""

from __future__ import annotations

from pathlib import Path, PurePosixPath
from typing import Protocol


class FileProvider(Protocol):
    def read_bytes(self, path: str) -> bytes: ...


def check_relative_path(path: str) -> str:
    """Input paths are relative, use forward slashes, and never leave the model root."""
    p = PurePosixPath(path)
    if not path or p.is_absolute() or "\\" in path or ".." in p.parts or ":" in path:
        raise ValueError(
            f"file path '{path}' must be relative to the model, use '/' and not contain '..'"
        )
    return path


def check_input_path(path: str) -> str:
    """The path of an input file a model takes in: one file, in one spelling, in ``inputs/``.

    It becomes a file on disk and an entry in the archive. ``inputs/`` names no file, and
    ``inputs//a.csv`` and ``inputs/./a.csv`` are second spellings of ``inputs/a.csv``.
    """
    check_relative_path(path)
    p = PurePosixPath(path)
    if str(p) != path or not p.name.strip():
        raise ValueError(f"file path '{path}' must name a file, without empty or '.' parts")
    if p.parts[0] != "inputs" or len(p.parts) < 2:
        raise ValueError("input files live under 'inputs/'")
    return path


class DirectoryFiles:
    """Input files in a directory on disk, e.g. an unpacked model."""

    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()

    def read_bytes(self, path: str) -> bytes:
        check_relative_path(path)
        full = (self.root / path).resolve()
        if not full.is_relative_to(self.root):
            raise ValueError(f"file path '{path}' leaves the model directory")
        return full.read_bytes()

    def __repr__(self) -> str:
        return f"DirectoryFiles({str(self.root)!r})"


class MemoryFiles:
    """Input files held in memory, keyed by relative path."""

    def __init__(self, files: dict[str, bytes] | None = None):
        self.files = dict(files or {})

    def read_bytes(self, path: str) -> bytes:
        check_relative_path(path)
        try:
            return self.files[path]
        except KeyError:
            raise FileNotFoundError(path) from None
