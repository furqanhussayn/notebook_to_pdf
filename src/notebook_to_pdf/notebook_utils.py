"""Notebook validation and content hashing helpers."""

from __future__ import annotations

import hashlib
from pathlib import Path

import nbformat


def is_effectively_empty(notebook_path: Path) -> bool:
    """Return True if the notebook has no meaningful cell content."""
    try:
        notebook = nbformat.read(notebook_path, as_version=4)
        for cell in notebook.cells:
            if cell.cell_type == "code":
                if cell.source.strip() or cell.get("outputs"):
                    return False
            elif cell.source.strip():
                return False
        return True
    except Exception:
        # Let the normal conversion step report malformed notebooks.
        return False


def file_signature(path: Path) -> str:
    """Hash file contents so watch mode notices edits, not just timestamps."""
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
