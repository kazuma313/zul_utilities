"""Tes prompt buat_dokumen_induk dan halaman Membuat dokumen induk sistem."""

from pathlib import Path

from zul.assistant import knowledge, prompts

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "docs" / "panduan" / "membuat-dokumen-induk.md"
UTILITY = ROOT / "framework" / "agentic" / "utilities" / "dokumen_induk"


def test_the_prompt_is_the_block_on_the_docs_page():
    text = PAGE.read_text(encoding="utf-8").replace("\r\n", "\n")
    start = text.index("## Prompt untuk ditempel")
    block = text[start:].split("```text\n", 1)[1].split("\n```", 1)[0]

    assert prompts.buat_dokumen_induk().strip() == block.strip()


def test_the_prompt_carries_the_handbook_rules():
    text = prompts.buat_dokumen_induk()

    for rule in (
        "satu pintu masuk, index.html",
        "Dokumentasi menjelaskan kode terbaru",
        "archive/",
        "index-local.html masuk .gitignore",
        "glossary untuk pemula",
        "paling banyak 4 kolom",
        "Jangan menebak angka",
        "blok simulator",
        "blok topology",
    ):
        assert rule in text


def test_every_file_the_prompt_names_exists_in_the_utility():
    text = prompts.buat_dokumen_induk()

    assert "framework/agentic/utilities/dokumen_induk" in text
    for name in ("SKILL.md", "contoh/handbook.json", "scripts/build_handbook.py"):
        assert name in text
        assert (UTILITY / name).is_file(), name


def test_the_system_follows_the_rules():
    text = prompts.buat_dokumen_induk("sistem booking kebun")

    assert text.endswith("Sistem yang dijelaskan: sistem booking kebun\n")
    assert "Sistem yang dijelaskan" not in prompts.buat_dokumen_induk()


def test_without_the_docs_the_prompt_still_names_the_format(monkeypatch):
    monkeypatch.setattr(prompts, "_pages", lambda: {})

    text = prompts.buat_dokumen_induk()

    assert "handbook.json" in text
    assert "dokumen_induk" in text
    assert prompts.HANDBOOK_URL in text


def test_the_page_is_part_of_the_docs_that_knowledge_serves():
    assert prompts.HANDBOOK_PAGE in knowledge._pages()
