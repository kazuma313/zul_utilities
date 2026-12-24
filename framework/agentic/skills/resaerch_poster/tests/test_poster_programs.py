"""Tests without a browser: the research poster finds its browser only in absolute PATH folders.

    python -m pytest framework/agentic/skills/resaerch_poster/tests -q -p no:cacheprovider
"""

import importlib.util
import os
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
EXE = ".EXE" if os.name == "nt" else ""


def load(name: str):
    """One script of this skill under its own name, because the pptx and poster skills share script names."""
    folder = str(SCRIPTS)
    sys.path.insert(0, folder)
    try:
        spec = importlib.util.spec_from_file_location(f"_poster_{name}", SCRIPTS / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path[:] = [entry for entry in sys.path if entry != folder]
        for shared in ("charts", "icons", "spec_normalizer"):
            sys.modules.pop(shared, None)


build_poster = load("build_poster")


def install(folder: Path, name: str) -> Path:
    """An empty program file that find_program accepts on this system."""
    folder.mkdir(parents=True, exist_ok=True)
    program = folder / f"{name}{EXE}"
    program.write_text("", encoding="utf-8")
    program.chmod(0o755)
    return program


def test_the_browser_comes_from_path_and_never_from_the_working_folder(tmp_path, monkeypatch):
    for name in ("msedge", "chrome", "chromium"):
        install(tmp_path / "work", name)
        install(tmp_path / "work" / "relative", name)
    (tmp_path / "bin").mkdir()
    monkeypatch.chdir(tmp_path / "work")
    monkeypatch.setenv("PATH", os.pathsep.join(["relative", str(tmp_path / "bin")]))
    monkeypatch.setenv("PATHEXT", ".EXE")
    monkeypatch.delenv(build_poster.BROWSER_ENV, raising=False)
    found = build_poster.find_browser()
    assert found is None or not Path(found).resolve().is_relative_to(tmp_path.resolve())

    msedge = install(tmp_path / "bin", "msedge")

    assert os.path.normcase(build_poster.find_browser()) == os.path.normcase(str(msedge))
