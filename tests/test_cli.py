"""Tests for the installed command-line interface."""

from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

import nbformat
import pytest

from notebook_to_pdf import cli, converter


def _write_notebook(path: Path) -> None:
    path.write_text(
        nbformat.writes(
            nbformat.v4.new_notebook(
                cells=[nbformat.v4.new_markdown_cell("A sample notebook")]
            )
        ),
        encoding="utf-8",
    )


def test_dry_run_shows_custom_output_without_creating_pdfs(
    tmp_path: Path, capsys
):
    source = tmp_path / "source folder"
    source.mkdir()
    _write_notebook(source / "demo.ipynb")
    output = tmp_path / "PDF exports"

    status = cli.main([str(source), "--output", str(output), "--dry-run"])

    assert status == 0
    assert "demo.ipynb" in capsys.readouterr().out
    assert not output.exists()


def test_overwrite_flag_replaces_existing_pdf_without_prompting(
    tmp_path: Path, capsys
):
    source = tmp_path / "notebooks"
    source.mkdir()
    _write_notebook(source / "demo.ipynb")
    output = tmp_path / "PDFs"
    output.mkdir()
    (output / "demo.pdf").write_bytes(b"old PDF")

    class FakeExporter:
        exclude_input_prompt = False
        exclude_output_prompt = False

        def from_notebook_node(self, notebook, resources):
            return b"new PDF", resources

    with (
        patch.object(converter, "WebPDFExporter", FakeExporter),
        patch("builtins.input", side_effect=AssertionError("unexpected prompt")),
    ):
        status = cli.main(
            [
                str(source),
                "--output",
                str(output),
                "--overwrite",
                "--quiet",
            ]
        )

    assert status == 0
    assert (output / "demo.pdf").read_bytes() == b"new PDF"
    assert capsys.readouterr().out == ""


def test_invalid_folder_has_usage_error_code(tmp_path: Path):
    with pytest.raises(SystemExit) as error:
        cli.main([str(tmp_path / "does not exist")])

    assert error.value.code == 2


def test_unmatched_selection_returns_failure_status(tmp_path: Path, capsys):
    source = tmp_path / "notebooks"
    source.mkdir()

    status = cli.main([str(source), "missing.ipynb", "--quiet"])

    assert status == 1
    assert "No notebook matches" in capsys.readouterr().err


def test_module_entry_point_displays_help_from_source_tree():
    repository_root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, "-m", "notebook_to_pdf", "--help"],
        cwd=repository_root,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0
    assert "--dry-run" in result.stdout
