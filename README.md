# Notebook to PDF

[![PyPI version](https://img.shields.io/pypi/v/notebook-to-pdf)](https://pypi.org/project/notebook-to-pdf/)
[![Python versions](https://img.shields.io/pypi/pyversions/notebook-to-pdf)](https://pypi.org/project/notebook-to-pdf/)
[![License](https://img.shields.io/github/license/furqanhussayn/notebook_to_pdf)](LICENSE)

Convert saved Jupyter notebooks (`.ipynb`) into PDFs with one short command.

Saved cell outputs are preserved, local Markdown images are embedded, and notebook code is never executed.

## Features

- Convert one notebook, selected notebooks, or every notebook in a folder.
- Sensible defaults: PDFs go into a `PDFs` folder beside your notebooks.
- Smart overwrite: up-to-date PDFs are skipped; changed notebooks are reconverted.
- Optional recursive search, dry runs, and folder watching.
- Clear progress and error messages.
- Chromium is installed automatically when needed.

## Installation

Python 3.10 or newer is required. CI tests cover Python 3.10 through 3.13.

Install using either package name:

**Recommended: [nb2pdf-cli on PyPI](https://pypi.org/project/nb2pdf-cli/)**

```bash
python -m pip install nb2pdf-cli
```

**Alternative: [notebook-to-pdf on PyPI](https://pypi.org/project/notebook-to-pdf/)**

```bash
python -m pip install notebook-to-pdf
```

Both packages install the same application and provide the `nb2pdf` and `notebook-to-pdf` commands.

The `nb2pdf` PyPI name belongs to a different project, so this project's short installation name is `nb2pdf-cli`. The command you type is still `nb2pdf`.

### Windows users

On Windows, Python may install command-line scripts into a folder that isn't on your system PATH.

You can avoid this entirely by running the application as a Python module:

```powershell
python -m notebook_to_pdf --help
```

This works without configuring PATH.

If you prefer the shorter `nb2pdf` command, make sure Python's Scripts directory is added to your PATH.

## Quick start

Convert a single notebook:

```bash
python -m notebook_to_pdf example.ipynb
```

Convert every notebook in the current folder:

```bash
python -m notebook_to_pdf .
```

Your PDFs will be saved in a `PDFs` folder beside the notebooks.

If a PDF is already up to date, it is skipped. If its notebook has changed, it is converted again.

You can also use the shorter command if it is available on your PATH:

```bash
nb2pdf example.ipynb
nb2pdf .
```

Running the command without a path displays the help screen.

## Basic usage

Convert a folder, including nested folders:

```bash
python -m notebook_to_pdf ./notebooks --recursive
```

Choose an exact PDF filename:

```bash
python -m notebook_to_pdf report.ipynb --output report.pdf --overwrite
```

Choose a different output directory:

```bash
python -m notebook_to_pdf ./notebooks --output ./exports
```

Select notebooks by name or number:

```bash
python -m notebook_to_pdf ./notebooks Lab_12.ipynb,Lab_13.ipynb
python -m notebook_to_pdf ./notebooks 12,13
```

Preview a batch without creating PDFs:

```bash
python -m notebook_to_pdf ./notebooks --dry-run
```

Watch a folder for changes:

```bash
python -m notebook_to_pdf ./notebooks --watch --interval 2
```

Press `Ctrl+C` to stop watching.

Use `--quiet` to suppress progress messages. Errors remain visible.

## Overwrite behavior

By default, a small `PDFs/<name>.pdf.sha256` sidecar records the notebook hash.

Later runs skip a PDF when its recorded hash still matches the notebook.

Available options:

- `--overwrite` or `--force`: Replace existing PDFs without asking.
- `--ask`: Confirm each replacement interactively.

Existing files are never replaced by accident.

## Browser setup

The first real conversion checks for Playwright's Chromium browser.

If Chromium is missing, Notebook to PDF displays a short message and installs it into Playwright's normal browser cache.

Later conversions reuse the installed browser without downloading it again.

You normally do not need to install Playwright or Chromium yourself.

For manual control:

```bash
python -m notebook_to_pdf --install-browser
```

Disable automatic browser installation for a conversion:

```bash
python -m notebook_to_pdf my_notebook.ipynb --no-browser-install
```

If automatic setup is disabled and Chromium is missing, the application displays a recovery message explaining how to install it.

## Images and notebook contents

Saved code-cell outputs, including plots and images, are preserved.

Local images referenced in Markdown must exist relative to the notebook file.

For example:

```markdown
![Experiment result](results/plot.png)
```

Missing local images are reported as conversion failures.

Remote image URLs are left unchanged and may require network access during rendering.

**Important:** Notebook to PDF converts saved notebook content. It does not execute notebook code. Run your cells in Jupyter and save the notebook before converting if you need updated outputs.

## Troubleshooting

### `nb2pdf` is not recognized on Windows

Python may have installed the command-line executable in a Scripts directory that isn't on PATH.

Use the module command instead:

```powershell
python -m notebook_to_pdf .
```

To find your Python Scripts directory:

```powershell
python -c "import sysconfig; print(sysconfig.get_path('scripts'))"
```

You can add that directory to your Windows User PATH if you want to use `nb2pdf` directly.

### Chromium is missing

Run:

```bash
python -m notebook_to_pdf --install-browser
```

Alternatively, rerun your conversion without `--no-browser-install`.

### A PDF is not replaced

Use `--overwrite` or `--force`, or answer `y` when prompted.

### A local image is missing

Check that the image exists at the path specified relative to the notebook's directory.

### A notebook is reported as corrupted

Try opening and saving it again in Jupyter.

### Some content is absent

Make sure the relevant notebook cells have been executed and their outputs saved before conversion.

## Development and tests

Clone the repository and install development dependencies:

```bash
python -m pip install -e ".[dev]"
```

Run the test suite:

```bash
python -m pytest
```

Build the main package:

```bash
python -m build --sdist --wheel
```

Build the compatibility package:

```bash
python -m build --sdist --wheel compat/nb2pdf-cli --outdir dist
```

## Community extensions

**Notebook to PDF V2** is an independently developed extension that builds on the original project with a Streamlit web interface, multiple uploads, public notebook URLs, and batch downloads.

- [View V2 Project](https://github.com/RoshaanK20/Notebook-to-PDF-v2)
- [Live Demo](https://notebook-to-pdf-v2.streamlit.app/)

## License

Released under the MIT License. See [LICENSE](LICENSE).
