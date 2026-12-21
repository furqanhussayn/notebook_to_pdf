# Notebook to PDF

Convert saved Jupyter notebooks (`.ipynb`) to PDFs with one short command. Saved
cell outputs are preserved, local Markdown images are embedded, and notebook code
is never executed.

## Features

- Convert one notebook, selected notebooks, or every notebook in a folder.
- Sensible defaults: PDFs go into a `PDFs` folder beside your notebooks.
- Smart overwrite: up-to-date PDFs are skipped; changed notebooks are reconverted.
- Optional recursive search, dry runs, and folder watching.
- Clear progress and error messages; Chromium is installed automatically when needed.

## Installation

Python 3.10 or newer is required; CI covers Python 3.10 through 3.13.

```bash
pip install nb2pdf-cli
```

**OR** the full-name installation works too and installs the same application:

```bash
pip install notebook-to-pdf
```

Both installations provide the same `nb2pdf` and `notebook-to-pdf` commands.
The `nb2pdf` PyPI name belongs to a different project, so the short alias here is
`nb2pdf-cli`; the command you type is still `nb2pdf`.

Chromium is installed automatically on the first real conversion. You normally do
not need to install Playwright or Chromium yourself.

## Basic usage

Convert a single notebook:

```bash
nb2pdf example.ipynb
```

This writes `PDFs/example.pdf` next to the notebook. If that PDF is already
up to date, it is skipped. If the notebook changed, it is converted again.

Convert every notebook in the current folder:

```bash
nb2pdf .
```

Running `nb2pdf` without a path prints the help screen instead of converting.

Convert a folder, including nested folders:

```bash
nb2pdf ./notebooks --recursive
```

## Advanced usage

Choose an exact PDF filename:

```bash
nb2pdf report.ipynb --output report.pdf --overwrite
```

Choose a different output directory:

```bash
nb2pdf ./notebooks --output ./exports
```

Select notebooks by name or number (comma-separated selections are supported):

```bash
nb2pdf ./notebooks Lab_12.ipynb,Lab_13.ipynb
nb2pdf ./notebooks 12,13
```

Preview a batch without creating PDFs:

```bash
nb2pdf ./notebooks --dry-run
```

Watch a folder for changes:

```bash
nb2pdf ./notebooks --watch --interval 2
```

Press `Ctrl+C` to stop watching. Use `--quiet` to suppress progress messages;
errors remain visible.

The long command is an exact alternative:

```bash
notebook-to-pdf my_notebook.ipynb
```

`python -m notebook_to_pdf` also works.

## Overwrite behavior

By default, a small `PDFs/<name>.pdf.sha256` sidecar records the notebook hash.
Later runs skip a PDF when the hash still matches. Use:

- `--overwrite` (or `--force`) to replace PDFs without asking.
- `--ask` to confirm each replacement interactively.

Existing files are never replaced by accident.

## Browser setup

The first conversion checks for Playwright's Chromium browser. If it is missing,
`nb2pdf` displays a short message and installs it once into Playwright's normal
browser cache. Later conversions reuse it without another download.

For manual control:

```bash
nb2pdf --install-browser
nb2pdf my_notebook.ipynb --no-browser-install
```

If automatic setup is disabled and Chromium is missing, `nb2pdf` prints a clear
recovery message. Run `nb2pdf --install-browser`, or rerun the conversion without
`--no-browser-install`.

## Images and notebook contents

Saved code-cell outputs, including plots and images, are kept as saved. Local
images referenced in Markdown must exist relative to the notebook file:

```markdown
![Experiment result](results/plot.png)
```

Missing local images are reported as conversion failures. Remote image URLs are
left unchanged and may require network access during rendering.

## Troubleshooting

- **Chromium is missing:** rerun without `--no-browser-install`, or run
  `nb2pdf --install-browser`.
- **A PDF is not replaced:** use `--overwrite`, or answer `y` when prompted.
- **A local image is missing:** check its path relative to the notebook folder.
- **A notebook is reported as corrupted:** open and save it again in Jupyter.
- **Some content is absent:** run the cells in Jupyter and save before converting.

## Development and tests

```bash
python -m pip install -e ".[dev]"
python -m pytest
python -m build --sdist --wheel
python -m build --sdist --wheel compat/nb2pdf-cli --outdir dist
```

## Community extensions

**Notebook to PDF V2** is an independently developed extension with a Streamlit
web interface, multiple uploads, public notebook URLs, and batch downloads.

[View V2 Project](https://github.com/RoshaanK20/Notebook-to-PDF-v2) |
[Live Demo](https://notebook-to-pdf-v2.streamlit.app/)

## License

Released under the MIT License. See [LICENSE](LICENSE).
