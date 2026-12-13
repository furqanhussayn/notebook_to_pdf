#!/usr/bin/env python3
"""
Batch-convert Jupyter notebooks to PDFs.

Default:
    python notebook_to_pdf.py "C:\\path\\to\\notebooks"
    python notebook_to_pdf.py 12,13
    python notebook_to_pdf.py Lab_12.ipynb,Lab_13.ipynb

Watch mode (automatically converts new/updated notebooks):
    python notebook_to_pdf.py "C:\\path\\to\\notebooks" --watch

PDFs are written to a "PDFs" folder inside the notebook directory.
Existing notebook outputs are preserved; notebooks are NOT re-executed.
Local Markdown images are embedded in the PDF; source notebooks are not modified.
Truly empty notebooks are skipped (useful for open-ended labs).
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import html
import mimetypes
import re
import sys
import time
from pathlib import Path
from urllib.parse import unquote, urlsplit

try:
    import nbformat
    from nbconvert import WebPDFExporter
except ImportError:
    print(
        "Missing dependencies. Install them with:\n"
        '  python -m pip install "nbconvert[webpdf]"\n'
        "  python -m playwright install chromium"
    )
    raise SystemExit(1)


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
        print(f"[FAIL] {notebook_path.name}: {error}")
        return False


def find_notebooks(folder: Path, output_dir: Path, recursive: bool):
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


def select_notebooks(notebooks: list[Path], selectors: list[str]) -> list[Path]:
    """Resolve notebook filenames or numeric lab identifiers."""
    selected = []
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
            print(f"[AMBIGUOUS] {selector}: " + ", ".join(path.name for path in matches))
        else:
            print(f"[NOT FOUND] No notebook matches: {selector}")

    return selected


HTML_IMAGE_SOURCE = re.compile(r'(<img\b[^>]*?\bsrc\s*=\s*)(["\']?)([^"\'\s>]+)(["\']?)', re.IGNORECASE)
MARKDOWN_IMAGE_SOURCE = re.compile(r'(!\[[^\]]*\]\()(<[^>]+>|[^)\s]+)(\))')


def local_image_data_uri(source: str, notebook_dir: Path) -> str:
    """Inline a local image so the browser PDF renderer doesn't depend on file URLs."""
    source = html.unescape(source).strip()
    if not source:
        return source
    parsed = urlsplit(source)
    is_windows_path = bool(re.match(r"^[A-Za-z]:[\\/]", source))

    if source.startswith("//") or (parsed.scheme and parsed.scheme.lower() != "file" and not is_windows_path):
        return source

    if parsed.scheme.lower() == "file":
        image_path = Path(unquote(parsed.path))
        if sys.platform == "win32" and re.match(r"^/[A-Za-z]:/", str(image_path)):
            image_path = Path(str(image_path)[1:])
    else:
        path_text = source if is_windows_path else unquote(parsed.path)
        image_path = Path(path_text)
        if not image_path.is_absolute():
            image_path = notebook_dir / image_path

    if not image_path.is_file():
        raise FileNotFoundError(f"Local notebook image not found: {image_path}")

    mime_type = mimetypes.guess_type(image_path.name)[0]
    if not mime_type or not mime_type.startswith("image/"):
        raise ValueError(f"Unsupported image type for notebook asset: {image_path}")

    encoded = base64.b64encode(image_path.read_bytes()).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"


def inline_local_images(notebook, notebook_path: Path) -> None:
    """Make Markdown image assets self-contained in the in-memory notebook."""
    notebook_dir = notebook_path.resolve().parent

    def replace_html_image(match: re.Match[str]) -> str:
        source = match.group(3)
        embedded = local_image_data_uri(source, notebook_dir)
        return f"{match.group(1)}{match.group(2)}{embedded}{match.group(4)}"

    def replace_markdown_image(match: re.Match[str]) -> str:
        original = match.group(2)
        wrapped = original.startswith("<") and original.endswith(">")
        source = original[1:-1] if wrapped else original
        embedded = local_image_data_uri(source, notebook_dir)
        replacement = f"<{embedded}>" if wrapped else embedded
        return f"{match.group(1)}{replacement}{match.group(3)}"

    for cell in notebook.cells:
        if cell.cell_type != "markdown":
            continue

        fence_marker = None
        updated_lines = []
        for line in cell.source.splitlines(keepends=True):
            fence = re.match(r"^\s*(`{3,}|~{3,})", line)
            if fence_marker:
                updated_lines.append(line)
                marker = fence.group(1) if fence else ""
                if marker and marker[0] == fence_marker[0] and len(marker) >= len(fence_marker):
                    fence_marker = None
                continue
            if fence:
                fence_marker = fence.group(1)
                updated_lines.append(line)
                continue

            line = HTML_IMAGE_SOURCE.sub(replace_html_image, line)
            line = MARKDOWN_IMAGE_SOURCE.sub(replace_markdown_image, line)
            updated_lines.append(line)

        cell.source = "".join(updated_lines)


def batch_convert(folder: Path, recursive: bool, selectors: list[str] | None = None) -> None:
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


def watch_folder(folder: Path, recursive: bool, interval: float) -> None:
    """Watch for new or changed notebooks and convert them after they settle."""
    output_dir = folder / "PDFs"
    seen_signatures: dict[Path, str] = {}
    pending: dict[Path, tuple[int, float]] = {}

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
                        print(f"[SKIP] Empty notebook (likely open-ended): {path.name}")
                        seen_signatures[path] = signature
                        continue

                    if convert_notebook(path, output_dir):
                        seen_signatures[path] = signature
                except (OSError, PermissionError):
                    # The editor/agent may still be writing the file.
                    continue

            time.sleep(interval)
    except KeyboardInterrupt:
        print("\nStopped watching.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Automatically convert Jupyter .ipynb files to PDFs."
    )
    parser.add_argument(
        "folder",
        nargs="?",
        default=None,
        help="Notebook folder, or a notebook name/number when no folder is given.",
    )
    parser.add_argument(
        "selection",
        nargs="*",
        metavar="NOTEBOOK",
        help="Optional notebook names or lab numbers; separate multiple selections with commas.",
    )
    parser.add_argument(
        "--watch",
        action="store_true",
        help="Keep watching and convert new or updated notebooks automatically.",
    )
    parser.add_argument(
        "--recursive",
        action="store_true",
        help="Also search subfolders.",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=2.0,
        help="Watch-mode scan interval in seconds (default: 2).",
    )
    args = parser.parse_args()

    selectors = parse_selection(args.selection)
    selection_requested = bool(args.selection)

    if args.folder is None:
        folder = Path.cwd()
    else:
        candidate = Path(args.folder).expanduser()
        if candidate.is_dir():
            folder = candidate.resolve()
        elif (
            candidate.suffix.lower() == ".ipynb"
            or "," in args.folder
            or ("/" not in args.folder and "\\" not in args.folder)
        ):
            folder = Path.cwd()
            selectors = parse_selection([args.folder, *args.selection])
            selection_requested = True
        else:
            folder = candidate.resolve()

    if not folder.is_dir():
        print(f"Folder does not exist: {folder}")
        raise SystemExit(2)

    if args.watch:
        if selection_requested:
            parser.error("--watch cannot be combined with notebook selections.")
        watch_folder(folder, args.recursive, max(0.5, args.interval))
    else:
        batch_convert(folder, args.recursive, selectors if selection_requested else None)


if __name__ == "__main__":
    main()
