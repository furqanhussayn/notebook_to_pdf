"""Tests for PDF conversion helpers and error reporting."""

from pathlib import Path
import base64
from unittest.mock import patch

import nbformat
from nbformat.reader import NotJSONError

from notebook_to_pdf import converter
from notebook_to_pdf.converter import (
    ConversionOutcome,
    classify_conversion_error,
    convert_notebook,
    format_conversion_failure,
)
from notebook_to_pdf.notebook_utils import file_signature, pdf_signature_path, write_stored_signature


def _write_notebook(path: Path, text: str = "A sample notebook") -> None:
    path.write_text(
        nbformat.writes(
            nbformat.v4.new_notebook(cells=[nbformat.v4.new_markdown_cell(text)])
        ),
        encoding="utf-8",
    )


class FakeExporter:
    exclude_input_prompt = False
    exclude_output_prompt = False

    def __init__(self, body: bytes = b"%PDF-fake"):
        self.body = body

    def from_notebook_node(self, notebook, resources):
        return self.body, resources


def test_missing_image_is_identified():
    error = FileNotFoundError("Local notebook image not found: /tmp/missing.png")
    category, detail, hint = classify_conversion_error(error)

    assert category == "Missing image"
    assert "missing.png" in detail
    assert "image path" in hint.lower()


def test_corrupted_notebook_is_identified():
    error = NotJSONError("Notebook does not appear to be JSON: '{bad'")
    category, detail, hint = classify_conversion_error(error)

    assert category == "Corrupted notebook"
    assert "JSON" in detail
    assert hint


def test_missing_chromium_is_identified():
    error = RuntimeError(
        "No suitable chromium executable found on the system. "
        "Please use '--allow-chromium-download' to allow downloading one,"
        "or install it using `playwright install chromium`."
    )
    category, detail, hint = classify_conversion_error(error)

    assert category == "Missing Chromium"
    assert "chromium" in detail.lower()
    assert "playwright install chromium" in hint


def test_pdf_rendering_failure_is_identified():
    error = TimeoutError("page.goto: Timeout 30000ms exceeded.")
    category, detail, hint = classify_conversion_error(error)

    assert category == "PDF rendering failed"
    assert "Timeout" in detail
    assert hint


def test_format_conversion_failure_includes_category_and_hint():
    report = format_conversion_failure(
        Path("demo.ipynb"),
        FileNotFoundError("Local notebook image not found: plots/a.png"),
    )

    assert "[FAIL] demo.ipynb: Missing image" in report
    assert "plots/a.png" in report
    assert "Hint:" in report


def test_answer_no_preserves_existing_pdf(tmp_path: Path):
    notebook_path = tmp_path / "demo.ipynb"
    _write_notebook(notebook_path)
    output_dir = tmp_path / "PDFs"
    output_dir.mkdir()
    pdf_path = output_dir / "demo.pdf"
    pdf_path.write_bytes(b"original PDF")

    with patch("builtins.input", return_value="n"):
        result = convert_notebook(notebook_path, output_dir, overwrite="ask")

    assert result is ConversionOutcome.SKIPPED_KEEP_EXISTING
    assert pdf_path.read_bytes() == b"original PDF"


def test_answer_yes_replaces_existing_pdf(tmp_path: Path):
    notebook_path = tmp_path / "demo.ipynb"
    _write_notebook(notebook_path)
    output_dir = tmp_path / "PDFs"
    output_dir.mkdir()
    pdf_path = output_dir / "demo.pdf"
    pdf_path.write_bytes(b"original PDF")

    with (
        patch("builtins.input", return_value="y"),
        patch.object(converter, "WebPDFExporter", lambda: FakeExporter(b"replacement PDF")),
    ):
        result = convert_notebook(notebook_path, output_dir, overwrite="ask")

    assert result is ConversionOutcome.CONVERTED
    assert pdf_path.read_bytes() == b"replacement PDF"
<<<<<<< HEAD


def test_batch_converts_nested_notebooks_to_custom_path_with_spaces(
    tmp_path: Path,
):
    notebook_path = tmp_path / "nested folder" / "demo.ipynb"
    notebook_path.parent.mkdir()
    notebook_path.write_text(
        nbformat.writes(
            nbformat.v4.new_notebook(
                cells=[nbformat.v4.new_markdown_cell("A sample notebook")]
            )
        ),
        encoding="utf-8",
    )
    output_dir = tmp_path / "PDF exports"

    class FakeExporter:
        exclude_input_prompt = False
        exclude_output_prompt = False

        def from_notebook_node(self, notebook, resources):
            return b"generated PDF", resources

    with patch.object(converter, "WebPDFExporter", FakeExporter):
        status = converter.batch_convert(
            tmp_path,
            recursive=True,
            output_dir=output_dir,
            overwrite=True,
        )

    assert status == 0
    assert (output_dir / "demo.pdf").read_bytes() == b"generated PDF"


def test_conversion_preserves_tables_unicode_and_saved_plot_outputs(
    tmp_path: Path,
):
    plot = base64.b64encode(b"saved plot image").decode("ascii")
    notebook_path = tmp_path / "content.ipynb"
    notebook = nbformat.v4.new_notebook(
        cells=[
            nbformat.v4.new_markdown_cell(
                "# Café\n\n| A | B |\n| - | - |\n| 1 | два |"
            ),
            nbformat.v4.new_code_cell(
                "print('你好')",
                outputs=[
                    nbformat.v4.new_output(
                        "display_data",
                        data={"image/png": plot, "text/plain": "plot"},
                        metadata={},
                    )
                ],
            ),
        ]
    )
    notebook_path.write_text(nbformat.writes(notebook), encoding="utf-8")
    observed = {}

    class FakeExporter:
        exclude_input_prompt = False
        exclude_output_prompt = False

        def from_notebook_node(self, received_notebook, resources):
            observed["notebook"] = received_notebook
            return b"generated PDF", resources

    with patch.object(converter, "WebPDFExporter", FakeExporter):
        result = convert_notebook(notebook_path, tmp_path / "output")

    assert result is True
    converted_notebook = observed["notebook"]
    assert "| A | B |" in converted_notebook.cells[0].source
    assert "Café" in converted_notebook.cells[0].source
    assert converted_notebook.cells[1].outputs[0].data["image/png"] == plot


def test_missing_image_causes_batch_failure(tmp_path: Path, capsys):
    notebook_path = tmp_path / "broken-image.ipynb"
    notebook_path.write_text(
        nbformat.writes(
            nbformat.v4.new_notebook(
                cells=[nbformat.v4.new_markdown_cell("![missing](missing.png)")]
            )
        ),
        encoding="utf-8",
    )

    status = converter.batch_convert(tmp_path, recursive=False)

    assert status == 1
    assert "Missing image" in capsys.readouterr().err


def test_empty_and_large_notebooks_are_handled_without_browser(tmp_path: Path):
    empty_path = tmp_path / "empty.ipynb"
    empty_path.write_text(
        nbformat.writes(nbformat.v4.new_notebook()),
        encoding="utf-8",
    )
    large_path = tmp_path / "large.ipynb"
    large_notebook = nbformat.v4.new_notebook(
        cells=[
            nbformat.v4.new_code_cell(f"value_{index} = {index}")
            for index in range(250)
        ]
    )
    large_path.write_text(nbformat.writes(large_notebook), encoding="utf-8")
    seen_cell_counts = []

    class FakeExporter:
        exclude_input_prompt = False
        exclude_output_prompt = False

        def from_notebook_node(self, notebook, resources):
            seen_cell_counts.append(len(notebook.cells))
            return b"generated PDF", resources

    with patch.object(converter, "WebPDFExporter", FakeExporter):
        status = converter.batch_convert(
            tmp_path,
            recursive=False,
            overwrite=True,
            quiet=True,
        )

    assert status == 0
    assert seen_cell_counts == [250]
    assert not (tmp_path / "PDFs" / "empty.pdf").exists()
    assert (tmp_path / "PDFs" / "large.pdf").exists()


def test_invalid_notebook_returns_failure_status(tmp_path: Path, capsys):
    (tmp_path / "invalid.ipynb").write_text("{not valid json", encoding="utf-8")

    status = converter.batch_convert(tmp_path, recursive=False, quiet=True)

    assert status == 1
    assert "Corrupted notebook" in capsys.readouterr().err
=======
    assert pdf_signature_path(pdf_path).is_file()


def test_smart_overwrite_skips_up_to_date_pdf(tmp_path: Path):
    notebook_path = tmp_path / "demo.ipynb"
    _write_notebook(notebook_path, "unchanged")
    output_dir = tmp_path / "PDFs"
    output_dir.mkdir()
    pdf_path = output_dir / "demo.pdf"
    pdf_path.write_bytes(b"existing PDF")
    write_stored_signature(pdf_path, file_signature(notebook_path))

    with patch.object(converter, "WebPDFExporter") as exporter_cls:
        result = convert_notebook(notebook_path, output_dir, overwrite="smart")

    assert result is ConversionOutcome.SKIPPED_UP_TO_DATE
    assert pdf_path.read_bytes() == b"existing PDF"
    exporter_cls.assert_not_called()


def test_smart_overwrite_reconverts_when_notebook_changes(tmp_path: Path):
    notebook_path = tmp_path / "demo.ipynb"
    _write_notebook(notebook_path, "old content")
    output_dir = tmp_path / "PDFs"
    output_dir.mkdir()
    pdf_path = output_dir / "demo.pdf"
    pdf_path.write_bytes(b"stale PDF")
    write_stored_signature(pdf_path, "outdated-signature")

    _write_notebook(notebook_path, "new content")

    with patch.object(converter, "WebPDFExporter", lambda: FakeExporter(b"fresh PDF")):
        result = convert_notebook(notebook_path, output_dir, overwrite="smart")

    assert result is ConversionOutcome.CONVERTED
    assert pdf_path.read_bytes() == b"fresh PDF"
    assert pdf_signature_path(pdf_path).read_text(encoding="utf-8").strip() == file_signature(
        notebook_path
    )


def test_force_overwrite_reconverts_even_when_up_to_date(tmp_path: Path):
    notebook_path = tmp_path / "demo.ipynb"
    _write_notebook(notebook_path)
    output_dir = tmp_path / "PDFs"
    output_dir.mkdir()
    pdf_path = output_dir / "demo.pdf"
    pdf_path.write_bytes(b"existing PDF")
    write_stored_signature(pdf_path, file_signature(notebook_path))

    with patch.object(converter, "WebPDFExporter", lambda: FakeExporter(b"forced PDF")):
        result = convert_notebook(notebook_path, output_dir, overwrite="force")

    assert result is ConversionOutcome.CONVERTED
    assert pdf_path.read_bytes() == b"forced PDF"


def test_batch_convert_shows_progress_and_completion(tmp_path: Path, capsys):
    for index in range(3):
        _write_notebook(tmp_path / f"Lab_{index:02d}.ipynb", f"Notebook {index}")

    with patch.object(converter, "WebPDFExporter", lambda: FakeExporter()):
        converter.batch_convert(tmp_path, recursive=False)

    output = capsys.readouterr().out
    assert "Found 3 notebook(s)." in output
    assert "Completed: 3/3" in output
    assert "Finished: 3 converted, 0 up to date, 0 empty notebook(s) skipped." in output


def test_batch_convert_reports_up_to_date_skips(tmp_path: Path, capsys):
    notebook_path = tmp_path / "Lab_01.ipynb"
    _write_notebook(notebook_path)
    output_dir = tmp_path / "PDFs"
    output_dir.mkdir()
    pdf_path = output_dir / "Lab_01.pdf"
    pdf_path.write_bytes(b"existing")
    write_stored_signature(pdf_path, file_signature(notebook_path))

    with patch.object(converter, "WebPDFExporter") as exporter_cls:
        converter.batch_convert(tmp_path, recursive=False, overwrite="smart")

    output = capsys.readouterr().out
    assert "Finished: 0 converted, 1 up to date, 0 empty notebook(s) skipped." in output
    exporter_cls.assert_not_called()
>>>>>>> 5d995f692e5620627e5790a8efae6e2944ed1df7
