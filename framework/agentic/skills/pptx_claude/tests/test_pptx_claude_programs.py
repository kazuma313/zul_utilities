"""Tests without Node.js, LibreOffice or poppler: pptx_claude finds programs only in absolute PATH folders.

    python -m pytest framework/agentic/skills/pptx_claude/tests -q -p no:cacheprovider
"""

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
EXE = ".EXE" if os.name == "nt" else ""


def load(name: str):
    """One script of this skill under its own name, because the pptx and poster skills share script names."""
    folder = str(SCRIPTS)
    sys.path.insert(0, folder)
    try:
        spec = importlib.util.spec_from_file_location(f"_pptx_claude_{name}", SCRIPTS / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path[:] = [entry for entry in sys.path if entry != folder]
        sys.modules.pop("spec_normalizer", None)


engine = load("create_pptx")
preview = load("render_preview")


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

    node, soffice and pdftoppm are planted in the working folder and in a
    relative PATH folder. None of them may ever be run.
    """
    for name in ("node", "soffice", "pdftoppm"):
        install(tmp_path / "work", name)
        install(tmp_path / "work" / "relative", name)
    (tmp_path / "bin").mkdir()
    monkeypatch.chdir(tmp_path / "work")
    monkeypatch.setenv("PATH", os.pathsep.join(["relative", str(tmp_path / "bin")]))
    monkeypatch.setenv("PATHEXT", ".EXE")
    return tmp_path / "bin"


@pytest.fixture
def calls(monkeypatch):
    """The commands the scripts start, each with its working folder. Each one succeeds without running anything."""
    started = []

    def run(command, **kwargs):
        started.append((command, kwargs.get("cwd")))
        return subprocess.CompletedProcess(command, 0, stdout=b"", stderr=b"")

    monkeypatch.setattr(subprocess, "run", run)
    return started


def test_node_in_the_working_folder_is_never_run(bin_folder, calls):
    assert not engine._node_ok() and not engine._pptxgenjs_ok()
    assert calls == [] and engine.find_program("node") is None


def test_node_runs_by_its_full_path_from_path(bin_folder, calls):
    node = install(bin_folder, "node")

    assert engine._node_ok() and engine._pptxgenjs_ok()
    assert {os.path.normcase(command[0]) for command, _ in calls} == {os.path.normcase(str(node))}


def test_node_never_loads_node_modules_from_the_working_folder(bin_folder, calls, tmp_path, monkeypatch):
    work = (tmp_path / "work").resolve()
    (work / "node_modules" / "pptxgenjs").mkdir(parents=True)
    (tmp_path / "skill" / "scripts").mkdir(parents=True)
    monkeypatch.setattr(engine, "SKILL_DIR", tmp_path / "skill")
    monkeypatch.setattr(engine, "SCRIPTS_DIR", tmp_path / "skill" / "scripts")
    monkeypatch.delenv(engine.NODE_DIR_ENV, raising=False)
    install(bin_folder, "node")

    assert engine._find_node_dir() is None
    engine.create_pptx([{"layout": "title", "title": "Uji"}], filename=str(tmp_path / "uji.pptx"))

    folders = [Path(cwd).resolve() for _, cwd in calls if cwd]
    assert calls[-1][0][1].endswith(".js") and len(folders) == 2
    assert not any(folder.is_relative_to(work) for folder in folders)


def test_libreoffice_and_pdftoppm_come_from_path_only(bin_folder, calls, tmp_path):
    found = preview._find_soffice()
    assert found is None or not Path(found).resolve().is_relative_to(tmp_path.resolve())

    soffice, pdftoppm = install(bin_folder, "soffice"), install(bin_folder, "pdftoppm")

    assert os.path.normcase(preview._find_soffice()) == os.path.normcase(str(soffice))
    assert preview.pdf_to_pngs(Path("deck.pdf"), tmp_path, 96) == []
    [(command, _)] = calls
    assert os.path.normcase(command[0]) == os.path.normcase(str(pdftoppm))
