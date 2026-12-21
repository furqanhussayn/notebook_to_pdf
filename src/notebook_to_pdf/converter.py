"""Notebook-to-PDF conversion and error reporting."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from typing import Literal

import nbformat
from nbconvert import WebPDFExporter
from nbformat import NBFormatError
from nbformat.reader import NotJSONError
from nbformat.validator import ValidationError as NotebookValidationError

from .file_manager import find_notebooks, select_notebooks
from .image_handler import inline_local_images
from .notebook_utils import is_effectively_empty


def _convert_notebook(
    notebook_path: Path,
    output_dir: Path,
    *,
    overwrite: bool = False,
    quiet: bool = False,
) -> Literal["converted", "skipped", "failed"]:
    """Convert one notebook; return converted, skipped, or failed."""
    if is_effectively_empty(notebook_path):
        if not quiet:
            print(f"[SKIP] Empty notebook (likely open-ended): {notebook_path.name}")
        return "skipped"

    pdf_path = output_dir / f"{notebook_path.stem}.pdf"
    if pdf_path.exists():
        if not overwrite:
            if quiet:
                return "skipped"
            while True:
                try:
                    answer = input(
                        f"{pdf_path.name} already exists. Replace it? [y/n]: "
                    ).strip().lower()
                except EOFError:
                    print(f"[SKIP] Kept existing PDF: {pdf_path}")
                    return "skipped"

                if answer == "y":
                    break
                if answer == "n":
                    print(f"[SKIP] Kept existing PDF: {pdf_path}")
                    return "skipped"
                print("Please enter y or n.")

    try:
        output_dir.mkdir(parents=True, exist_ok=True)
        exporter = WebPDFExporter()
        exporter.exclude_input_prompt = True
        exporter.exclude_output_prompt = True

        # Embed local Markdown images before rendering so WebPDF never relies on
        # the browser resolving paths outside the notebook's directory.
        notebook = nbformat.read(notebook_path, as_version=4)
        inline_local_images(notebook, notebook_path)
        resources = {
            "metadata": {
                "name": notebook_path.stem,
                "path": str(notebook_path.resolve().parent),
                "filename": str(notebook_path.resolve()),
            }
        }
        body, _resources = exporter.from_notebook_node(notebook, resources=resources)

        # Write only after successful conversion, avoiding half-written PDFs.
        temporary_file = tempfile.NamedTemporaryFile(
            mode="wb",
            prefix=f".{notebook_path.stem}.",
            suffix=".tmp.pdf",
            dir=output_dir,
            delete=False,
        )
        temporary_pdf = Path(temporary_file.name)
        try:
            with temporary_file:
                temporary_file.write(body)
            temporary_pdf.replace(pdf_path)
        finally:
            temporary_pdf.unlink(missing_ok=True)

        if not quiet:
            print(f"[OK]   {notebook_path.name} -> {pdf_path}")
        return "converted"
    except Exception as error:
        print(format_conversion_failure(notebook_path, error), file=sys.stderr)
        return "failed"


def convert_notebook(
    notebook_path: Path,
    output_dir: Path,
    *,
    overwrite: bool = False,
    quiet: bool = False,
) -> bool:
    """Convert one notebook to PDF. Returns True on success."""
    return (
        _convert_notebook(
            notebook_path,
            output_dir,
            overwrite=overwrite,
            quiet=quiet,
        )
        == "converted"
    )


def format_conversion_failure(notebook_path: Path, error: BaseException) -> str:
    """Build a multi-line failure report with a clear cause category."""
    category, detail, hint = classify_conversion_error(error)
    lines = [f"[FAIL] {notebook_path.name}: {category}"]
    if detail:
        lines.append(f"       {detail}")
    if hint:
        lines.append(f"       Hint: {hint}")
    return "\n".join(lines)


def classify_conversion_error(error: BaseException) -> tuple[str, str, str]:
    """Map low-level exceptions to user-facing conversion failure categories.

    Returns (category, detail, hint).
    """
    message = str(error).strip() or type(error).__name__
    lowered = message.lower()
    cause = error.__cause__ or error.__context__
    cause_text = str(cause).strip() if cause else ""
    combined = f"{lowered}\n{cause_text.lower()}"

    if isinstance(error, FileNotFoundError) and "image" in lowered:
        return (
            "Missing image",
            message,
            "Check the Markdown/HTML image path relative to the notebook folder.",
        )

    if isinstance(error, ValueError) and "unsupported image type" in lowered:
        return (
            "Missing image",
            message,
            "Use a common image format (png, jpg, gif, svg, webp) referenced by a local path.",
        )

    if isinstance(error, (NotJSONError, NotebookValidationError, NBFormatError)):
        return (
            "Corrupted notebook",
            message,
            "Re-open the .ipynb in Jupyter and save it, or restore from a known-good copy.",
        )

    if isinstance(error, (json.JSONDecodeError, UnicodeDecodeError)):
        return (
            "Corrupted notebook",
            message,
            "The file is not valid notebook JSON; restore or re-export it from Jupyter.",
        )

    chromium_markers = (
        "no suitable chromium",
        "chromium executable",
        "playwright is not installed",
        "executable doesn't exist",
        "browserType.launch",
        "playwright install chromium",
    )
    if any(marker in combined for marker in chromium_markers):
        return (
            "Missing Chromium",
            message,
            'Install browser support with: python -m pip install "nbconvert[webpdf]" '
            "&& python -m playwright install chromium",
        )

    pdf_markers = (
        "building pdf",
        "page.goto",
        "page.pdf",
        "networkidle",
        "target closed",
        "browser has been closed",
        "playwright",
    )
    if (
        any(marker in combined for marker in pdf_markers)
        or isinstance(error, (TimeoutError, RuntimeError))
        or "timeout" in combined
    ):
        detail = message if not cause_text else f"{message} (cause: {cause_text})"
        return (
            "PDF rendering failed",
            detail,
            "Confirm Chromium works (`python -m playwright install chromium`) "
            "and that the notebook HTML is not hanging on remote assets.",
        )

    return ("Conversion failed", f"{type(error).__name__}: {message}", "")


def batch_convert(
    folder: Path,
    recursive: bool,
    selectors: list[str] | None = None,
    *,
    output_dir: Path | None = None,
    overwrite: bool = False,
    dry_run: bool = False,
    quiet: bool = False,
) -> int:
    """Convert matching notebooks and return a nonzero status on failures."""
    output_dir = output_dir or folder / "PDFs"
    available = sorted(find_notebooks(folder, output_dir, recursive))
    selection_errors: list[str] = []
    notebooks = (
        select_notebooks(available, selectors, errors=selection_errors)
        if selectors is not None
        else available
    )
    for error in selection_errors:
        print(error, file=sys.stderr)

    if not notebooks:
        if not quiet and selectors is None:
            print(f"No .ipynb files found in: {folder}")
        elif not quiet:
            print("No selected notebooks to convert.")
        return 1 if selection_errors else 0

    if dry_run:
        planned = 0
        skipped = 0
        for notebook in notebooks:
            if is_effectively_empty(notebook):
                skipped += 1
                if not quiet:
                    print(f"[SKIP] Empty notebook (likely open-ended): {notebook.name}")
                continue
            planned += 1
            if not quiet:
                pdf_path = output_dir / f"{notebook.stem}.pdf"
                print(f"[DRY-RUN] {notebook} -> {pdf_path}")
        if not quiet:
            print(
                f"\nDry run: {planned} notebook(s) would be converted, "
                f"{skipped} empty notebook(s) skipped."
            )
        return 0

    if not quiet:
        print(f"Found {len(notebooks)} notebook(s). Output folder: {output_dir}\n")
    succeeded = 0
    skipped = 0
    failed = 0

    for notebook in notebooks:
        outcome = _convert_notebook(
            notebook,
            output_dir,
            overwrite=overwrite,
            quiet=quiet,
        )
        if outcome == "converted":
            succeeded += 1
        elif outcome == "skipped":
            skipped += 1
        else:
            failed += 1

    if not quiet:
        print(
            f"\nFinished: {succeeded} converted, {skipped} skipped, "
            f"{failed} failed."
        )
        print(f"PDFs saved in: {output_dir}")
    return 1 if failed or selection_errors else 0
