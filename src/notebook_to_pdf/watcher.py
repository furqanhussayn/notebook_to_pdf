"""Folder watching for automatic notebook conversion."""

from __future__ import annotations

import time
from pathlib import Path

from .browser import prepare_browser
from .converter import OverwriteMode, convert_notebook
from .file_manager import find_notebooks
from .notebook_utils import file_signature, is_effectively_empty


def watch_folder(
    folder: Path,
    recursive: bool,
    interval: float,
    *,
    output_dir: Path | None = None,
    overwrite: OverwriteMode = "smart",
    quiet: bool = False,
    browser_auto_install: bool | None = None,
) -> None:
    """Watch for new or changed notebooks and convert them after they settle.

    ``browser_auto_install`` is checked only when the first convertible notebook
    is found. ``None`` skips the check for library callers.
    """
    output_dir = output_dir or folder / "PDFs"
    seen_signatures: dict[Path, str] = {}
    pending: dict[Path, tuple[int, float]] = {}
    browser_ready: bool | None = None

    if not quiet:
        print(f"Watching: {folder}")
        print(f"PDF output: {output_dir}")
        print("Save or add notebooks in this folder. Press Ctrl+C to stop.\n")

    try:
        while True:
            now = time.time()
            current_paths = set(find_notebooks(folder, output_dir, recursive))

            # Forget files that were removed.
            for old_path in list(seen_signatures):
                if old_path not in current_paths:
                    seen_signatures.pop(old_path, None)
                    pending.pop(old_path, None)

            for path in current_paths:
                try:
                    size = path.stat().st_size
                    previous_size, stable_since = pending.get(path, (-1, now))

                    if size != previous_size:
                        pending[path] = (size, now)
                        continue

                    # Wait until the file size has stopped changing.
                    if now - stable_since < 2.0:
                        continue

                    signature = file_signature(path)
                    if seen_signatures.get(path) == signature:
                        continue

                    if is_effectively_empty(path):
                        if not quiet:
                            print(f"[SKIP] Empty notebook (likely open-ended): {path.name}")
                        seen_signatures[path] = signature
                        continue

                    if browser_ready is None and browser_auto_install is not None:
                        if not prepare_browser(
                            auto_install=browser_auto_install, quiet=quiet
                        ).ready:
                            return
                        browser_ready = True

                    if convert_notebook(
                        path,
                        output_dir,
                        overwrite=overwrite,
                        quiet=quiet,
                    ):
                        seen_signatures[path] = signature
                except (OSError, PermissionError):
                    # The editor/agent may still be writing the file.
                    continue

            time.sleep(interval)
    except KeyboardInterrupt:
        if not quiet:
            print("\nStopped watching.")
