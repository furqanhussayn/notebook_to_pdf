"""Tests for watch mode: conversion, hash-based skipping, and clean shutdown."""

from pathlib import Path
from unittest.mock import patch

import notebook_to_pdf.watcher as watcher


def _write_notebook(path: Path) -> None:
    path.write_text(
        '{"cells": [], "metadata": {}, "nbformat": 4, "nbformat_minor": 4}',
        encoding="utf-8",
    )


def test_watch_converts_new_notebook_once_then_stops(tmp_path: Path):
    notebook_path = tmp_path / "demo.ipynb"
    _write_notebook(notebook_path)
    output_dir = tmp_path / "PDFs"

    clock = {"now": 0.0}
    sleep_calls = {"n": 0}
    converted = []

    def fake_time():
        return clock["now"]

    def fake_sleep(seconds):
        sleep_calls["n"] += 1
        clock["now"] += 3.0
        if sleep_calls["n"] >= 2:
            raise KeyboardInterrupt()

    def fake_convert_notebook(path, output_dir, *, overwrite, quiet):
        converted.append((path, output_dir, overwrite, quiet))
        return True

    with (
        patch.object(watcher.time, "time", fake_time),
        patch.object(watcher.time, "sleep", fake_sleep),
        patch.object(watcher, "find_notebooks", return_value={notebook_path}),
        patch.object(watcher, "convert_notebook", side_effect=fake_convert_notebook),
        patch.object(watcher, "file_signature", return_value="sig"),
        patch.object(watcher, "is_effectively_empty", return_value=False),
    ):
        watcher.watch_folder(
            notebook_path.parent,
            recursive=False,
            interval=2.0,
            output_dir=output_dir,
            overwrite="smart",
            quiet=False,
        )

    assert converted == [(notebook_path, output_dir, "smart", False)]


def test_watch_skips_notebook_with_unchanged_signature(tmp_path: Path):
    notebook_path = tmp_path / "demo.ipynb"
    _write_notebook(notebook_path)
    output_dir = tmp_path / "PDFs"

    clock = {"now": 0.0}
    sleep_calls = {"n": 0}
    converted = []

    def fake_time():
        return clock["now"]

    def fake_sleep(seconds):
        sleep_calls["n"] += 1
        clock["now"] += 3.0
        if sleep_calls["n"] >= 3:
            raise KeyboardInterrupt()

    def fake_convert_notebook(path, output_dir, *, overwrite, quiet):
        converted.append((path, output_dir))
        return True

    with (
        patch.object(watcher.time, "time", fake_time),
        patch.object(watcher.time, "sleep", fake_sleep),
        patch.object(watcher, "find_notebooks", return_value={notebook_path}),
        patch.object(watcher, "convert_notebook", side_effect=fake_convert_notebook),
        patch.object(watcher, "file_signature", return_value="sig"),
        patch.object(watcher, "is_effectively_empty", return_value=False),
    ):
        watcher.watch_folder(
            notebook_path.parent, recursive=False, interval=2.0, output_dir=output_dir
        )

    # First stable sighting converts; the next stable sighting carries the same
    # signature, so hash-based skipping must prevent reconversion.
    assert converted == [(notebook_path, output_dir)]


def test_watch_skips_empty_notebook_without_converting(tmp_path: Path):
    notebook_path = tmp_path / "demo.ipynb"
    _write_notebook(notebook_path)
    output_dir = tmp_path / "PDFs"

    clock = {"now": 0.0}
    sleep_calls = {"n": 0}
    converted = []

    def fake_time():
        return clock["now"]

    def fake_sleep(seconds):
        sleep_calls["n"] += 1
        clock["now"] += 3.0
        if sleep_calls["n"] >= 2:
            raise KeyboardInterrupt()

    def fake_convert_notebook(path, output_dir, *, overwrite, quiet):
        converted.append((path, output_dir))
        return True

    with (
        patch.object(watcher.time, "time", fake_time),
        patch.object(watcher.time, "sleep", fake_sleep),
        patch.object(watcher, "find_notebooks", return_value={notebook_path}),
        patch.object(watcher, "convert_notebook", side_effect=fake_convert_notebook),
        patch.object(watcher, "file_signature", return_value="sig"),
        patch.object(watcher, "is_effectively_empty", return_value=True),
    ):
        watcher.watch_folder(
            notebook_path.parent, recursive=False, interval=2.0, output_dir=output_dir
        )

    assert converted == []
