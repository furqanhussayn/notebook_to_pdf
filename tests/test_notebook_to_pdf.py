import base64
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import nbformat

import notebook_to_pdf as converter


class NotebookSelectionTests(unittest.TestCase):
    def setUp(self):
        self.notebooks = [
            Path("Lab_01.ipynb"),
            Path("Lab_12.ipynb"),
            Path("Lab_13.ipynb"),
        ]

    def test_selects_lab_numbers_and_filenames_without_duplicates(self):
        selected = converter.select_notebooks(
            self.notebooks,
            ["12", "Lab_13.ipynb", "13"],
        )

        self.assertEqual(selected, [Path("Lab_12.ipynb"), Path("Lab_13.ipynb")])

    def test_splits_comma_separated_arguments(self):
        self.assertEqual(
            converter.parse_selection(["12, 13", "Lab_01.ipynb"]),
            ["12", "13", "Lab_01.ipynb"],
        )


class MarkdownImageTests(unittest.TestCase):
    def test_embeds_html_and_markdown_images_but_skips_fenced_code(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            image = folder / "tiny.png"
            image.write_bytes(b"sample image")
            notebook_path = folder / "demo.ipynb"
            notebook = nbformat.v4.new_notebook(
                cells=[
                    nbformat.v4.new_markdown_cell(
                        '<img src="tiny.png" width="10">\n'
                        "![plot](tiny.png)\n"
                        "```html\n<img src=\"missing.png\">\n```\n"
                        "![remote](https://example.invalid/plot.png)"
                    )
                ]
            )

            converter.inline_local_images(notebook, notebook_path)
            source = notebook.cells[0].source

            self.assertEqual(source.count("data:image/png;base64,"), 2)
            self.assertIn(base64.b64encode(b"sample image").decode("ascii"), source)
            self.assertIn('<img src="missing.png">', source)
            self.assertIn("https://example.invalid/plot.png", source)

    def test_missing_local_image_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            notebook = nbformat.v4.new_notebook(
                cells=[nbformat.v4.new_markdown_cell("![missing](missing.png)")]
            )

            with self.assertRaises(FileNotFoundError):
                converter.inline_local_images(notebook, folder / "demo.ipynb")


class ExistingPdfTests(unittest.TestCase):
    def test_answer_no_preserves_existing_pdf(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            notebook_path = folder / "demo.ipynb"
            notebook_path.write_text(
                nbformat.writes(
                    nbformat.v4.new_notebook(
                        cells=[nbformat.v4.new_markdown_cell("A sample notebook")]
                    )
                ),
                encoding="utf-8",
            )
            output_dir = folder / "PDFs"
            output_dir.mkdir()
            pdf_path = output_dir / "demo.pdf"
            pdf_path.write_bytes(b"original PDF")

            with patch("builtins.input", return_value="n"):
                result = converter.convert_notebook(notebook_path, output_dir)

            self.assertFalse(result)
            self.assertEqual(pdf_path.read_bytes(), b"original PDF")

    def test_answer_yes_replaces_existing_pdf(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            notebook_path = folder / "demo.ipynb"
            notebook_path.write_text(
                nbformat.writes(
                    nbformat.v4.new_notebook(
                        cells=[nbformat.v4.new_markdown_cell("A sample notebook")]
                    )
                ),
                encoding="utf-8",
            )
            output_dir = folder / "PDFs"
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
                result = converter.convert_notebook(notebook_path, output_dir)

            self.assertTrue(result)
            self.assertEqual(pdf_path.read_bytes(), b"replacement PDF")


if __name__ == "__main__":
    unittest.main()
