"""Lazy Chromium setup for WebPDF conversion."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from .exceptions import NotebookToPdfError

MANUAL_INSTALL_COMMAND = "python -m playwright install chromium"


class BrowserSetupError(NotebookToPdfError):
    """Raised when Playwright or Chromium cannot be prepared."""


@dataclass(frozen=True)
class BrowserPreparation:
    """Result of preparing Chromium for conversion."""

    ready: bool
    installed: bool = False


def playwright_is_available() -> bool:
    """Return True when Playwright can be imported."""
    return importlib.util.find_spec("playwright") is not None


def chromium_executable() -> Path:
    """Return Playwright's configured Chromium executable path."""
    if not playwright_is_available():
        raise BrowserSetupError(
            "Playwright is not installed. Reinstall this package with "
            "`python -m pip install --force-reinstall notebook-to-pdf`."
        )
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as playwright:
            return Path(playwright.chromium.executable_path)
    except BrowserSetupError:
        raise
    except Exception as error:
        raise BrowserSetupError(
            f"Could not inspect Playwright's Chromium location: {error}"
        ) from error


def chromium_is_installed() -> bool:
    """Return True when Playwright's Chromium browser is already present."""
    try:
        return chromium_executable().is_file()
    except BrowserSetupError:
        return False


def manual_instructions() -> str:
    """Explain how to install Chromium manually."""
    return (
        "Chromium is required to render PDFs. Install it once with:\n"
        f"  {MANUAL_INSTALL_COMMAND}\n"
        "Then rerun the command. To install it automatically, omit "
        "--no-browser-install."
    )


def prepare_browser(*, auto_install: bool) -> BrowserPreparation:
    """Ensure Chromium is ready, installing it once when allowed."""
    if not playwright_is_available():
        print(
            "[FAIL] Playwright is not installed. Reinstall this package with:\n"
            "  python -m pip install --force-reinstall notebook-to-pdf",
            file=sys.stderr,
        )
        return BrowserPreparation(ready=False)

    if chromium_is_installed():
        return BrowserPreparation(ready=True)

    if not auto_install:
        print(f"[FAIL] {manual_instructions()}", file=sys.stderr)
        return BrowserPreparation(ready=False)

    print(
        "[SETUP] Chromium was not found. Installing it now for first-time "
        "PDF rendering. This download happens only once."
    )
    try:
        install_chromium()
    except BrowserSetupError as error:
        print(f"[FAIL] {error}", file=sys.stderr)
        return BrowserPreparation(ready=False)

    return BrowserPreparation(ready=True, installed=True)


def install_chromium() -> None:
    """Install Chromium explicitly into Playwright's persistent cache."""
    if not playwright_is_available():
        raise BrowserSetupError(
            "Playwright is not installed. Reinstall this package with:\n"
            "  python -m pip install --force-reinstall notebook-to-pdf"
        )

    print("[SETUP] Installing Chromium for PDF rendering (one-time download)...")
    try:
        result = subprocess.run(
            [sys.executable, "-m", "playwright", "install", "chromium"],
            check=False,
        )
    except OSError as error:
        raise BrowserSetupError(
            f"Could not start the Chromium installation: {error}\n"
            f"Try manually with: {MANUAL_INSTALL_COMMAND}"
        ) from error

    if result.returncode != 0:
        raise BrowserSetupError(
            "Chromium installation failed. Check your internet connection, "
            "available disk space, and file permissions, then retry:\n"
            f"  {MANUAL_INSTALL_COMMAND}\n"
            "Automatic installation can be disabled with --no-browser-install."
        )
