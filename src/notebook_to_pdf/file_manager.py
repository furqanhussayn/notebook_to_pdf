"""Notebook discovery and selection helpers."""

from __future__ import annotations

import re
from pathlib import Path


def find_notebooks(folder: Path, output_dir: Path, recursive: bool):
    """Yield notebook paths under folder, skipping the PDF output directory."""
    pattern = "**/*.ipynb" if recursive else "*.ipynb"
    for path in folder.glob(pattern):
        # Never scan notebooks inside the generated PDF folder.
        try:
            path.relative_to(output_dir)
            continue
        except ValueError:
            pass

        if path.name.startswith(".") or path.name.endswith("-checkpoint.ipynb"):
            continue
        yield path


def parse_selection(values: list[str]) -> list[str]:
    """Split comma-separated notebook selectors and discard empty entries."""
    return [part.strip() for value in values for part in value.split(",") if part.strip()]


def select_notebooks(
    notebooks: list[Path],
    selectors: list[str],
    *,
    errors: list[str] | None = None,
) -> list[Path]:
    """Resolve notebook filenames or numeric lab identifiers."""
    selected = []

    def report(message: str) -> None:
        if errors is None:
            print(message)
        else:
            errors.append(message)

    for selector in selectors:
        requested = Path(selector).name
        requested_stem = Path(requested).stem if requested.lower().endswith(".ipynb") else requested
        matches = [
            path
            for path in notebooks
            if path.name.casefold() == requested.casefold()
            or path.stem.casefold() == requested_stem.casefold()
        ]

        if not matches and requested.isdigit():
            number = int(requested)
            matches = [
                path
                for path in notebooks
                if number in (int(value) for value in re.findall(r"\d+", path.stem))
            ]

        if len(matches) == 1:
            if matches[0] not in selected:
                selected.append(matches[0])
        elif len(matches) > 1:
            report(f"[AMBIGUOUS] {selector}: " + ", ".join(path.name for path in matches))
        else:
            report(f"[NOT FOUND] No notebook matches: {selector}")

    return selected
