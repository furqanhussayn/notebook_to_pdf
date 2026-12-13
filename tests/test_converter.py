"""Tests for PDF conversion helpers and error reporting."""

from pathlib import Path
from unittest.mock import patch

import nbformat
from nbformat.reader import NotJSONError

from notebook_to_pdf import converter
from notebook_to_pdf.converter import (
    classify_conversion_error,
    convert_notebook,
    format_conversion_failure,
)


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
    notebook_path.write_text(
        nbformat.writes(
            nbformat.v4.new_notebook(
                cells=[nbformat.v4.new_markdown_cell("A sample notebook")]
            )
        ),
        encoding="utf-8",
    )
    output_dir = tmp_path / "PDFs"
    output_dir.mkdir()
    pdf_path = output_dir / "demo.pdf"
    pdf_path.write_bytes(b"original PDF")

    with patch("builtins.input", return_value="n"):
        result = convert_notebook(notebook_path, output_dir)

    assert result is False
    assert pdf_path.read_bytes() == b"original PDF"


def test_answer_yes_replaces_existing_pdf(tmp_path: Path):
    notebook_path = tmp_path / "demo.ipynb"
    notebook_path.write_text(
        nbformat.writes(
            nbformat.v4.new_notebook(
                cells=[nbformat.v4.new_markdown_cell("A sample notebook")]
            )
        ),
        encoding="utf-8",
    )
    output_dir = tmp_path / "PDFs"
    output_dir.mkdir()
    pdf_path = output_dir / "demo.pdf"
    pdf_path.write_bytes(b"original PDF")

    class FakeExporter:
        exclude_input_prompt = False
        exclude_output_prompt = False

        def from_notebook_node(self, notebook, resources):
            return b"replacement PDF", resources

    with (
        patch("builtins.input", return_value="y"),
        patch.object(converter, "WebPDFExporter", FakeExporter),
    ):
        result = convert_notebook(notebook_path, output_dir)

    assert result is True
    assert pdf_path.read_bytes() == b"replacement PDF"
