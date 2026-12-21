"""Command-line interface for notebook_to_pdf."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .browser import BrowserSetupError, install_chromium
from .converter import OverwriteMode, batch_convert
from .file_manager import parse_selection
from .logging_config import configure_logging
from .watcher import watch_folder


def _ensure_dependencies() -> None:
    """Exit with an install hint if required packages are missing."""
    try:
        import nbconvert  # noqa: F401
        import nbformat  # noqa: F401
        import tqdm  # noqa: F401
    except ImportError:
        print(
            "Missing dependencies. Install them with:\n"
            "  python -m pip install notebook-to-pdf\n"
            "Then prepare the PDF renderer with: nb2pdf --install-browser"
        )
        raise SystemExit(1)


DESCRIPTION = (
    "Notebook to PDF converts Jupyter notebooks (.ipynb) into PDF documents. "
    "Saved cell outputs are preserved, local images are embedded, and notebook "
    "code is never executed."
)
EXAMPLES = """\
examples:
  nb2pdf report.ipynb
  nb2pdf notebook.ipynb --output report.pdf
  nb2pdf ./notebooks
  nb2pdf report.ipynb --overwrite
  nb2pdf --install-browser
"""


def _build_parser() -> argparse.ArgumentParser:
    """Build the CLI parser so help text always matches the real arguments."""
    parser = argparse.ArgumentParser(
        prog="nb2pdf",
        usage="nb2pdf [OPTIONS] NOTEBOOK_OR_DIRECTORY",
        description=DESCRIPTION,
        epilog=EXAMPLES,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "folder",
        nargs="?",
        default=None,
        metavar="NOTEBOOK_OR_DIRECTORY",
        help=(
            "Notebook file, folder, name, or lab number. "
            "Defaults to the current folder."
        ),
    )
    parser.add_argument(
        "selection",
        nargs="*",
        metavar="NOTEBOOK",
        help="More notebook names or lab numbers; separate entries with commas.",
    )
    parser.add_argument(
        "--watch",
        action="store_true",
        help="Keep watching and convert new or updated notebooks automatically.",
    )
    parser.add_argument(
        "--recursive",
        action="store_true",
        help="Also search subfolders (default: search only the chosen folder).",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=2.0,
        metavar="SECONDS",
        help="Watch-mode scan interval (default: 2; minimum effective value: 0.5).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        metavar="FILE_OR_DIR",
        help=(
            "PDF file for one notebook, or output directory for a batch "
            "(default: <notebook-folder>/PDFs)."
        ),
    )
    overwrite_group = parser.add_mutually_exclusive_group()
    overwrite_group.add_argument(
        "--overwrite",
        "--force",
        dest="force",
        action="store_true",
        help="Replace existing PDFs without prompting (default: skip up-to-date PDFs).",
    )
    overwrite_group.add_argument(
        "--ask",
        action="store_true",
        help="Ask before replacing an existing PDF.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview non-empty notebooks without creating PDFs or installing Chromium.",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress progress output; errors are still shown.",
    )
    browser_group = parser.add_mutually_exclusive_group()
    browser_group.add_argument(
        "--install-browser",
        action="store_true",
        help="Install Playwright's Chromium now, then exit.",
    )
    browser_group.add_argument(
        "--no-browser-install",
        action="store_true",
        help=(
            "Never install Chromium automatically; show manual instructions instead "
            "(default: install once when needed)."
        ),
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Parse arguments and run conversion or watch mode."""
    arguments = list(sys.argv[1:] if argv is None else argv)
    parser = _build_parser()
    if not arguments:
        parser.print_help()
        return 0

    args = parser.parse_args(arguments)
    _ensure_dependencies()
    configure_logging()

    if args.install_browser:
        try:
            install_chromium(quiet=args.quiet)
        except BrowserSetupError as error:
            print(f"[FAIL] {error}", file=sys.stderr)
            return 1
        return 0

    selectors = parse_selection(args.selection)
    selection_requested = bool(args.selection)

    if args.folder is None:
        folder = Path.cwd()
    else:
        candidate = Path(args.folder).expanduser()
        if candidate.is_dir():
            folder = candidate.resolve()
        elif candidate.is_file() and candidate.suffix.lower() == ".ipynb":
            folder = candidate.parent.resolve()
            selectors = parse_selection([candidate.name, *args.selection])
            selection_requested = True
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
        parser.error(f"folder does not exist: {folder}")

    requested_output = (
        args.output.expanduser().resolve() if args.output is not None else None
    )
    output_file: Path | None = None
    if (
        requested_output is not None
        and requested_output.suffix.lower() == ".pdf"
        and not requested_output.is_dir()
    ):
        if requested_output.parent.exists() and not requested_output.parent.is_dir():
            parser.error(f"output parent is not a directory: {requested_output.parent}")
        output_file = requested_output
        output_dir = folder / "PDFs"
    else:
        output_dir = requested_output or folder / "PDFs"
        if output_dir.exists() and not output_dir.is_dir():
            parser.error(f"output path is not a directory: {output_dir}")

    browser_auto_install = not args.no_browser_install

    overwrite: OverwriteMode
    if args.force:
        overwrite = "force"
    elif args.ask:
        overwrite = "ask"
    else:
        overwrite = "smart"

    if args.watch:
        if selection_requested:
            parser.error("--watch cannot be combined with notebook selections.")
        if args.dry_run:
            parser.error("--dry-run cannot be combined with --watch.")
        watch_folder(
            folder,
            args.recursive,
            max(0.5, args.interval),
            output_dir=output_dir,
            overwrite=overwrite,
            quiet=args.quiet,
            browser_auto_install=browser_auto_install,
        )
        return 0

    return batch_convert(
        folder,
        args.recursive,
        selectors if selection_requested else None,
        output_dir=output_dir,
        output_file=output_file,
        overwrite=overwrite,
        dry_run=args.dry_run,
        quiet=args.quiet,
        browser_auto_install=browser_auto_install,
    )


if __name__ == "__main__":
    raise SystemExit(main())
