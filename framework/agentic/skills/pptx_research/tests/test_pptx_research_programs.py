"""Tests without LibreOffice or poppler: pptx_research finds programs only in absolute PATH folders.

    python -m pytest framework/agentic/skills/pptx_research/tests -q -p no:cacheprovider
"""

import importlib.util
import os
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
EXE = ".EXE" if os.name == "nt" else ""

# pptx_claude has a render_preview.py of the same
# name, so this skill's copy is loaded by path.
spec = importlib.util.spec_from_file_location("_pptx_research_render_preview", SCRIPTS / "render_preview.py")
preview = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preview)


def install(folder: Path, name: str) -> Path:
    """An empty program file that find_program accepts on this system."""
    folder.mkdir(parents=True, exist_ok=True)
    program = folder / f"{name}{EXE}"
    program.write_text("", encoding="utf-8")
    program.chmod(0o755)
    return program


def test_libreoffice_and_pdftoppm_come_from_path_only(tmp_path, monkeypatch):
    for name in ("soffice", "pdftoppm"):
        install(tmp_path / "work", name)
        install(tmp_path / "work" / "relative", name)
    (tmp_path / "bin").mkdir()
    monkeypatch.chdir(tmp_path / "work")
    monkeypatch.setenv("PATH", os.pathsep.join(["relative", str(tmp_path / "bin")]))
    monkeypatch.setenv("PATHEXT", ".EXE")
    found = preview._find_soffice()
    assert found is None or not Path(found).resolve().is_relative_to(tmp_path.resolve())

    soffice, pdftoppm = install(tmp_path / "bin", "soffice"), install(tmp_path / "bin", "pdftoppm")
    calls = []
    monkeypatch.setattr(preview.subprocess, "run", lambda command, **kwargs: calls.append(command))

    assert os.path.normcase(preview._find_soffice()) == os.path.normcase(str(soffice))
    assert preview.pdf_to_pngs(Path("deck.pdf"), tmp_path, 96) == []
    assert os.path.normcase(calls[0][0]) == os.path.normcase(str(pdftoppm))
