"""Notebook-to-PDF conversion and error reporting."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from collections.abc import Callable
from enum import Enum
from pathlib import Path
from typing import Literal

import nbformat
from nbconvert import WebPDFExporter

from nbformat import NBFormatError
from nbformat.reader import NotJSONError
from nbformat.validator import ValidationError as NotebookValidationError
from tqdm import tqdm

from .browser import BrowserSetupError, prepare_browser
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

# Captured before tests or callers can replace the module-level exporter.
_REAL_WEBPDF_EXPORTER = WebPDFExporter


class ConversionOutcome(Enum):
    """Result of attempting to convert one notebook."""

    CONVERTED = "converted"
    SKIPPED_EMPTY = "skipped_empty"
    SKIPPED_UP_TO_DATE = "skipped_up_to_date"
    SKIPPED_KEEP_EXISTING = "skipped_keep_existing"
    FAILED = "failed"

    def __bool__(self) -> bool:
        return self is ConversionOutcome.CONVERTED


def _normalize_overwrite(overwrite: OverwriteMode | bool) -> OverwriteMode:
    """Accept the former boolean option while supporting explicit modes."""
    if overwrite is True:
        return "force"
    if overwrite is False:
        return "ask"
    if overwrite not in ("smart", "ask", "force"):
        raise ValueError(f"Unknown overwrite mode: {overwrite}")
    return overwrite


def _exporter_needs_browser(exporter_class: object) -> bool:
    """Return True for nbconvert's WebPDF exporter or a subclass of it.

    Substitute exporters (for example test doubles or custom renderer classes)
    are responsible for their own browser dependencies.
    """
    return isinstance(exporter_class, type) and issubclass(
        exporter_class, _REAL_WEBPDF_EXPORTER
    )


def convert_notebook(
    notebook_path: Path,
    output_dir: Path,
    status: StatusWriter = print,
    overwrite: OverwriteMode | bool = "smart",
    *,
    quiet: bool = False,
    output_path: Path | None = None,
) -> ConversionOutcome:
    """Convert one notebook, optionally skipping an up-to-date output.

    ``smart`` skips a PDF whose stored notebook signature matches. ``ask``
    prompts before replacement, while ``force`` always regenerates the PDF.
    ``output_path`` overrides the generated PDF filename for a single notebook.
    """
    overwrite = _normalize_overwrite(overwrite)

    def report(message: str) -> None:
        if not quiet:
            status(message)

    if is_effectively_empty(notebook_path):
        report(f"[SKIP] Empty notebook (likely open-ended): {notebook_path.name}")
        return ConversionOutcome.SKIPPED_EMPTY

    pdf_path = output_path if output_path is not None else output_dir / f"{notebook_path.stem}.pdf"
    if pdf_path.exists() and overwrite == "smart" and pdf_is_up_to_date(
        notebook_path, pdf_path
    ):
        # Backfill a signature for older PDFs considered current by mtime.
        write_stored_signature(pdf_path, file_signature(notebook_path))
        report(f"[SKIP] Up to date: {notebook_path.name}")
        return ConversionOutcome.SKIPPED_UP_TO_DATE

    if pdf_path.exists() and overwrite == "ask":
        while True:
            try:
                answer = input(
                    f"{pdf_path.name} already exists. Replace it? [y/n]: "
                ).strip().lower()
            except EOFError:
                report(f"[SKIP] Kept existing PDF: {pdf_path}")
                return ConversionOutcome.SKIPPED_KEEP_EXISTING

            if answer == "y":
                break
            if answer == "n":
                report(f"[SKIP] Kept existing PDF: {pdf_path}")
                return ConversionOutcome.SKIPPED_KEEP_EXISTING
            report("Please enter y or n.")

    try:
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        exporter = WebPDFExporter()
        exporter.exclude_input_prompt = True
        exporter.exclude_output_prompt = True

        # Inline local Markdown images so rendering does not depend on file URLs.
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

        # Replace the destination only after successful conversion and writing.
        with tempfile.NamedTemporaryFile(
            mode="wb",
            prefix=f".{notebook_path.stem}.",
            suffix=".tmp.pdf",
            dir=pdf_path.parent,
            delete=False,
        ) as temporary_file:
            temporary_pdf = Path(temporary_file.name)
            temporary_file.write(body)
        try:
            temporary_pdf.replace(pdf_path)
        finally:
            temporary_pdf.unlink(missing_ok=True)

        write_stored_signature(pdf_path, file_signature(notebook_path))
        report(f"[OK]   {notebook_path.name} -> {pdf_path}")
        return ConversionOutcome.CONVERTED
    except Exception as error:
        print(format_conversion_failure(notebook_path, error), file=sys.stderr)
        return ConversionOutcome.FAILED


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

    if isinstance(error, BrowserSetupError):
        return (
            "Browser installation failed",
            message,
            "Check your internet connection, disk space, and permissions, then "
            "retry with nb2pdf --install-browser.",
        )

    command = str(getattr(error, "cmd", "")).lower()
    if isinstance(error, subprocess.CalledProcessError) and "playwright" in command:
        return (
            "Browser installation failed",
            message,
            "Check your internet connection, disk space, and permissions, then "
            "retry with nb2pdf --install-browser.",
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
            "Run `nb2pdf --install-browser`. For manual setup: "
            "python -m playwright install chromium",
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
            "Run `nb2pdf --install-browser` to repair Chromium, and check that "
            "the notebook HTML is not hanging on remote assets.",
        )

    return ("Conversion failed", f"{type(error).__name__}: {message}", "")


def batch_convert(
    folder: Path,
    recursive: bool,
    selectors: list[str] | None = None,
    *,
    output_dir: Path | None = None,
    output_file: Path | None = None,
    overwrite: OverwriteMode | bool = "smart",
    dry_run: bool = False,
    quiet: bool = False,
    browser_auto_install: bool | None = None,
) -> int:
    """Convert matching notebooks and return a nonzero status on failures.

    ``browser_auto_install`` controls first-use Chromium setup. ``None`` skips
    the browser check entirely for library callers; the CLI always passes an
    explicit boolean. The check runs only when the configured exporter is
    nbconvert's WebPDF exporter, which is the only exporter that needs Chromium.
    """
    overwrite_mode = _normalize_overwrite(overwrite)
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

    if output_file is not None and len(notebooks) != 1:
        print(
            "[FAIL] A .pdf output filename can only be used with one notebook.",
            file=sys.stderr,
        )
        return 1

    destination = output_file if output_file is not None else output_dir

    if dry_run:
        planned = 0
        empty = 0
        for notebook in notebooks:
            if is_effectively_empty(notebook):
                empty += 1
                if not quiet:
                    print(f"[SKIP] Empty notebook (likely open-ended): {notebook.name}")
                continue
            planned += 1
            if not quiet:
                target = output_file or output_dir / (notebook.stem + ".pdf")
                print(f"[DRY-RUN] {notebook} -> {target}")
        if not quiet:
            print(
                f"\nDry run: {planned} notebook(s) would be converted, "
                f"{empty} empty notebook(s) skipped."
            )
        return 1 if selection_errors else 0

    if (
        browser_auto_install is not None
        and _exporter_needs_browser(WebPDFExporter)
        and any(not is_effectively_empty(notebook) for notebook in notebooks)
    ):
        if not prepare_browser(
            auto_install=browser_auto_install, quiet=quiet
        ).ready:
            return 1

    if not quiet:
        label = "Output file" if output_file is not None else "Output folder"
        print(f"Found {len(notebooks)} notebook(s). {label}: {destination}\n")

    succeeded = 0
    skipped_empty = 0
    skipped_up_to_date = 0
    skipped_existing = 0
    failed = 0

    def convert_one(notebook: Path, status: StatusWriter) -> None:
        nonlocal succeeded, skipped_empty, skipped_up_to_date, skipped_existing, failed
        outcome = convert_notebook(
            notebook,
            output_dir,
            status=status,
            overwrite=overwrite_mode,
            quiet=quiet,
            output_path=output_file,
        )
        if outcome is ConversionOutcome.CONVERTED:
            succeeded += 1
        elif outcome is ConversionOutcome.SKIPPED_EMPTY:
            skipped_empty += 1
        elif outcome is ConversionOutcome.SKIPPED_UP_TO_DATE:
            skipped_up_to_date += 1
        elif outcome is ConversionOutcome.SKIPPED_KEEP_EXISTING:
            skipped_existing += 1
        else:
            failed += 1

    if quiet:
        for notebook in notebooks:
            convert_one(notebook, print)
    else:
        with tqdm(
            notebooks,
            desc="Converting",
            unit="notebook",
            total=len(notebooks),
            dynamic_ncols=True,
        ) as progress:
            for notebook in progress:
                progress.set_postfix_str(notebook.name, refresh=False)
                convert_one(notebook, tqdm.write)

        print(f"\nCompleted: {len(notebooks)}/{len(notebooks)}")
        print(
            f"Finished: {succeeded} converted, "
            f"{skipped_up_to_date} up to date, "
            f"{skipped_empty} empty notebook(s) skipped."
        )
        if skipped_existing:
            print(f"{skipped_existing} existing PDF(s) kept.")
        if failed:
            print(f"{failed} failed.")
        print(f"PDF saved as: {destination}" if output_file is not None else f"PDFs saved in: {destination}")
    return 1 if failed or selection_errors else 0
