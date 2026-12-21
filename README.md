# Notebook to PDF

Notebook to PDF converts saved Jupyter notebooks (`.ipynb`) into PDFs. It includes saved cell outputs, embeds local images used in Markdown, and does not execute notebook code.

## Features

- Convert one notebook, selected notebooks, or every notebook in a folder.
- Optionally include nested folders or watch a folder for changes.
- Write PDFs to a chosen directory; preview a batch without converting.
- Preserve existing PDFs unless replacement is confirmed or `--overwrite` is used.
- Embed local Markdown images so PDF rendering does not rely on external file paths.
- Skip empty notebooks and report invalid notebooks or rendering failures.

## Installation

Python 3.10 or newer is required.

```console
python -m pip install notebook-to-pdf
python -m playwright install chromium
```

The package uses `nbconvert`'s WebPDF exporter. Chromium is required for PDF rendering; install it once with the Playwright command above.

## Usage

Convert every notebook in the current folder. PDFs are written to `PDFs` beside the notebooks:

```console
notebook-to-pdf
```

Convert notebooks from another folder, including nested folders:

```console
notebook-to-pdf ./notebooks --recursive
```

Select notebooks by filename or number (comma-separated selections are supported):

```console
notebook-to-pdf ./notebooks Lab_12.ipynb,Lab_13.ipynb
notebook-to-pdf ./notebooks 12,13
```

Choose an output directory, replace existing PDFs without prompting, or preview a batch:

```console
notebook-to-pdf ./notebooks --output ./exports
notebook-to-pdf ./notebooks --output ./exports --overwrite
notebook-to-pdf ./notebooks --recursive --dry-run
```

Use `--quiet` to suppress progress output while keeping errors visible. Watch mode remains available:

```console
notebook-to-pdf ./notebooks --watch --interval 2
```

Press `Ctrl+C` to stop watching.

<<<<<<< HEAD
## CLI reference
=======
The legacy script entry point still works after install:

```powershell
python notebook_to_pdf.py
```

### Smart overwrite

By default, the converter skips PDFs that are already up to date and only reconverts notebooks that changed. It stores a small sidecar hash next to each PDF (for example `Lab_12.pdf.sha256`) so later runs can compare notebook contents.

```powershell
python -m notebook_to_pdf                 # smart overwrite (default)
python -m notebook_to_pdf --force         # always reconvert
python -m notebook_to_pdf --ask           # prompt y/n before replacing an existing PDF
```

### Progress and status

Batch conversion shows a progress bar (`Converting: n/total`) and ends with a summary such as:

```text
Completed: 50/50
Finished: 12 converted, 35 up to date, 3 empty notebook(s) skipped.
```

Per-notebook lines still print as `[OK]`, `[SKIP]`, or `[FAIL]`.

### Error reporting

Failed conversions are grouped into clearer categories with a short hint when possible:

- Missing image
- Corrupted notebook
- Missing Chromium
- PDF rendering failed

## Package layout
>>>>>>> 5d995f692e5620627e5790a8efae6e2944ed1df7

```text
notebook-to-pdf [FOLDER] [NOTEBOOK ...]
                [--recursive] [--watch] [--interval SECONDS]
                [--output DIR] [--overwrite] [--dry-run] [--quiet]
```

- `FOLDER`: notebook directory; defaults to the current directory. If omitted as a directory, a first positional filename or number is treated as a selection.
- `NOTEBOOK`: optional filename(s) or notebook number(s); separate selections with commas.
- `--recursive`: search nested folders.
- `--output DIR`: output directory; defaults to `<notebook-folder>/PDFs`.
- `--overwrite`: replace an existing PDF without asking.
- `--dry-run`: list non-empty notebooks that would be converted without creating PDFs.
- `--quiet`: suppress progress messages; errors remain visible.
- `--watch`: monitor for new or changed notebooks.
- `--interval SECONDS`: watch scan interval (default: 2 seconds; minimum effective interval: 0.5 seconds).

The command returns a nonzero exit status for an invalid input folder, failed conversions, or unmatched/ambiguous selections. Empty folders and empty notebooks are not conversion errors.

## Images and notebook contents

Saved code-cell outputs (including plots and images) are kept as saved; notebooks are never executed. Local images referenced in Markdown must exist relative to the notebook file. For example:

```markdown
![Experiment result](results/plot.png)
```

Missing local images are reported as conversion failures. Remote image URLs are left unchanged and may require network access during rendering.

## Troubleshooting

- **Chromium is missing:** run `python -m playwright install chromium`.
- **A PDF is not replaced:** use `--overwrite`, or answer `y` when prompted.
- **A local image is missing:** check its Markdown path relative to the notebook's directory.
- **A notebook is reported as corrupted:** open and save it again with Jupyter, then retry.
- **Some content is absent:** conversion includes saved outputs only; run cells in Jupyter and save the notebook before converting.

## Development and tests

Clone the repository, then install the project and development dependencies:

```console
python -m pip install -e ".[dev]"
python -m pytest
python -m build
```

<<<<<<< HEAD
Tests use temporary notebooks and do not require personal notebook files or a local Chromium browser.

## Contributing

Bug reports and focused pull requests are welcome. Please include a test for behavior changes and run `python -m pytest` before submitting a pull request.
=======
## Community Extensions

**Notebook to PDF V2**: An independently developed extension of this project that introduces a Streamlit web interface, support for multiple notebook uploads, public notebook URLs, Google Colab URLs, and batch PDF downloads.

The V2 project builds upon the original command-line implementation. All credit for these additional features and the web application goes to its developer.

[View V2 Project](https://github.com/RoshaanK20/Notebook-to-PDF-v2) | [Live Demo](https://notebook-to-pdf-v2.streamlit.app/)
>>>>>>> 5d995f692e5620627e5790a8efae6e2944ed1df7

## License

Released under the MIT License. See [LICENSE](LICENSE).
