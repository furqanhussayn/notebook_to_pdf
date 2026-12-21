"""Packaging tests for the short alias and both console commands."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_main_distribution_provides_both_commands_from_one_implementation():
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")

    assert 'nb2pdf = "notebook_to_pdf.cli:main"' in pyproject
    assert 'notebook-to-pdf = "notebook_to_pdf.cli:main"' in pyproject


def test_nb2pdf_alias_is_lightweight_and_pins_the_application():
    alias_dir = ROOT / "compat" / "nb2pdf-cli"
    pyproject = (alias_dir / "pyproject.toml").read_text(encoding="utf-8")

    assert 'name = "nb2pdf-cli"' in pyproject
    assert 'version = "0.1.1"' in pyproject
    assert '"notebook-to-pdf==0.1.1"' in pyproject
    assert "[project.scripts]" not in pyproject
    assert (alias_dir / "src" / "nb2pdf_alias" / "__init__.py").is_file()


def test_readme_uses_short_command_as_primary_and_documents_alternative():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    first_short_example = re.search(r"^nb2pdf \S+\.ipynb", readme, re.MULTILINE)
    first_long_command = readme.find("notebook-to-pdf ")

    assert first_short_example is not None
    assert first_long_command != -1
    assert first_short_example.start() < first_long_command
    assert "python notebook_to_pdf.py" not in readme


def test_readme_documents_current_workflow_without_manual_chromium_steps():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    assert "nb2pdf ." in readme
    assert "without a path prints the help screen" in readme
    assert "python -m playwright install chromium" not in readme
    assert re.search(r"```bash\nnb2pdf\n```", readme) is None
