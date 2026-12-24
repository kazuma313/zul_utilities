"""Tests without a browser or pdftotext: mind_map finds programs only in absolute PATH folders.

    python -m pytest framework/agentic/skills/mind_map/tests -q -p no:cacheprovider
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import build_mindmap  # noqa: E402
import extract_text  # noqa: E402

EXE = ".EXE" if os.name == "nt" else ""
PLANTED = ("pdftotext", "msedge", "chrome")


def install(folder: Path, name: str) -> Path:
    """An empty program file that find_program accepts on this system."""
    folder.mkdir(parents=True, exist_ok=True)
    program = folder / f"{name}{EXE}"
    program.write_text("", encoding="utf-8")
    program.chmod(0o755)
    return program


@pytest.fixture
def bin_folder(tmp_path, monkeypatch):
    """The only absolute PATH folder, empty at first.

    pdftotext and two browsers are planted in the working folder and in a
    relative PATH folder. None of them may ever be picked.
    """
    for name in PLANTED:
        install(tmp_path / "work", name)
        install(tmp_path / "work" / "relative", name)
    (tmp_path / "bin").mkdir()
    monkeypatch.chdir(tmp_path / "work")
    monkeypatch.setenv("PATH", os.pathsep.join(["relative", str(tmp_path / "bin")]))
    monkeypatch.setenv("PATHEXT", ".EXE")
    monkeypatch.delenv(build_mindmap.BROWSER_ENV, raising=False)
    return tmp_path / "bin"


def test_programs_in_the_working_folder_are_never_found(bin_folder, tmp_path):
    browser = build_mindmap.find_browser()

    assert browser is None or not Path(browser).resolve().is_relative_to(tmp_path.resolve())
    assert extract_text.find_program("pdftotext") is None


def test_a_browser_on_path_is_found_by_its_full_path(bin_folder):
    msedge = install(bin_folder, "msedge")

    assert os.path.normcase(build_mindmap.find_browser()) == os.path.normcase(str(msedge))


def test_pdftotext_runs_by_its_full_path(bin_folder, monkeypatch):
    pdftotext = install(bin_folder, "pdftotext")
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, stdout=b"Fotosintesis", stderr=b"")

    monkeypatch.setattr(extract_text.subprocess, "run", run)

    assert extract_text._pdf(Path("bahan.pdf")) == "Fotosintesis"
    assert os.path.normcase(calls[0][0]) == os.path.normcase(str(pdftotext))
