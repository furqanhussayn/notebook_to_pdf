"""Tests for lazy Chromium setup and browser-related CLI flags."""

import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import nbformat
import pytest
from nbconvert import WebPDFExporter as RealWebPDFExporter

from notebook_to_pdf import browser, cli, converter
from notebook_to_pdf.browser import BrowserPreparation, BrowserSetupError


def _write_notebook(path: Path) -> None:
    path.write_text(
        nbformat.writes(
            nbformat.v4.new_notebook(
                cells=[nbformat.v4.new_markdown_cell("A sample notebook")]
            )
        ),
        encoding="utf-8",
    )


class RecordingExporter(RealWebPDFExporter):
    """A renderer test double that still opts into real browser preparation."""

    exclude_input_prompt = False
    exclude_output_prompt = False
    allow_chromium_download = False

    def __init__(self) -> None:
        self.__class__.instances.append(self)

    def from_notebook_node(self, notebook, resources):
        return b"%PDF-fake", resources


@pytest.fixture
def exporter_instances():
    RecordingExporter.instances = []
    return RecordingExporter.instances


def test_prepare_browser_skips_install_when_chromium_exists(capsys):
    with (
        patch.object(browser, "playwright_is_available", return_value=True),
        patch.object(browser, "chromium_is_installed", return_value=True),
        patch.object(browser, "install_chromium") as install,
    ):
        preparation = browser.prepare_browser(auto_install=True)

    assert preparation == BrowserPreparation(ready=True, installed=False)
    install.assert_not_called()
    assert "Installing" not in capsys.readouterr().out


def test_prepare_browser_installs_once_when_chromium_is_missing(capsys):
    with (
        patch.object(browser, "playwright_is_available", return_value=True),
        patch.object(browser, "chromium_is_installed", return_value=False),
        patch.object(browser, "install_chromium") as install,
    ):
        preparation = browser.prepare_browser(auto_install=True)

    assert preparation == BrowserPreparation(ready=True, installed=True)
    install.assert_called_once_with(quiet=False)
    assert "Chromium was not found" in capsys.readouterr().out


def test_prepare_browser_hides_setup_output_in_quiet_mode(capsys):
    with (
        patch.object(browser, "playwright_is_available", return_value=True),
        patch.object(browser, "chromium_is_installed", return_value=False),
        patch.object(browser, "install_chromium") as install,
    ):
        preparation = browser.prepare_browser(auto_install=True, quiet=True)

    assert preparation == BrowserPreparation(ready=True, installed=True)
    install.assert_called_once_with(quiet=True)
    assert capsys.readouterr().out == ""


def test_prepare_browser_reports_install_failure(capsys):
    with (
        patch.object(browser, "playwright_is_available", return_value=True),
        patch.object(browser, "chromium_is_installed", return_value=False),
        patch.object(browser, "install_chromium", side_effect=BrowserSetupError("offline")),
    ):
        preparation = browser.prepare_browser(auto_install=True)

    assert preparation == BrowserPreparation(ready=False)
    assert "[FAIL] offline" in capsys.readouterr().err


def test_prepare_browser_without_auto_install_shows_manual_instructions(capsys):
    with (
        patch.object(browser, "playwright_is_available", return_value=True),
        patch.object(browser, "chromium_is_installed", return_value=False),
        patch.object(browser, "install_chromium") as install,
    ):
        preparation = browser.prepare_browser(auto_install=False)

    assert preparation == BrowserPreparation(ready=False)
    install.assert_not_called()
    error = capsys.readouterr().err
    assert "python -m playwright install chromium" in error
    assert "--no-browser-install" in error


def test_prepare_browser_reports_missing_playwright(capsys):
    with patch.object(browser, "playwright_is_available", return_value=False):
        preparation = browser.prepare_browser(auto_install=True)

    assert preparation == BrowserPreparation(ready=False)
    assert "Playwright is not installed" in capsys.readouterr().err


def test_install_browser_succeeds(capsys):
    with (
        patch.object(browser, "playwright_is_available", return_value=True),
        patch.object(browser.subprocess, "run", return_value=SimpleNamespace(returncode=0)) as run,
    ):
        browser.install_chromium()

    assert "Installing Chromium" in capsys.readouterr().out
    command = run.call_args.args[0]
    assert command[1:] == ["-m", "playwright", "install", "chromium"]


def test_install_browser_hides_download_progress_in_quiet_mode(capsys):
    with (
        patch.object(browser, "playwright_is_available", return_value=True),
        patch.object(browser.subprocess, "run", return_value=SimpleNamespace(returncode=0)) as run,
    ):
        browser.install_chromium(quiet=True)

    assert capsys.readouterr().out == ""
    assert run.call_args.kwargs["stdout"] == subprocess.DEVNULL
    assert run.call_args.kwargs["stderr"] == subprocess.DEVNULL


def test_install_browser_failure_has_recovery_instructions():
    with (
        patch.object(browser, "playwright_is_available", return_value=True),
        patch.object(browser.subprocess, "run", return_value=SimpleNamespace(returncode=1)),
    ):
        with pytest.raises(BrowserSetupError) as error:
            browser.install_chromium()

    message = str(error.value)
    assert "internet connection" in message
    assert "disk space" in message
    assert "python -m playwright install chromium" in message


def test_install_browser_requires_playwright():
    with patch.object(browser, "playwright_is_available", return_value=False):
        with pytest.raises(BrowserSetupError, match="Playwright is not installed"):
            browser.install_chromium()


def test_browser_install_failure_is_classified_for_users():
    error = subprocess.CalledProcessError(
        1, ["python", "-m", "playwright", "install", "chromium"]
    )
    category, _detail, hint = converter.classify_conversion_error(error)

    assert category == "Browser installation failed"
    assert "internet" in hint.lower()
    assert "disk space" in hint.lower()


def test_cli_install_browser_flag_calls_installer_and_exits():
    with patch.object(cli, "install_chromium") as install:
        status = cli.main(["--install-browser"])

    assert status == 0
    install.assert_called_once_with(quiet=False)


def test_cli_install_browser_flag_reports_failure(capsys):
    with patch.object(cli, "install_chromium", side_effect=BrowserSetupError("offline")):
        status = cli.main(["--install-browser"])

    assert status == 1
    assert "[FAIL] offline" in capsys.readouterr().err


def test_cli_passes_auto_install_setting_to_batch(tmp_path: Path):
    with patch.object(cli, "batch_convert", return_value=0) as batch:
        status = cli.main([str(tmp_path)])

    assert status == 0
    assert batch.call_args.kwargs["browser_auto_install"] is True


def test_cli_passes_disabled_setting_to_batch(tmp_path: Path):
    with patch.object(cli, "batch_convert", return_value=0) as batch:
        status = cli.main([str(tmp_path), "--no-browser-install"])

    assert status == 0
    assert batch.call_args.kwargs["browser_auto_install"] is False


def test_batch_preparation_failure_stops_conversion(tmp_path: Path):
    _write_notebook(tmp_path / "demo.ipynb")

    with (
        patch.object(
            converter,
            "prepare_browser",
            return_value=BrowserPreparation(ready=False),
        ) as prepare,
        patch.object(converter, "WebPDFExporter", RecordingExporter),
    ):
        status = cli.main([str(tmp_path), "--quiet"])

    assert status == 1
    prepare.assert_called_once_with(auto_install=True, quiet=True)
    assert not (tmp_path / "PDFs" / "demo.pdf").exists()


def test_empty_folder_does_not_prepare_browser(tmp_path: Path):
    with patch.object(converter, "prepare_browser") as prepare:
        status = cli.main([str(tmp_path)])

    assert status == 0
    prepare.assert_not_called()


def test_dry_run_does_not_prepare_browser(tmp_path: Path):
    _write_notebook(tmp_path / "demo.ipynb")

    with patch.object(converter, "prepare_browser") as prepare:
        status = cli.main([str(tmp_path), "--dry-run"])

    assert status == 0
    prepare.assert_not_called()


def test_conversion_succeeds_after_browser_setup(
    tmp_path: Path, exporter_instances
):
    _write_notebook(tmp_path / "demo.ipynb")

    with (
        patch.object(
            converter,
            "prepare_browser",
            return_value=BrowserPreparation(ready=True, installed=True),
        ),
        patch.object(converter, "WebPDFExporter", RecordingExporter),
    ):
        status = cli.main([str(tmp_path), "--quiet"])

    assert status == 0
    assert (tmp_path / "PDFs" / "demo.pdf").read_bytes() == b"%PDF-fake"
    assert len(exporter_instances) == 1
    assert exporter_instances[0].allow_chromium_download is False


def test_repeated_conversions_do_not_request_browser_install(tmp_path: Path):
    _write_notebook(tmp_path / "demo.ipynb")

    def real_prepare(**kwargs):
        return browser.prepare_browser(**kwargs)

    with (
        patch.object(converter, "prepare_browser", side_effect=real_prepare),
        patch.object(browser, "chromium_is_installed", side_effect=[False, True]),
        patch.object(browser, "install_chromium") as install,
        patch.object(converter, "WebPDFExporter", RecordingExporter),
    ):
        first = cli.main([str(tmp_path), "--quiet"])
        second = cli.main([str(tmp_path), "--quiet", "--overwrite"])

    assert first == 0
    assert second == 0
    assert install.call_count == 1


def test_substitute_exporter_does_not_trigger_browser_setup(tmp_path: Path):
    """A fake renderer must not download Chromium in a fresh environment."""
    _write_notebook(tmp_path / "demo.ipynb")

    class FakeExporter:
        exclude_input_prompt = False
        exclude_output_prompt = False

        def from_notebook_node(self, notebook, resources):
            return b"fake PDF", resources

    with (
        patch.object(converter, "prepare_browser") as prepare,
        patch.object(converter, "WebPDFExporter", FakeExporter),
    ):
        status = cli.main([str(tmp_path), "--quiet"])

    assert status == 0
    prepare.assert_not_called()
    assert (tmp_path / "PDFs" / "demo.pdf").read_bytes() == b"fake PDF"
