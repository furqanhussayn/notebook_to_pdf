"""Notebook-to-PDF conversion and error reporting."""

from __future__ import annotations

import json
from pathlib import Path

import nbformat
from nbconvert import WebPDFExporter
from nbformat import NBFormatError
from nbformat.reader import NotJSONError
from nbformat.validator import ValidationError as NotebookValidationError

from .file_manager import find_notebooks, select_notebooks
from .image_handler import inline_local_images
from .notebook_utils import is_effectively_empty


def convert_notebook(notebook_path: Path, output_dir: Path) -> bool:
    """Convert one notebook to PDF. Returns True on success."""
    output_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = output_dir / f"{notebook_path.stem}.pdf"

    if is_effectively_empty(notebook_path):
        print(f"[SKIP] Empty notebook (likely open-ended): {notebook_path.name}")
        return False

    if pdf_path.exists():
        while True:
            try:
                answer = input(f"{pdf_path.name} already exists. Replace it? [y/n]: ").strip().lower()
            except EOFError:
                print(f"[SKIP] Kept existing PDF: {pdf_path}")
                return False

            if answer == "y":
                break
            if answer == "n":
                print(f"[SKIP] Kept existing PDF: {pdf_path}")
                return False
            print("Please enter y or n.")

    try:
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
        temporary_pdf = pdf_path.with_suffix(".tmp.pdf")
        temporary_pdf.write_bytes(body)
        temporary_pdf.replace(pdf_path)

        print(f"[OK]   {notebook_path.name} -> {pdf_path}")
        return True
    except Exception as error:
        print(format_conversion_failure(notebook_path, error))
        return False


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


def batch_convert(folder: Path, recursive: bool, selectors: list[str] | None = None) -> None:
    """Convert all matching notebooks in a folder."""
    output_dir = folder / "PDFs"
    available = sorted(find_notebooks(folder, output_dir, recursive))
    notebooks = select_notebooks(available, selectors) if selectors is not None else available

    if not notebooks:
        if selectors is None:
            print(f"No .ipynb files found in: {folder}")
        else:
            print("No selected notebooks to convert.")
        return

    print(f"Found {len(notebooks)} notebook(s). Output folder: {output_dir}\n")
    succeeded = 0
    skipped = 0

    for notebook in notebooks:
        if is_effectively_empty(notebook):
            print(f"[SKIP] Empty notebook (likely open-ended): {notebook.name}")
            skipped += 1
        elif convert_notebook(notebook, output_dir):
            succeeded += 1

    print(f"\nFinished: {succeeded} converted, {skipped} empty notebook(s) skipped.")
    print(f"PDFs saved in: {output_dir}")
