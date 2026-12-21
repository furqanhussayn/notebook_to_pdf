"""Tests for the installed command-line interface."""

from pathlib import Path
import shutil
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


HELP_OPTIONS = (
    "-h, --help",
    "--watch",
    "--recursive",
    "--interval",
    "--output",
    "--overwrite",
    "--force",
    "--ask",
    "--dry-run",
    "--quiet",
    "--install-browser",
    "--no-browser-install",
)
HELP_EXAMPLES = (
    "nb2pdf report.ipynb",
    "nb2pdf notebook.ipynb --output report.pdf",
    "nb2pdf ./notebooks",
    "nb2pdf report.ipynb --overwrite",
    "nb2pdf --install-browser",
)


def _assert_complete_help(text: str) -> None:
    assert "Notebook to PDF converts Jupyter notebooks" in text
    assert "PDF documents" in text
    assert "usage: nb2pdf [OPTIONS] NOTEBOOK_OR_DIRECTORY" in text
    assert "examples:" in text
    for example in HELP_EXAMPLES:
        assert example in text
    for option in HELP_OPTIONS:
        assert option in text


@pytest.mark.parametrize("help_flag", ["--help", "-h"])
def test_help_flags_show_complete_help_without_side_effects(
    help_flag: str, capsys
):
    with (
        patch.object(cli, "batch_convert") as batch,
        patch.object(cli, "install_chromium") as install,
        patch.object(converter, "prepare_browser") as prepare,
    ):
        with pytest.raises(SystemExit) as error:
            cli.main([help_flag])

    assert error.value.code == 0
    _assert_complete_help(capsys.readouterr().out)
    batch.assert_not_called()
    install.assert_not_called()
    prepare.assert_not_called()


def test_no_arguments_show_help_without_conversion_or_browser_setup(capsys):
    with (
        patch.object(cli, "batch_convert") as batch,
        patch.object(cli, "install_chromium") as install,
        patch.object(converter, "prepare_browser") as prepare,
    ):
        status = cli.main([])

    assert status == 0
    _assert_complete_help(capsys.readouterr().out)
    batch.assert_not_called()
    install.assert_not_called()
    prepare.assert_not_called()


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
    assert result.stderr == ""
    _assert_complete_help(result.stdout)


@pytest.mark.parametrize("command", ["nb2pdf", "notebook-to-pdf"])
def test_installed_console_scripts_display_complete_help(command: str):
    executable = shutil.which(command)
    if executable is None:
        pytest.skip(f"{command} is not installed in this test environment")

    result = subprocess.run(
        [executable, "--help"],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0
    assert result.stderr == ""
    _assert_complete_help(result.stdout)


def test_entry_point_is_callable():
    """The console script entry point (notebook_to_pdf.cli:main) is callable."""
    assert callable(cli.main)


def test_single_notebook_can_write_to_an_exact_pdf_path(tmp_path: Path):
    source = tmp_path / "notebooks"
    source.mkdir()
    _write_notebook(source / "demo.ipynb")
    output = tmp_path / "custom.pdf"

    class FakeExporter:
        exclude_input_prompt = False
        exclude_output_prompt = False

        def from_notebook_node(self, notebook, resources):
            return b"custom PDF", resources

    with patch.object(converter, "WebPDFExporter", FakeExporter):
        status = cli.main(
            [
                str(source / "demo.ipynb"),
                "--output",
                str(output),
                "--overwrite",
                "--quiet",
            ]
        )

    assert status == 0
    assert output.read_bytes() == b"custom PDF"
    assert not (source / "PDFs").exists()


def test_exact_pdf_output_rejects_multiple_notebooks(tmp_path: Path, capsys):
    _write_notebook(tmp_path / "one.ipynb")
    _write_notebook(tmp_path / "two.ipynb")

    status = cli.main(
        [str(tmp_path), "--output", str(tmp_path / "one.pdf"), "--quiet"]
    )

    assert status == 1
    assert "only be used with one notebook" in capsys.readouterr().err
