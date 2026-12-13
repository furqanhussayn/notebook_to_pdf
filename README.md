# Notebook to PDF

Convert Jupyter notebooks and their saved outputs into clean PDFs without copying code or screenshots by hand.

The converter preserves saved notebook outputs, embeds local images used in Markdown, and writes PDFs to a `PDFs` folder beside the notebooks. It does not execute your lab notebooks.

## Requirements

- Python 3.9 or newer
- Chromium for Playwright

Install the package and browser support:

```powershell
python -m pip install -e ".[dev]"
python -m playwright install chromium
```

Or install dependencies from `requirements.txt`:

```powershell
python -m pip install -r requirements.txt
python -m playwright install chromium
```

## Usage

Convert every notebook in the current folder:

```powershell
python -m notebook_to_pdf
```

Convert only selected notebooks by lab number or filename. Separate selections with commas:

```powershell
python -m notebook_to_pdf 12,13
python -m notebook_to_pdf Lab_12.ipynb,Lab_13.ipynb
```

Convert notebooks from another folder:

```powershell
python -m notebook_to_pdf "C:\path\to\labs"
python -m notebook_to_pdf "C:\path\to\labs" 12,13
```

Search subfolders too:

```powershell
python -m notebook_to_pdf "C:\path\to\labs" --recursive
```

Watch a folder and automatically convert new or changed notebooks:

```powershell
python -m notebook_to_pdf "C:\path\to\labs" --watch
```

Press `Ctrl+C` to stop watch mode.

When a matching PDF already exists, the converter asks whether to replace it. Enter `y` to replace it or `n` to keep the existing PDF.

The legacy script entry point still works after install:

```powershell
python notebook_to_pdf.py
```

## Package layout

```text
src/
  notebook_to_pdf/
    cli.py             # argument parsing and orchestration
    converter.py       # PDF conversion and error reporting
    notebook_utils.py  # empty-notebook checks and file hashing
    image_handler.py   # local image embedding
    file_manager.py    # notebook discovery and selection
    watcher.py         # watch-mode folder monitoring
    exceptions.py      # package exceptions
    logging_config.py  # logging setup
```

## Images and outputs

- Saved code-cell outputs are included as shown; the converter does not run notebook code.
- Local images referenced in Markdown are embedded in the PDF, so image rendering does not depend on the PDF browser finding files on disk.
- Keep local image files next to their notebook and use relative paths, for example:

  ```markdown
  <img src="results/plot.png" width="320" alt="Experiment result">
  ```

- Missing local image files are reported as conversion failures instead of silently disappearing.
- Truly empty notebooks are skipped.

## Demo and tests

`test.ipynb` is a small, runnable example with a saved plot and a local Markdown image. Run it in Jupyter, then convert it with:

```powershell
python -m notebook_to_pdf test.ipynb
```

Run the unit tests with:

```powershell
python -m pytest -v
```

## License

This project is released under the MIT License. See [LICENSE](LICENSE).
