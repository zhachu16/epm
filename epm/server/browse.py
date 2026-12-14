"""The folders and models the UI's Open dialog lists, so a model can be chosen by its path.

A browser cannot tell the page where a chosen file is, and the session needs the path to
save to it, so the dialog browses the session's own file system instead. Only names are
listed: folders, ``.epm`` archives and JSON files that hold a model.
"""

from __future__ import annotations

import os
import string
import sys
from pathlib import Path
from typing import Any

from ..errors import EpmError
from ..package import EXTENSION, MODEL_FILE, is_model_json

MAX_ENTRIES = 2000  # a folder of thousands is listed in part; the path box reaches the rest


def roots() -> list[str]:
    """Where browsing can start besides the home folder: the drives on Windows, else ``/``."""
    if sys.platform != "win32":
        return ["/"]
    if hasattr(os, "listdrives"):  # Python 3.12+: asks Windows, without touching each drive
        return sorted(os.listdrives())
    return [f"{d}:\\" for d in string.ascii_uppercase if os.path.isdir(f"{d}:\\")]


def browse(folder: str | Path) -> dict[str, Any]:
    """List ``folder``: its subfolders, and the models in it that can be opened."""
    path = Path(folder).expanduser()
    if path.is_file():
        path = path.parent
    path = path.resolve()
    if not path.is_dir():
        raise EpmError("missing_file", f"'{path}' is not a folder")
    try:
        children = sorted(path.iterdir(), key=lambda c: c.name.casefold())
    except OSError as e:
        raise EpmError("unreadable", f"cannot list '{path}': {e.strerror or e}") from None
    folders: list[dict[str, Any]] = []
    models: list[dict[str, Any]] = []
    for child in children:
        if child.name.startswith(".") or len(folders) + len(models) >= MAX_ENTRIES:
            continue
        try:
            if child.is_dir():
                # model.json only: telling a folder's other JSON apart means reading it
                entry = {"name": child.name, "path": str(child), "kind": "folder"}
                folders.append(entry | {"model": True} if (child / MODEL_FILE).is_file() else entry)
            elif child.suffix.lower() == EXTENSION and child.is_file():
                models.append({"name": child.name, "path": str(child), "kind": "archive"})
            elif is_model_json(child):
                models.append({"name": child.name, "path": str(child), "kind": "model"})
        except OSError:  # unreadable or vanished while listing: leave it out
            continue
    parent = path.parent if path.parent != path else None
    return {
        "path": str(path),
        "parent": str(parent) if parent else None,
        "home": str(Path.home()),
        "roots": roots(),
        "entries": folders + models,
        "truncated": len(folders) + len(models) >= MAX_ENTRIES,
    }
