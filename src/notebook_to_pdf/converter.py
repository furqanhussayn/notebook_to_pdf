"""Notebook-to-PDF conversion and error reporting."""

from __future__ import annotations

import json
<<<<<<< HEAD
import sys
import tempfile
=======
from collections.abc import Callable
from enum import Enum
>>>>>>> 5d995f692e5620627e5790a8efae6e2944ed1df7
from pathlib import Path
from typing import Literal

import nbformat
from nbconvert import WebPDFExporter
from nbformat import NBFormatError
from nbformat.reader import NotJSONError
from nbformat.validator import ValidationError as NotebookValidationError
from tqdm import tqdm

from .file_manager import find_notebooks, select_notebooks
from .image_handler import inline_local_images
from .notebook_utils import (
    file_signature,
    is_effectively_empty,
    pdf_is_up_to_date,
    write_stored_signature,
)

StatusWriter = Callable[[str], None]
OverwriteMode = Literal["smart", "ask", "force"]


<<<<<<< HEAD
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
=======
class ConversionOutcome(Enum):
    """Result of attempting to convert one notebook."""

    CONVERTED = "converted"
    SKIPPED_EMPTY = "skipped_empty"
    SKIPPED_UP_TO_DATE = "skipped_up_to_date"
    SKIPPED_KEEP_EXISTING = "skipped_keep_existing"
    FAILED = "failed"

    def __bool__(self) -> bool:
        return self is ConversionOutcome.CONVERTED


def convert_notebook(
    notebook_path: Path,
    output_dir: Path,
    status: StatusWriter = print,
    overwrite: OverwriteMode = "smart",
) -> ConversionOutcome:
    """Convert one notebook to PDF.

    overwrite:
        smart — skip when the PDF matches the notebook; reconvert when it changed
        ask — prompt before replacing an existing PDF
        force — always reconvert
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = output_dir / f"{notebook_path.stem}.pdf"

    if is_effectively_empty(notebook_path):
        status(f"[SKIP] Empty notebook (likely open-ended): {notebook_path.name}")
        return ConversionOutcome.SKIPPED_EMPTY

    if pdf_path.exists() and overwrite == "smart" and pdf_is_up_to_date(notebook_path, pdf_path):
        # Persist a signature for legacy PDFs that only passed the mtime check.
        write_stored_signature(pdf_path, file_signature(notebook_path))
        status(f"[SKIP] Up to date: {notebook_path.name}")
        return ConversionOutcome.SKIPPED_UP_TO_DATE

    if pdf_path.exists() and overwrite == "ask":
        while True:
            try:
                answer = input(f"{pdf_path.name} already exists. Replace it? [y/n]: ").strip().lower()
            except EOFError:
                status(f"[SKIP] Kept existing PDF: {pdf_path}")
                return ConversionOutcome.SKIPPED_KEEP_EXISTING

            if answer == "y":
                break
            if answer == "n":
                status(f"[SKIP] Kept existing PDF: {pdf_path}")
                return ConversionOutcome.SKIPPED_KEEP_EXISTING
            status("Please enter y or n.")
>>>>>>> 5d995f692e5620627e5790a8efae6e2944ed1df7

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
<<<<<<< HEAD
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
=======
        temporary_pdf = pdf_path.with_suffix(".tmp.pdf")
        temporary_pdf.write_bytes(body)
        temporary_pdf.replace(pdf_path)
        write_stored_signature(pdf_path, file_signature(notebook_path))

        status(f"[OK]   {notebook_path.name} -> {pdf_path}")
        return ConversionOutcome.CONVERTED
    except Exception as error:
        status(format_conversion_failure(notebook_path, error))
        return ConversionOutcome.FAILED
>>>>>>> 5d995f692e5620627e5790a8efae6e2944ed1df7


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
<<<<<<< HEAD
    *,
    output_dir: Path | None = None,
    overwrite: bool = False,
    dry_run: bool = False,
    quiet: bool = False,
) -> int:
    """Convert matching notebooks and return a nonzero status on failures."""
    output_dir = output_dir or folder / "PDFs"
=======
    overwrite: OverwriteMode = "smart",
) -> None:
    """Convert all matching notebooks in a folder."""
    output_dir = folder / "PDFs"
>>>>>>> 5d995f692e5620627e5790a8efae6e2944ed1df7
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

<<<<<<< HEAD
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
=======
    total = len(notebooks)
    print(f"Found {total} notebook(s). Output folder: {output_dir}\n")
    succeeded = 0
    skipped_empty = 0
    skipped_up_to_date = 0

    with tqdm(
        notebooks,
        desc="Converting",
        unit="notebook",
        total=total,
        dynamic_ncols=True,
    ) as progress:
        for notebook in progress:
            progress.set_postfix_str(notebook.name, refresh=False)
            if is_effectively_empty(notebook):
                tqdm.write(f"[SKIP] Empty notebook (likely open-ended): {notebook.name}")
                skipped_empty += 1
                continue

            outcome = convert_notebook(
                notebook,
                output_dir,
                status=tqdm.write,
                overwrite=overwrite,
            )
            if outcome is ConversionOutcome.CONVERTED:
                succeeded += 1
            elif outcome is ConversionOutcome.SKIPPED_UP_TO_DATE:
                skipped_up_to_date += 1
            elif outcome is ConversionOutcome.SKIPPED_EMPTY:
                skipped_empty += 1

    print(f"\nCompleted: {total}/{total}")
    print(
        f"Finished: {succeeded} converted, "
        f"{skipped_up_to_date} up to date, "
        f"{skipped_empty} empty notebook(s) skipped."
    )
    print(f"PDFs saved in: {output_dir}")
>>>>>>> 5d995f692e5620627e5790a8efae6e2944ed1df7
