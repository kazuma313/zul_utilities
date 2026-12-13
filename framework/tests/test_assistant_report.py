"""Tes prompt buat_laporan dan halaman Membuat laporan HTML satu file."""

from pathlib import Path

from zul.assistant import knowledge, prompts

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "docs" / "panduan" / "membuat-laporan-html.md"
UTILITY = ROOT / "framework" / "agentic" / "utilities" / "laporan_html"


def test_the_prompt_is_the_block_on_the_docs_page():
    text = PAGE.read_text(encoding="utf-8").replace("\r\n", "\n")
    start = text.index("## Prompt untuk ditempel")
    block = text[start:].split("```text\n", 1)[1].split("\n```", 1)[0]

    assert prompts.buat_laporan().strip() == block.strip()


def test_the_prompt_carries_the_report_rules():
    text = prompts.buat_laporan()

    for rule in (
        "satu file report.html",
        "Judul berisi jawabannya",
        "detail untuk tim teknis",
        "Lampiran A selalu Istilah",
        "Jangan mengarang angka",
        "Masalah, Yang terjadi, Dampak, dan Solusi",
    ):
        assert rule in text


def test_every_file_the_prompt_names_exists_in_the_utility():
    text = prompts.buat_laporan()

    assert "framework/agentic/utilities/laporan_html" in text
    for name in (
        "SKILL.md",
        "contoh/kosong.json",
        "contoh/report.json",
        "scripts/build_report.py",
    ):
        assert name in text
        assert (UTILITY / name).is_file(), name


def test_the_topic_follows_the_rules():
    text = prompts.buat_laporan("bandingkan tiga pengaturan cache")

    assert text.endswith("Topik laporan: bandingkan tiga pengaturan cache\n")
    assert "Topik laporan" not in prompts.buat_laporan()


def test_without_the_docs_the_prompt_still_names_the_format(monkeypatch):
    monkeypatch.setattr(prompts, "_pages", lambda: {})

    text = prompts.buat_laporan()

    assert "report.html" in text
    assert "laporan_html" in text
    assert prompts.REPORT_URL in text


def test_the_page_is_part_of_the_docs_that_knowledge_serves():
    assert prompts.REPORT_PAGE in knowledge._pages()
