# Notebook to PDF

Convert Jupyter notebooks and their saved outputs into clean PDFs without copying code or screenshots by hand.

The converter preserves saved notebook outputs, embeds local images used in Markdown, and writes PDFs to a `PDFs` folder beside the notebooks. It does not execute your lab notebooks.

## Requirements

- Python 3.10 or newer
- Chromium for Playwright

Install the dependencies:

```powershell
python -m pip install -r requirements.txt
python -m playwright install chromium
```

## Usage

Open a terminal in the folder containing `notebook_to_pdf.py`.

Convert every notebook in the current folder:

```powershell
python notebook_to_pdf.py
```

Convert only selected notebooks by lab number or filename. Separate selections with commas:

```powershell
python notebook_to_pdf.py 12,13
python notebook_to_pdf.py Lab_12.ipynb,Lab_13.ipynb
```

Convert notebooks from another folder:

```powershell
python notebook_to_pdf.py "C:\path\to\labs"
python notebook_to_pdf.py "C:\path\to\labs" 12,13
```

Search subfolders too:

```powershell
python notebook_to_pdf.py "C:\path\to\labs" --recursive
```

Watch a folder and automatically convert new or changed notebooks:

```powershell
python notebook_to_pdf.py "C:\path\to\labs" --watch
```

Press `Ctrl+C` to stop watch mode.

When a matching PDF already exists, the converter asks whether to replace it. Enter `y` to replace it or `n` to keep the existing PDF.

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
python notebook_to_pdf.py test.ipynb
```

Run the converter's unit tests with:

```powershell
python -m unittest discover -s tests -v
```

## License

This project is released under the MIT License. See [LICENSE](LICENSE).
