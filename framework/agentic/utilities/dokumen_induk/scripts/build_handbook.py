"""Membangun dokumen induk sistem dari handbook.json.

    python build_handbook.py handbook.json              # HTML di folder handbook.json
    python build_handbook.py handbook.json -o hasil     # HTML di folder lain
    python build_handbook.py handbook.json --periksa    # hanya memeriksa
    python build_handbook.py handbook.json --strict     # peringatan juga gagal
    python build_handbook.py handbook.json --fetch      # git fetch sebelum cek commit

Setiap halaman dibaca dengan urutan yang sama: judul, satu kalimat tujuan,
ringkasan, jalur baca bernomor, lalu isi. Tanggal, sumber, dan commit yang
dijelaskan dilipat di bawah jalur baca. Halaman yang kodenya sudah berubah
sejak commit itu mendapat tanda di bagian atas, dan versi lama yang sudah
di-commit disalin ke archive/ sebelum ditimpa.

index.html adalah dokumen induknya: semua halaman, laporan HTML dan PDF dari
folder library yang bisa dicari, halaman untuk setiap gambar dan video, dan
umur setiap halaman. Laporan pribadi hanya masuk ke index-local.html, yang
harus ada di .gitignore. glossary.html berisi istilah untuk pemula.

Tampilannya bergaya deck presentasi, sama dengan laporan_html. Setiap halaman
dibuka dengan sampul gelap berisi kicker, judul, kalimat pembuka, chip berisi
tanggal dan jumlah isi, dan kartu Contents yang menaut ke setiap judul bagian.
Di mode terang, isinya berada di kartu putih di atas latar lavender muda. Saat
dicetak, latarnya putih dan kartunya diberi garis tepi tipis. Di mode gelap
hanya sampulnya yang bergaya deck. Isinya tidak berubah karena tampilan ini.

Label halaman berbahasa Inggris. Hanya library standar Python. Kode keluar:
0 berhasil, 1 isi perlu diperbaiki, 2 handbook.json tidak bisa dibaca.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from urllib.parse import quote

import handbook_diagrams as diagrams
import handbook_library as library
import handbook_simulator as simulator

SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,59}")
REPO_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,39}")
BRANCH = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_./-]{0,99}")
COMMIT = re.compile(r"[0-9a-f]{7,40}")
ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
READ_AT = re.compile(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}")
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
NUMERIC_TEXT = re.compile(
    r"[-+]?\d[\d.,]*\s?(%|x|×|ms|s|sec|min|h|KB|MB|GB|TB|fps|px|detik|menit|jam)?"
)
BARE_NUMBER = re.compile(r"[≈~<>±+−-]?\s*\d[\d.,]*(\s*(→|->|/|-)\s*[≈~]?\s*\d[\d.,]*)?")
STARTS_WITH_NUMBER = re.compile(r"[≈~<>±+−-]?\s*\d")
INLINE = re.compile(r"\*\*(.+?)\*\*|`([^`]+)`|\[([^\]]+)\]\(([^)\s]+)\)")
SAFE_LINK = re.compile(
    r"https?://[^\s\"'<>]+|(\.{1,2}/)*[A-Za-z0-9_][\w./-]*(#[\w-]+)?|#[\w-]+"
)
RESERVED_SLUGS = {"index", "index-local", "glossary", "media", "archive"}
SENTENCE_WORDS = 30
SUMMARY_POINTS = (2, 5)
TABLE_COLUMNS = 4
ROW_NUMBER_COLUMNS = ("#", "no", "no.")
SEARCH_CHARS = 3000
MEDIA_KINDS = {
    ".png": "Picture",
    ".jpg": "Picture",
    ".jpeg": "Picture",
    ".gif": "Picture",
    ".svg": "Picture",
    ".webp": "Picture",
    ".mp4": "Video",
    ".webm": "Video",
}
DOCUMENT_KINDS = (".html", ".pdf")
GENERATOR = '<meta name="generator" content="build_handbook.py">'
APPENDIX = "Earlier versions and references"
REASON_TEXT = {
    "no-folder": "the repository folder is not on this computer",
    "no-git": "git is not installed",
    "no-commit": "the commit is not in the repository",
    "no-ref": "the branch is not in the repository",
    "no-fetch": "git fetch failed",
    "unsafe-config": "the repository's own git config can start programs, so it was not fetched",
}
REASON_WARNING = {
    "no-folder": "folder repository-nya tidak ditemukan",
    "no-git": "git tidak ditemukan",
    "no-commit": "commit itu tidak ada di repository",
    "no-ref": "cabangnya tidak ada di repository",
    "no-fetch": "git fetch gagal",
    "unsafe-config": (
        "config lokal repository-nya menyetel program yang bisa ikut jalan saat "
        "git fetch, jadi fetch tidak dijalankan"
    ),
}


# ---------------------------------------------------------------------------
# Jenis blok
# ---------------------------------------------------------------------------


@dataclass
class Context:
    """Tempat halaman yang sedang disusun: folder sumber, folder hasil, dan media."""

    folder: Path
    out: Path
    base: Path
    media: dict
    scripts: list[str] = field(default_factory=list)
    styles: list[str] = field(default_factory=list)
    count: int = 0

    def href(self, path: Path) -> str:
        """Alamat relatif dari halaman ini ke `path`, aman untuk atribut HTML."""
        try:
            relative = os.path.relpath(path, self.base).replace(os.sep, "/")
        except ValueError:
            return escape(path.resolve().as_uri())
        return escape(quote(relative, safe="/#"))

    def new_id(self, prefix: str) -> str:
        self.count += 1
        return f"{prefix}{self.count}"


@dataclass
class Kind:
    """Cara memeriksa, menyusun, dan mengambil teks satu jenis blok."""

    check: Callable
    render: Callable
    text: Callable
    script: str = ""


# ---------------------------------------------------------------------------
# Membaca dan memeriksa
# ---------------------------------------------------------------------------


def _filled(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _path_text(value) -> bool:
    """Teks yang bisa dipakai sebagai path: tidak kosong dan tanpa karakter kontrol."""
    return _filled(value) and not any(ord(char) < 32 for char in value)


def _is_number(value) -> bool:
    if isinstance(value, bool):
        return False
    return isinstance(value, int) or (isinstance(value, float) and math.isfinite(value))


def _known(value, names) -> bool:
    """True jika value adalah teks yang ada di names. Nilai lain tidak pernah cocok."""
    return isinstance(value, str) and value in names


def _list(value) -> list:
    return value if isinstance(value, list) else []


def _date(value) -> bool:
    return isinstance(value, str) and bool(ISO_DATE.fullmatch(value))


def _plain(text: str) -> str:
    """Teks tanpa tanda **tebal**, `kode`, dan [tautan](alamat)."""
    return INLINE.sub(lambda m: m.group(1) or m.group(2) or m.group(3), text)


def _prose(text: str, where: str, warnings: list[str]) -> None:
    """Peringatan untuk kalimat panjang, em dash, dan tautan yang tidak aman."""
    if "\u2014" in text:
        warnings.append(
            f"{where}: ada em dash (tanda pisah panjang). Pakai titik, koma, atau titik dua."
        )
    for found in INLINE.finditer(text):
        if found.group(4) and not SAFE_LINK.fullmatch(found.group(4)):
            warnings.append(
                f"{where}: tautan '{found.group(4)}' ditampilkan sebagai teks. Pakai "
                "alamat https:// atau path relatif seperti booking-flow.html#s-2."
            )
    for sentence in SENTENCE_END.split(_plain(text).strip()):
        words = sentence.split()
        if len(words) > SENTENCE_WORDS:
            warnings.append(
                f"{where}: satu kalimat berisi {len(words)} kata ('{' '.join(words[:6])} "
                f"...'). Pecah menjadi kalimat di bawah {SENTENCE_WORDS} kata."
            )


def _inside(value, folder: Path, suffixes) -> str:
    """Pesan masalah untuk path file di dalam folder handbook.json, atau ''."""
    if not _path_text(value):
        return "tulis path file, relatif terhadap folder handbook.json."
    path = Path(value)
    if path.is_absolute() or path.drive:
        return "tulis path di dalam folder handbook.json, bukan path absolut."
    target = (folder / path).resolve()
    if folder not in target.parents:
        return "tulis path di dalam folder handbook.json, tanpa keluar lewat '..'."
    if target.suffix.lower() not in suffixes:
        return f"pakai file {', '.join(suffixes)}, bukan '{target.suffix or value}'."
    if not target.is_file():
        return f"file '{value}' tidak ditemukan."
    return ""


def check_spec(spec, folder: Path) -> tuple[list[str], list[str]]:
    """Periksa handbook.json tanpa git dan tanpa menulis file.

    Mengembalikan (errors, warnings). Error harus diperbaiki sebelum halaman
    dibangun. Peringatan menandai aturan menulis yang dilanggar, dan dengan
    --strict juga menggagalkan build.
    """
    if not isinstance(spec, dict):
        return ["handbook.json harus berisi satu objek JSON."], []
    folder = folder.resolve()
    errors: list[str] = []
    warnings: list[str] = []
    if not _filled(spec.get("title")):
        errors.append("title: tulis judul dokumen induk.")
    if not _date(spec.get("as_of")):
        errors.append("as_of: tulis tanggal YYYY-MM-DD, misalnya 2026-12-20.")
    for key in ("about", "lang"):
        if key in spec and not _filled(spec[key]):
            errors.append(f"{key}: harus berupa teks.")
    repos = _check_repos(spec.get("repos"), errors)
    media = _check_media(spec.get("media"), folder, errors, warnings)
    _check_library(spec.get("library"), folder, errors)
    pages = spec.get("pages")
    if not isinstance(pages, list) or not pages:
        errors.append(
            'pages: tulis minimal satu halaman, misalnya {"slug": "overview", ...}.'
        )
        return errors, warnings
    ctx = Context(folder, folder, folder, media)
    slugs: list = []
    for index, page in enumerate(pages):
        _check_page(page, f"pages[{index}]", ctx, repos, slugs, errors, warnings)
    _check_groups(pages, warnings)
    _check_glossary(spec.get("glossary"), pages, slugs, errors, warnings)
    return errors, warnings


def _check_repos(repos, errors) -> set[str]:
    if repos is None:
        return set()
    if not isinstance(repos, dict):
        errors.append(
            'repos: tulis nama repo dan foldernya, misalnya {"app": {"path": "../app"}}.'
        )
        return set()
    names = set()
    for name, repo in repos.items():
        where = f"repos.{name}"
        if not REPO_NAME.fullmatch(name):
            errors.append(f"{where}: nama repo hanya huruf, angka, '.', '_', dan '-'.")
        elif not isinstance(repo, dict) or not _path_text(repo.get("path")):
            errors.append(
                f"{where}.path: tulis folder repository, relatif terhadap handbook.json."
            )
        elif "branch" in repo and not (
            isinstance(repo["branch"], str) and BRANCH.fullmatch(repo["branch"])
        ):
            errors.append(f"{where}.branch: tulis nama cabang, misalnya main.")
        else:
            names.add(name)
    return names


def _check_media(media, folder: Path, errors, warnings) -> dict:
    if media is None:
        return {}
    if not isinstance(media, list):
        errors.append("media: tulis daftar gambar dan video.")
        return {}
    found: dict = {}
    for index, item in enumerate(media):
        where = f"media[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{where}: harus berupa objek.")
            continue
        slug = item.get("slug")
        if not (isinstance(slug, str) and SLUG.fullmatch(slug)):
            errors.append(
                f"{where}.slug: pakai huruf kecil, angka, dan '-', misalnya 'plot-map'."
            )
            continue
        if slug in found:
            errors.append(f"{where}.slug: '{slug}' sudah dipakai.")
            continue
        for key, hint in (
            ("title", "judulnya"),
            ("purpose", "untuk apa gambar atau video ini"),
            ("visible", "apa yang terlihat di dalamnya"),
            ("used_when", "kapan gambar atau video ini dipakai"),
        ):
            if not _filled(item.get(key)):
                errors.append(f"{where}.{key}: tulis {hint}.")
            else:
                _prose(item[key], f"{where}.{key}", warnings)
        if "date" in item and not _date(item["date"]):
            errors.append(f"{where}.date: tulis tanggal YYYY-MM-DD.")
        problem = _inside(item.get("file"), folder, tuple(MEDIA_KINDS))
        if problem:
            errors.append(f"{where}.file: {problem}")
        found[slug] = item
    return found


def _check_library(shelf, folder: Path, errors) -> None:
    if shelf is None:
        return
    if not isinstance(shelf, dict) or set(shelf) - {"team", "local"}:
        errors.append('library: tulis {"team": [folder, ...], "local": [folder, ...]}.')
        return
    for key in ("team", "local"):
        value = shelf.get(key, [])
        if not isinstance(value, list) or not all(_path_text(v) for v in value):
            errors.append(f"library.{key}: tulis daftar nama folder.")
            continue
        if key == "local":
            continue
        for index, name in enumerate(value):
            path = Path(name)
            target = (folder / path).resolve()
            if (
                path.is_absolute()
                or path.drive
                or folder not in (target, *target.parents)
            ):
                errors.append(
                    f"library.team[{index}]: folder laporan tim harus berada di dalam "
                    "folder handbook.json. Laporan di luar folder itu masuk ke "
                    "library.local."
                )


def _check_page(page, where: str, ctx, repos, slugs, errors, warnings) -> None:
    if not isinstance(page, dict):
        errors.append(f"{where}: harus berupa objek.")
        slugs.append(None)
        return
    slug = page.get("slug")
    if not (isinstance(slug, str) and SLUG.fullmatch(slug)):
        errors.append(
            f"{where}.slug: pakai huruf kecil, angka, dan '-', misalnya 'booking-flow'."
        )
        slug = None
    elif slug in slugs or slug in RESERVED_SLUGS:
        errors.append(f"{where}.slug: '{slug}' sudah dipakai.")
    slugs.append(slug)
    for key, hint in (
        ("title", "judul halaman"),
        ("lead", "satu kalimat tujuan halaman"),
    ):
        if not _filled(page.get(key)):
            errors.append(f"{where}.{key}: tulis {hint}.")
    if _filled(page.get("lead")):
        if len(SENTENCE_END.split(page["lead"].strip())) > 1:
            warnings.append(f"{where}.lead: tulis satu kalimat saja.")
        _prose(page["lead"], f"{where}.lead", warnings)
    _check_summary(page.get("summary"), f"{where}.summary", errors, warnings)
    for key in ("group", "scope"):
        if key in page and not _filled(page[key]):
            errors.append(f"{where}.{key}: harus berupa teks.")
    if "as_of" in page and not _date(page["as_of"]):
        errors.append(f"{where}.as_of: tulis tanggal YYYY-MM-DD.")
    sources = page.get("sources", [])
    if not isinstance(sources, list) or not all(_filled(s) for s in sources):
        errors.append(f"{where}.sources: tulis daftar sumber, misalnya path file.")
    _check_describes(page, where, repos, errors, warnings)
    _check_sections(page.get("sections"), f"{where}.sections", ctx, errors, warnings)
    _check_references(page.get("references"), where, ctx, errors)
    _check_history(page.get("history"), f"{where}.history", errors, warnings)


def _check_summary(summary, where: str, errors, warnings) -> None:
    low, high = SUMMARY_POINTS
    if not isinstance(summary, list) or not all(_filled(s) for s in summary):
        errors.append(f"{where}: tulis {low} sampai {high} kalimat ringkasan.")
        return
    if not low <= len(summary) <= high:
        warnings.append(
            f"{where}: ada {len(summary)} kalimat. Pakai {low} sampai {high} kalimat."
        )
    for index, text in enumerate(summary):
        _prose(text, f"{where}[{index}]", warnings)


def _check_describes(page: dict, where: str, repos, errors, warnings) -> None:
    if "describes" not in page:
        if repos:
            warnings.append(
                f"{where}.describes: catat commit yang dijelaskan halaman ini, "
                'misalnya {"repo": "app", "commit": "4f2a9c1"}.'
            )
        return
    value = page["describes"]
    items = [value] if isinstance(value, dict) else value
    if not isinstance(items, list) or not items:
        errors.append(f"{where}.describes: tulis repo dan commit yang dijelaskan.")
        return
    for index, item in enumerate(items):
        place = f"{where}.describes[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{place}: harus berupa objek repo dan commit.")
            continue
        if not _known(item.get("repo"), repos):
            errors.append(f"{place}.repo: '{item.get('repo')}' tidak ada di repos.")
        if not (
            isinstance(item.get("commit"), str) and COMMIT.fullmatch(item["commit"])
        ):
            errors.append(
                f"{place}.commit: tulis hash commit 7 sampai 40 huruf, misalnya 4f2a9c1."
            )
        paths = item.get("paths", [])
        if not isinstance(paths, list) or not all(_path_text(p) for p in paths):
            errors.append(f"{place}.paths: tulis daftar folder atau file di repo itu.")


def _check_sections(sections, where: str, ctx, errors, warnings) -> None:
    if not isinstance(sections, list) or not sections:
        errors.append(
            f'{where}: tulis minimal satu bagian, misalnya {{"title": "...", "blocks": [...]}}.'
        )
        return
    for index, section in enumerate(sections):
        place = f"{where}[{index}]"
        if not isinstance(section, dict) or not _filled(section.get("title")):
            errors.append(f"{place}.title: tulis judul bagian.")
            continue
        blocks = section.get("blocks")
        if not isinstance(blocks, list) or not blocks:
            errors.append(
                f'{place}.blocks: tulis minimal satu blok, misalnya {{"p": "..."}}.'
            )
            continue
        for number, block in enumerate(blocks):
            _check_block(block, f"{place}.blocks[{number}]", ctx, errors, warnings)


def _kind(block) -> str | None:
    if isinstance(block, dict) and len(block) == 1:
        kind = next(iter(block))
        return kind if kind in KINDS else None
    return None


def _check_block(block, where: str, ctx, errors, warnings) -> None:
    kind = _kind(block)
    if kind is None:
        errors.append(
            f"{where}: satu blok berisi tepat satu kunci, salah satu dari "
            f"{', '.join(KINDS)}."
        )
        return
    KINDS[kind].check(block[kind], f"{where}.{kind}", ctx, errors, warnings)


def _check_text(value, where: str, ctx, errors, warnings) -> None:
    if not _filled(value):
        errors.append(f"{where}: harus berupa teks.")
    else:
        _prose(value, where, warnings)


def _check_items(value, where: str, ctx, errors, warnings) -> None:
    if not isinstance(value, list) or not value or not all(_filled(v) for v in value):
        errors.append(f"{where}: harus berupa daftar kalimat yang tidak kosong.")
        return
    for index, text in enumerate(value):
        _prose(text, f"{where}[{index}]", warnings)


def _check_code(value, where: str, ctx, errors, warnings) -> None:
    if not _filled(value):
        errors.append(f"{where}: harus berupa teks kode.")


def _check_table(table, where: str, ctx, errors, warnings) -> None:
    if not isinstance(table, dict):
        errors.append(
            f'{where}: tulis {{"title": ..., "columns": [...], "rows": [...]}}.'
        )
        return
    columns, rows = table.get("columns"), table.get("rows")
    if not isinstance(columns, list) or not columns or not all(map(_filled, columns)):
        errors.append(f"{where}.columns: tulis nama setiap kolom.")
        return
    if not isinstance(rows, list) or not rows:
        errors.append(f"{where}.rows: tulis minimal satu baris.")
        return
    found = len(errors)
    for index, row in enumerate(rows):
        if not isinstance(row, list) or len(row) != len(columns):
            errors.append(
                f"{where}.rows[{index}]: harus berisi {len(columns)} sel, sama dengan "
                "jumlah kolom."
            )
        elif not all(c is None or isinstance(c, str) or _is_number(c) for c in row):
            errors.append(
                f"{where}.rows[{index}]: sel hanya boleh teks, angka, atau null."
            )
    live = table.get("live")
    if live is not None and not (
        isinstance(live, dict)
        and _filled(live.get("source"))
        and isinstance(live.get("read_at"), str)
        and READ_AT.fullmatch(live["read_at"])
    ):
        errors.append(
            f"{where}.live: angka dari sistem yang berjalan butuh source (nama sumber "
            "dan instance) dan read_at (YYYY-MM-DD HH:MM saat angka dibaca)."
        )
    if "title" in table and not isinstance(table["title"], str):
        errors.append(f"{where}.title: harus berupa teks.")
    if len(errors) > found:
        return
    if not _filled(table.get("title")):
        warnings.append(
            f"{where}.title: tulis judul yang menyebut pertanyaan tabel dan data yang "
            "dipakai, misalnya 'Waktu respons per pengaturan, load test 2026-11-20'."
        )
    if len(columns) > TABLE_COLUMNS:
        warnings.append(
            f"{where}.columns: ada {len(columns)} kolom. Pakai paling banyak "
            f"{TABLE_COLUMNS} kolom, satu pertanyaan per tabel. Pecah tabelnya, lalu "
            "tulis detailnya sebagai kalimat di bawah tabel."
        )
    _check_units(columns, rows, where, warnings)


def _check_units(columns: list, rows: list, where: str, warnings) -> None:
    bare = [
        (index, columns[column], cell)
        for index, row in enumerate(rows)
        for column, cell in enumerate(row)
        if columns[column].strip().lower() not in ROW_NUMBER_COLUMNS and _bare(cell)
    ]
    if bare:
        index, column, cell = bare[0]
        shown = _number(cell) if _is_number(cell) else cell.strip()
        warnings.append(
            f"{where}: {len(bare)} sel berisi angka tanpa satuan, misalnya "
            f"rows[{index}] kolom '{column}' ({shown}). Tulis satuannya di sel, "
            "misalnya '820 ms' atau '12 pods'. Skor 0 sampai 1 ditulis sebagai persen."
        )
    for column, name in enumerate(columns):
        units = set()
        for row in rows:
            cell = row[column]
            found = (
                NUMERIC_TEXT.fullmatch(cell.strip()) if isinstance(cell, str) else None
            )
            if found and found.group(1):
                units.add(found.group(1))
        if len(units) > 1:
            warnings.append(
                f"{where}.columns '{name}': satuannya campur ({', '.join(sorted(units))}). "
                "Pakai satu satuan dalam satu kolom."
            )


def _bare(cell) -> bool:
    if _is_number(cell):
        return True
    if not isinstance(cell, str):
        return False
    text = cell.strip()
    return bool(BARE_NUMBER.fullmatch(text)) and not ISO_DATE.fullmatch(text)


def _check_figure(figure, where: str, ctx, errors, warnings) -> None:
    if not isinstance(figure, dict) or not _known(figure.get("media"), ctx.media):
        errors.append(
            f'{where}.media: tulis slug dari daftar media, misalnya {{"media": "plot-map"}}.'
        )
        return
    if "caption" in figure:
        _check_text(figure["caption"], f"{where}.caption", ctx, errors, warnings)


def _check_references(references, where: str, ctx, errors) -> None:
    if references is None:
        return
    if not isinstance(references, list):
        errors.append(f"{where}.references: tulis daftar dokumen dan gambar lama.")
        return
    for index, item in enumerate(references):
        place = f"{where}.references[{index}]"
        targets = (
            [k for k in ("file", "media", "url") if k in item]
            if isinstance(item, dict)
            else []
        )
        if len(targets) != 1 or not _filled(item.get("title")):
            errors.append(
                f"{place}: tulis title dan tepat satu dari file (HTML atau PDF), "
                "media (slug gambar atau video), atau url."
            )
            continue
        if "date" in item and not _date(item["date"]):
            errors.append(f"{place}.date: tulis tanggal YYYY-MM-DD.")
        if "note" in item and not _filled(item["note"]):
            errors.append(f"{place}.note: harus berupa teks.")
        if "file" in item:
            problem = _inside(item["file"], ctx.folder, DOCUMENT_KINDS)
            if problem:
                errors.append(
                    f"{place}.file: {problem} Gambar dan video didaftarkan di media, "
                    "lalu disebut dengan 'media'."
                )
        elif "media" in item and not _known(item["media"], ctx.media):
            errors.append(
                f"{place}.media: '{item['media']}' tidak ada di daftar media."
            )
        elif "url" in item and not str(item["url"]).startswith(("https://", "http://")):
            errors.append(f"{place}.url: tulis alamat yang diawali https://.")


def _check_history(history, where: str, errors, warnings) -> None:
    if not history:
        warnings.append(
            f'{where}: catat perubahan halaman, misalnya [{{"date": "2026-12-20", '
            '"change": "First version."}].'
        )
        return
    if not isinstance(history, list) or not all(
        isinstance(h, dict) and _date(h.get("date")) and _filled(h.get("change"))
        for h in history
    ):
        errors.append(f"{where}: setiap isian berisi date (YYYY-MM-DD) dan change.")


def _check_groups(pages: list, warnings) -> None:
    seen: set = set()
    last = None
    for index, page in enumerate(pages):
        group = page.get("group") if isinstance(page, dict) else None
        if not isinstance(group, str):
            group = None
        if group is not None and group != last and group in seen:
            warnings.append(
                f"pages[{index}].group: halaman grup '{group}' tidak berdampingan. "
                "Letakkan semua halaman satu grup berurutan."
            )
        if group is not None:
            seen.add(group)
        last = group


def _check_glossary(glossary, pages: list, slugs: list, errors, warnings) -> None:
    if glossary is None:
        return
    if not isinstance(glossary, list):
        errors.append("glossary: tulis daftar istilah.")
        return
    texts = {
        slug: _page_text(page).lower()
        for slug, page in zip(slugs, pages)
        if isinstance(page, dict) and slug
    }
    seen = set()
    for index, item in enumerate(glossary):
        where = f"glossary[{index}]"
        if not isinstance(item, dict) or not _filled(item.get("term")):
            errors.append(f"{where}.term: tulis istilahnya.")
            continue
        term = item["term"]
        if not _filled(item.get("meaning")):
            errors.append(
                f"{where}.meaning: tulis arti '{term}' dengan kata sehari-hari."
            )
        for key, hint in (
            ("comparison", "perbandingan sehari-hari"),
            ("example", "contoh di sistem ini"),
        ):
            if not _filled(item.get(key)):
                warnings.append(f"{where}.{key}: tulis {hint} untuk '{term}'.")
        for key in ("meaning", "comparison", "example"):
            if _filled(item.get(key)):
                _prose(item[key], f"{where}.{key}", warnings)
        page = item.get("page")
        if not _known(page, texts):
            errors.append(f"{where}.page: '{page}' bukan slug halaman.")
            continue
        if (page, term.lower()) in seen:
            warnings.append(f"{where}: '{term}' sudah ada untuk halaman '{page}'.")
        seen.add((page, term.lower()))
        if term.lower() not in texts[page]:
            warnings.append(
                f"{where}: '{term}' tidak muncul di halaman '{page}'. Pindahkan ke "
                "halaman yang memakainya, atau hapus."
            )


def _page_text(page: dict) -> str:
    """Semua teks halaman dalam satu baris, untuk pencarian dan cek istilah."""
    parts = [page.get("title"), page.get("lead"), *_items_of(page.get("summary"))]
    for section in _list(page.get("sections")):
        if not isinstance(section, dict):
            continue
        parts.append(section.get("title"))
        for block in _list(section.get("blocks")):
            kind = _kind(block)
            if kind is not None:
                parts.extend(KINDS[kind].text(block[kind]))
    return _plain(" ".join(p for p in parts if isinstance(p, str)))


def _text_of(value) -> list:
    return [value] if isinstance(value, str) else []


def _items_of(value) -> list:
    return [v for v in value if isinstance(v, str)] if isinstance(value, list) else []


def _table_text(table) -> list:
    if not isinstance(table, dict):
        return []
    cells = [table.get("title"), *_list(table.get("columns"))]
    for row in _list(table.get("rows")):
        cells.extend(_list(row))
    return [str(c) for c in cells if isinstance(c, str) or _is_number(c)]


def _figure_text(figure) -> list:
    return _text_of(figure.get("caption")) if isinstance(figure, dict) else []


# ---------------------------------------------------------------------------
# Menyusun blok
# ---------------------------------------------------------------------------


def inline(text: str) -> str:
    """HTML untuk teks dengan **tebal**, `kode`, dan [tautan](alamat) yang aman."""
    out, last = [], 0
    for found in INLINE.finditer(text):
        out.append(escape(text[last : found.start()]))
        bold, code, label, target = found.groups()
        if bold is not None:
            out.append(f"<b>{escape(bold)}</b>")
        elif code is not None:
            out.append(f"<code>{escape(code)}</code>")
        elif SAFE_LINK.fullmatch(target):
            out.append(f'<a href="{escape(target)}">{escape(label)}</a>')
        else:
            out.append(escape(found.group(0)))
        last = found.end()
    out.append(escape(text[last:]))
    return "".join(out)


def _number(value) -> str:
    if isinstance(value, int) or float(value).is_integer():
        return f"{int(value):,}"
    return f"{value:,.2f}".rstrip("0").rstrip(".")


def _render_p(value, ctx) -> str:
    return f"<p>{inline(value)}</p>"


def _render_list(value, ctx) -> str:
    return "<ul>" + "".join(f"<li>{inline(v)}</li>" for v in value) + "</ul>"


def _render_steps(value, ctx) -> str:
    return "<ol>" + "".join(f"<li>{inline(v)}</li>" for v in value) + "</ol>"


def _render_note(value, ctx) -> str:
    return f'<p class="note">{inline(value)}</p>'


def _render_warn(value, ctx) -> str:
    return f'<p class="warn"><span class="lbl">Warning:</span> {inline(value)}</p>'


def _render_code(value, ctx) -> str:
    return f"<pre><code>{escape(value)}</code></pre>"


def _render_table(table, ctx) -> str:
    columns, rows = table["columns"], table["rows"]
    numeric = [
        any(c is not None for c in cells)
        and all(
            c is None
            or _is_number(c)
            or (isinstance(c, str) and STARTS_WITH_NUMBER.match(c))
            for c in cells
        )
        for cells in zip(*rows)
    ]
    head = "".join(
        f'<th scope="col"{_right(numeric[i])}>{inline(c)}</th>'
        for i, c in enumerate(columns)
    )
    body = "".join(
        "<tr>"
        + "".join(f"<td{_right(numeric[i])}>{_cell(c)}</td>" for i, c in enumerate(row))
        + "</tr>"
        for row in rows
    )
    caption = (
        f"<caption>{inline(table['title'])}</caption>" if table.get("title") else ""
    )
    live = table.get("live")
    read = (
        f'<p class="src">Live numbers, read from {escape(live["source"])} at '
        f'{escape(live["read_at"])}.</p>'
        if live
        else ""
    )
    return (
        f'<div class="wrap"><table>{caption}<thead><tr>{head}</tr></thead>'
        f"<tbody>{body}</tbody></table></div>{read}"
    )


def _right(numeric: bool) -> str:
    return ' class="n"' if numeric else ""


def _cell(value) -> str:
    if value is None:
        return ""
    return _number(value) if _is_number(value) else inline(value)


def _render_figure(figure, ctx) -> str:
    item = ctx.media[figure["media"]]
    page = ctx.href(ctx.out / "media" / f"{item['slug']}.html")
    caption = inline(figure.get("caption") or item["title"])
    return (
        f"<figure>{_shown(item, ctx)}<figcaption>{caption} "
        f'<a href="{page}">About this {MEDIA_KINDS[_suffix(item)].lower()}</a>'
        "</figcaption></figure>"
    )


def _suffix(item: dict) -> str:
    return Path(item["file"]).suffix.lower()


def _shown(item: dict, ctx) -> str:
    src = ctx.href(ctx.folder / item["file"])
    if MEDIA_KINDS[_suffix(item)] == "Video":
        return f'<video controls preload="metadata" src="{src}"></video>'
    return f'<img src="{src}" alt="{escape(item["visible"])}" loading="lazy">'


def _thumb(item: dict, ctx) -> str:
    if MEDIA_KINDS[_suffix(item)] == "Video":
        return '<span class="thumb video" aria-hidden="true">Video</span>'
    src = ctx.href(ctx.folder / item["file"])
    return f'<img class="thumb" src="{src}" alt="" loading="lazy">'


KINDS: dict[str, Kind] = {
    "p": Kind(_check_text, _render_p, _text_of),
    "list": Kind(_check_items, _render_list, _items_of),
    "steps": Kind(_check_items, _render_steps, _items_of),
    "note": Kind(_check_text, _render_note, _text_of),
    "warn": Kind(_check_text, _render_warn, _text_of),
    "code": Kind(_check_code, _render_code, _text_of),
    "table": Kind(_check_table, _render_table, _table_text),
    "figure": Kind(_check_figure, _render_figure, _figure_text),
    "flow": Kind(
        diagrams.check_flow,
        diagrams.render_flow,
        diagrams.flow_text,
        diagrams.FLOW_SCRIPT,
    ),
    "topology": Kind(
        diagrams.check_topology, diagrams.render_topology, diagrams.topology_text
    ),
    "simulator": Kind(
        simulator.check_simulator,
        simulator.render_simulator,
        simulator.simulator_text,
        simulator.SIM_SCRIPT,
    ),
}


# ---------------------------------------------------------------------------
# Menyusun halaman
# ---------------------------------------------------------------------------


@dataclass
class Plan:
    """Semua yang dibutuhkan untuk menulis dokumen induk, beserta hasil pemeriksaan."""

    spec: dict
    folder: Path
    out: Path
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    fresh: dict = field(default_factory=dict)
    team: list = field(default_factory=list)
    local: list = field(default_factory=list)
    media: dict = field(default_factory=dict)


def prepare(spec, folder: Path, out: Path | None = None, fetch: bool = False) -> Plan:
    """Periksa isi, umur halaman, dan folder library tanpa menulis file."""
    folder = folder.resolve()
    out = (out or folder).resolve()
    errors, warnings = check_spec(spec, folder)
    plan = Plan(spec, folder, out, errors, warnings)
    if errors:
        return plan
    for name in _foreign_files(spec, out):
        errors.append(
            f"{name} sudah ada di folder hasil dan bukan buatan build_handbook.py. "
            "Pindahkan file itu, atau pakai -o untuk folder hasil lain."
        )
    if errors:
        return plan
    plan.media = {item["slug"]: item for item in spec.get("media") or []}
    plan.fresh = library.freshness(spec, folder, fetch)
    warnings.extend(_freshness_warnings(spec, plan.fresh))
    shelf = spec.get("library") or {}
    skip = _generated(spec, out)
    plan.team, missing = library.scan_library(shelf.get("team") or [], folder, skip)
    warnings.extend(
        f"library.team: folder '{name}' tidak ditemukan." for name in missing
    )
    if shelf.get("local"):
        plan.local, missing = library.scan_library(shelf["local"], folder, skip)
        warnings.extend(
            f"library.local: folder '{name}' tidak ditemukan." for name in missing
        )
        if library.is_ignored(out / "index-local.html") is False:
            warnings.append(
                "index-local.html belum ada di .gitignore. Tambahkan baris "
                "index-local.html supaya daftar laporan pribadi tidak ikut ter-commit."
            )
    if not library.in_git(out):
        warnings.append(
            "folder hasil tidak berada di repository git, jadi versi lama halaman "
            "tidak diarsipkan."
        )
    return plan


def _freshness_warnings(spec: dict, fresh: dict) -> list[str]:
    warnings = []
    for index, page in enumerate(spec["pages"]):
        where = f"pages[{index}] '{page['slug']}'"
        for entry in fresh[page["slug"]]:
            if entry.state == "behind":
                paths = f" di {', '.join(entry.paths)}" if entry.paths else ""
                warnings.append(
                    f"{where}: {entry.ref} di repo {entry.repo} punya {entry.newer} "
                    f"commit baru{paths} sejak {entry.commit[:7]}. Perbarui halamannya, "
                    "lalu ganti describes.commit."
                )
            elif entry.state == "unknown":
                detail = f": {entry.detail}" if entry.detail else ""
                warnings.append(
                    f"{where}: commit {entry.commit[:7]} di repo {entry.repo} tidak "
                    f"bisa diperiksa, karena {REASON_WARNING[entry.reason]}{detail}."
                )
    return warnings


def _generated(spec: dict, out: Path) -> set[Path]:
    names = ["index.html", "index-local.html", "glossary.html", "media", "archive"]
    names += [f"{page['slug']}.html" for page in spec["pages"]]
    return {out / name for name in names}


def _foreign_files(spec: dict, out: Path) -> list[str]:
    """File HTML di folder hasil yang akan ditimpa, tetapi bukan buatan skrip ini."""
    names = ["index.html", "glossary.html"]
    names += [f"{page['slug']}.html" for page in spec["pages"]]
    names += [f"media/{item['slug']}.html" for item in spec.get("media") or []]
    if (spec.get("library") or {}).get("local"):
        names.append("index-local.html")
    found = []
    for name in names:
        path = out / name
        if path.is_file():
            with open(path, encoding="utf-8", errors="replace") as handle:
                if GENERATOR not in handle.read(4096):
                    found.append(name)
    return found


def page_hash(page: dict) -> str:
    """Sidik isi halaman. Arsip hanya dibuat jika sidik versi yang di-commit berbeda."""
    text = json.dumps(page, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def write_site(plan: Plan) -> list[Path]:
    """Arsipkan versi lama yang berubah, lalu tulis semua halaman. Mengembalikan file."""
    plan.out.mkdir(parents=True, exist_ok=True)
    hashes = {page["slug"]: page_hash(page) for page in plan.spec["pages"]}
    written = library.archive(plan.out, plan.spec["pages"], hashes)
    versions = library.read_versions(plan.out)
    for name, text in render_site(plan, hashes, versions).items():
        path = plan.out / name
        path.parent.mkdir(parents=True, exist_ok=True)
        library.write(path, text)
        written.append(path)
    return written


def render_site(plan: Plan, hashes: dict, versions: dict) -> dict[str, str]:
    """Nama file ke isi HTML untuk semua halaman dokumen induk."""
    spec = plan.spec
    terms: dict[str, list] = {}
    for item in spec.get("glossary") or []:
        terms.setdefault(item["page"], []).append(item)
    files = {}
    for number, page in enumerate(spec["pages"], 1):
        files[f"{page['slug']}.html"] = render_page(
            plan,
            page,
            number,
            hashes[page["slug"]],
            versions.get(page["slug"], []),
            terms,
        )
    files["index.html"] = render_index(plan, local=False)
    if (spec.get("library") or {}).get("local"):
        files["index-local.html"] = render_index(plan, local=True)
    files["glossary.html"] = render_glossary(plan, terms)
    for slug, item in plan.media.items():
        files[f"media/{slug}.html"] = render_media(plan, item)
    return files


def _document(
    spec: dict, title: str, body: str, head: str = "", script: str = ""
) -> str:
    return (
        f'<!doctype html><html lang="{escape(spec.get("lang") or "en")}"><head>'
        f'<meta charset="utf-8">{GENERATOR}<meta name="viewport" '
        f'content="width=device-width,initial-scale=1">{head}<title>{escape(title)}'
        f"</title><style>{CSS}</style></head><body>{body}{script}</body></html>\n"
    )


def _cover(
    kicker: list[str],
    title: str,
    lead: str,
    first: str | None,
    counts: list[str],
    contents: list[tuple[str, str]],
) -> str:
    """Sampul gelap gaya deck: kicker, judul, kalimat pembuka, chip, lalu kartu isi.

    `lead` sudah berupa HTML dari inline(), teks lainnya di-escape di sini. Chip
    putih berisi `first`, biasanya tanggal. Kartu Contents hanya dibuat jika
    halaman punya judul bagian untuk ditaut.
    """
    marks = "".join(f"<span>{escape(part)}</span>" for part in kicker)
    sub = f'<p class="dk-sub">{lead}</p>' if lead else ""
    chips = [f'<span class="dk-chip">{escape(first)}</span>'] if first else []
    chips += [f'<span class="dk-chip g">{escape(text)}</span>' for text in counts]
    toc = ""
    if contents:
        items = "".join(
            f'<li><a href="{href}">{escape(text)}</a></li>' for href, text in contents
        )
        toc = (
            '<nav class="dk-toc" aria-label="Contents"><p class="t">Contents</p>'
            f"<ol>{items}</ol></nav>"
        )
    return (
        f'<header class="dk-cover"><div class="dk-cl"><p class="dk-ck">{marks}</p>'
        f'<h1 class="dk-h">{escape(title)}</h1>{sub}'
        f'<div class="dk-chips">{"".join(chips)}</div></div>{toc}</header>'
    )


def _count(number: int, word: str) -> str:
    return f"{number} {word}{'' if number == 1 else 's'}"


def render_page(plan: Plan, page, number: int, sign: str, versions, terms) -> str:
    """Satu halaman bernomor dengan urutan baca yang tetap."""
    spec = plan.spec
    pages = spec["pages"]
    before = pages[number - 2] if number > 1 else None
    after = pages[number] if number < len(pages) else None
    ctx = Context(plan.folder, plan.out, plan.out, plan.media)
    as_of = page.get("as_of") or spec["as_of"]
    fresh = plan.fresh.get(page["slug"], [])
    sections = "".join(
        f'<section id="s-{n}"><h2>{n}. {escape(s["title"])}</h2>'
        + "".join(_block(b, ctx) for b in s["blocks"])
        + "</section>"
        for n, s in enumerate(page["sections"], 1)
    )
    appendix = _appendix(page, versions, ctx)
    words = len(terms.get(page["slug"], []))
    kicker = [f"Page {number} of {len(pages)}"]
    if page.get("group"):
        kicker.append(page["group"])
    counts = [_count(len(page["sections"]), "section")]
    if words:
        counts.append(f"{_count(words, 'word')} explained")
    contents = [
        (f"#s-{n}", f"{n}. {s['title']}") for n, s in enumerate(page["sections"], 1)
    ]
    if appendix:
        contents.append(("#appendix", f"A. {APPENDIX}"))
    if page.get("history"):
        contents.append(("#history", "Change history"))
    body = "".join(
        [
            _top(number, len(pages), before, after),
            _cover(
                kicker,
                page["title"],
                inline(page["lead"]),
                f"As of {as_of}",
                counts,
                contents,
            ),
            '<section class="short" aria-labelledby="short"><h2 id="short">In short'
            "</h2><ul>"
            + "".join(f"<li>{inline(s)}</li>" for s in page["summary"])
            + "</ul></section>",
            _stale(fresh),
            _path(page, bool(appendix)),
            _about(page, as_of, fresh, words),
            sections,
            appendix,
            _history(page.get("history") or []),
            _pager(before, after),
            FOOT,
        ]
    )
    head = (
        f'<meta name="description" content="{escape(_plain(page["lead"]))}">'
        f'<meta name="date" content="{as_of}">'
        f'<meta name="handbook-hash" content="{sign}">'
        f'<meta name="handbook-as-of" content="{as_of}">'
        + "".join(f"<style>{style}</style>" for style in ctx.styles)
    )
    script = "".join(f"<script>{s}</script>" for s in ctx.scripts)
    return _document(spec, f"{page['title']} | {spec['title']}", body, head, script)


def _block(block: dict, ctx) -> str:
    kind, value = next(iter(block.items()))
    found = KINDS[kind]
    if found.script and found.script not in ctx.scripts:
        ctx.scripts.append(found.script)
    return found.render(value, ctx)


def _top(number: int, total: int, before, after) -> str:
    steps = ""
    if before:
        steps += f'<a rel="prev" href="{before["slug"]}.html">Previous</a>'
    if after:
        steps += f'<a rel="next" href="{after["slug"]}.html">Next</a>'
    return (
        '<nav class="top" aria-label="Pages"><a href="index.html">All documents</a>'
        f'<span class="count">Page {number} of {total}</span>'
        f'<span class="step">{steps}</span></nav>'
    )


def _written(entry) -> str:
    where = f" in {', '.join(entry.paths)}" if entry.paths else ""
    head = f"{escape(entry.repo)} at <code>{entry.commit[:7]}</code>{escape(where)}"
    ref = escape(entry.ref)
    if entry.state == "current":
        return f"{head}: no newer commits on {ref}."
    if entry.state == "behind":
        plural = "s" if entry.newer != 1 else ""
        return f"{head}: {ref} has {entry.newer} newer commit{plural} since then."
    return f"{head}: not checked, because {REASON_TEXT[entry.reason]}."


def _stale(fresh: list) -> str:
    behind = [entry for entry in fresh if entry.state == "behind"]
    if not behind:
        return ""
    items = "".join(f"<li>{_written(entry)}</li>" for entry in behind)
    return (
        '<div class="stale" role="note"><p><strong>This page may be out of date.'
        "</strong> The code it describes has changed since it was written. Check "
        f"these changes before you rely on it.</p><ul>{items}</ul></div>"
    )


def _path(page: dict, appendix: bool) -> str:
    links = [
        f'<a href="#s-{n}"><b>{n}</b> {escape(s["title"])}</a>'
        for n, s in enumerate(page["sections"], 1)
    ]
    if appendix:
        links.append(f'<a href="#appendix"><b>A</b> {APPENDIX}</a>')
    return (
        '<nav class="path" aria-label="Read in this order"><span class="lbl">Read in '
        f'this order</span>{"".join(links)}</nav>'
    )


def _about(page: dict, as_of: str, fresh: list, words: int) -> str:
    rows = [("As of", escape(as_of))]
    if page.get("scope"):
        rows.append(("Scope", inline(page["scope"])))
    written = "<br>".join(_written(entry) for entry in fresh)
    rows.append(("Written from", written or "Not linked to a commit."))
    sources = page.get("sources") or []
    rows.append(
        (
            "Sources",
            (
                "<ul>" + "".join(f"<li>{inline(s)}</li>" for s in sources) + "</ul>"
                if sources
                else "Not listed."
            ),
        )
    )
    plural = "s" if words != 1 else ""
    rows.append(
        (
            "Words",
            (
                f'<a href="glossary.html#g-{page["slug"]}">{words} word{plural} explained '
                "in the glossary</a>"
                if words
                else "No new words on this page."
            ),
        )
    )
    facts = "".join(f"<dt>{name}</dt><dd>{value}</dd>" for name, value in rows)
    return (
        '<details class="about"><summary>About this page: date, sources, how current '
        f'it is</summary><dl class="facts">{facts}</dl></details>'
    )


def _appendix(page: dict, versions: list, ctx) -> str:
    older = "".join(
        f'<li><a href="{escape(quote(str(v.get("file", "")), safe="/"))}">Version as of '
        f'{escape(str(v.get("as_of", "")))}</a></li>'
        for v in versions
    )
    refs = "".join(_reference(item, ctx) for item in page.get("references") or [])
    if not older and not refs:
        return ""
    first = (
        f"<ul>{older}</ul>"
        if older
        else "<p>No earlier versions yet. When a committed version of this page "
        "changes, the old one is copied here.</p>"
    )
    second = (
        f'<ul class="list">{refs}</ul>'
        if refs
        else "<p>No earlier documents or pictures.</p>"
    )
    return (
        f'<section id="appendix"><h2>A. {APPENDIX}</h2>'
        f"<h3>A.1 Earlier versions of this page</h3>{first}"
        f"<h3>A.2 Earlier documents and pictures</h3>{second}</section>"
    )


def _reference(item: dict, ctx) -> str:
    date = f'<p class="meta">{escape(item["date"])}</p>' if item.get("date") else ""
    note = f"<p>{inline(item['note'])}</p>" if item.get("note") else ""
    title = escape(item["title"])
    if "media" in item:
        found = ctx.media[item["media"]]
        href = ctx.href(ctx.out / "media" / f"{found['slug']}.html")
        return f'<li><a href="{href}">{_thumb(found, ctx)}{title}</a>{date}{note}</li>'
    if "file" in item:
        href = ctx.href(ctx.folder / item["file"])
        kind = (
            ' <span class="kind">PDF</span>'
            if item["file"].lower().endswith(".pdf")
            else ""
        )
        return f'<li><a href="{href}">{title}</a>{kind}{date}{note}</li>'
    return f'<li><a href="{escape(item["url"])}">{title}</a>{date}{note}</li>'


def _history(history: list) -> str:
    if not history:
        return ""
    items = "".join(
        f'<li><time datetime="{h["date"]}">{h["date"]}</time>{inline(h["change"])}</li>'
        for h in sorted(history, key=lambda h: h["date"], reverse=True)
    )
    return f'<section id="history"><h2>Change history</h2><ul class="history">{items}</ul></section>'


def _pager(before, after) -> str:
    parts = []
    if before:
        parts.append(
            f'<a rel="prev" href="{before["slug"]}.html"><span>Previous</span>'
            f"{escape(before['title'])}</a>"
        )
    parts.append('<a href="index.html"><span>Index</span>All documents</a>')
    if after:
        parts.append(
            f'<a rel="next" href="{after["slug"]}.html"><span>Next</span>'
            f"{escape(after['title'])}</a>"
        )
    return f'<nav class="pager" aria-label="More pages">{"".join(parts)}</nav>'


def render_index(plan: Plan, local: bool) -> str:
    """Dokumen induk: halaman, laporan, gambar dan video, istilah, dan umur halaman."""
    spec = plan.spec
    ctx = Context(plan.folder, plan.out, plan.out, plan.media)
    reports = len(plan.team) + (len(plan.local) if local else 0)
    kinds = [MEDIA_KINDS[_suffix(item)] for item in plan.media.values()]
    words = len(spec.get("glossary") or [])
    counts = [_count(len(spec["pages"]), "page"), _count(reports, "report")]
    counts += [
        _count(kinds.count(kind), kind.lower())
        for kind in ("Picture", "Video")
        if kind in kinds
    ]
    if words:
        counts.append(_count(words, "word"))
    sections = [
        ("pages", "Read in this order", _index_pages(spec)),
        ("reports", "Reports", _index_reports(plan, local, ctx)),
        ("media", "Pictures and videos", _index_media(plan, ctx)),
        ("words", "Words", _index_words(spec)),
        ("fresh", "How current each page is", _index_fresh(plan)),
    ]
    parts = [
        _cover(
            ["Handbook", "Local copy"] if local else ["Handbook"],
            spec["title"],
            inline(spec["about"]) if spec.get("about") else "",
            f"As of {spec['as_of']}",
            counts,
            [(f"#{anchor}", title) for anchor, title, html in sections if html],
        )
    ]
    if local:
        parts.append(
            '<p class="note">This copy also lists your own reports. It is meant for '
            "this computer only, so keep index-local.html out of git.</p>"
        )
    parts.append(_find("Find a document", "Words from a title, a topic, or the text"))
    parts += [html for _, _, html in sections]
    parts.append(FOOT)
    return _document(
        spec, spec["title"], "".join(parts), "", f"<script>{SEARCH}</script>"
    )


def _find(label: str, hint: str) -> str:
    return (
        f'<div class="find"><label for="find">{label}</label><input id="find" '
        f'type="search" placeholder="{hint}" autocomplete="off"></div>'
        '<p id="none" class="meta" hidden>Nothing matches these words.</p>'
    )


def _index_pages(spec: dict) -> str:
    groups: list = []
    for number, page in enumerate(spec["pages"], 1):
        group = page.get("group") or ""
        if not groups or groups[-1][0] != group:
            groups.append((group, []))
        search = " ".join([group, _page_text(page)]).lower()[:SEARCH_CHARS]
        groups[-1][1].append(
            f'<li data-search="{escape(search)}"><a href="{page["slug"]}.html">'
            f'<span class="num">{number}</span>{escape(page["title"])}</a>'
            f"<p>{inline(page['lead'])}</p></li>"
        )
    body = "".join(
        "<div data-group>"
        + (f"<h3>{escape(group)}</h3>" if group else "")
        + f'<ul class="list">{"".join(items)}</ul></div>'
        for group, items in groups
    )
    return f'<section id="pages"><h2>Read in this order</h2>{body}</section>'


def _index_reports(plan: Plan, local: bool, ctx) -> str:
    shelf = plan.spec.get("library") or {}
    if not shelf.get("team") and not (local and shelf.get("local")):
        return ""
    groups = [("Team reports", plan.team)]
    if local:
        groups.append(("My reports, only in this copy", plan.local))
    body = ""
    for name, documents in groups:
        if documents:
            items = "".join(_document_item(doc, ctx) for doc in documents)
            body += (
                f'<div data-group><h3>{name}</h3><ul class="list">{items}</ul></div>'
            )
        else:
            body += (
                f"<h3>{name}</h3><p>No HTML or PDF reports in these folders yet.</p>"
            )
    return f'<section id="reports"><h2>Reports</h2>{body}</section>'


def _document_item(doc, ctx) -> str:
    kind = ' <span class="kind">PDF</span>' if doc.kind == "PDF" else ""
    pdf = f' <a class="kind" href="{ctx.href(doc.pdf)}">PDF</a>' if doc.pdf else ""
    facts = escape(doc.topic) + (f", {escape(doc.date)}" if doc.date else "")
    snippet = f"<p>{escape(doc.snippet)}</p>" if doc.snippet else ""
    return (
        f'<li data-search="{escape(doc.search)}"><a href="{ctx.href(doc.path)}">'
        f'{escape(doc.title)}</a>{kind}{pdf}<p class="meta">{facts}</p>{snippet}</li>'
    )


def _index_media(plan: Plan, ctx) -> str:
    if not plan.media:
        return ""
    items = ""
    for slug, item in plan.media.items():
        search = " ".join(
            [item["title"], item["purpose"], item["visible"], item["used_when"]]
        ).lower()
        items += (
            f'<li data-search="{escape(search)}"><a href="media/{slug}.html">'
            f"{_thumb(item, ctx)}{escape(item['title'])}</a>"
            f"<p>{inline(item['purpose'])}</p></li>"
        )
    return (
        '<section id="media"><h2>Pictures and videos</h2><div data-group>'
        f'<ul class="list">{items}</ul></div></section>'
    )


def _index_words(spec: dict) -> str:
    count = len(spec.get("glossary") or [])
    if not count:
        return ""
    plural = "s" if count != 1 else ""
    return (
        '<section id="words"><h2>Words</h2><p><a href="glossary.html">'
        f"{count} word{plural} for beginners</a>, grouped by the page that uses "
        "them.</p></section>"
    )


def _index_fresh(plan: Plan) -> str:
    if not any(plan.fresh.values()):
        return ""
    rows = ""
    for number, page in enumerate(plan.spec["pages"], 1):
        entries = plan.fresh.get(page["slug"], [])
        written = "<br>".join(
            f"{escape(e.repo)} at <code>{e.commit[:7]}</code>" for e in entries
        )
        state = "<br>".join(_state(e) for e in entries)
        rows += (
            f'<tr><td><a href="{page["slug"]}.html">{number}. {escape(page["title"])}'
            f"</a></td><td>{written or 'Not linked to a commit'}</td>"
            f"<td>{state or 'Not checked'}</td></tr>"
        )
    return (
        '<section id="fresh"><h2>How current each page is</h2><div class="wrap">'
        "<table><caption>Each page against the commit it describes</caption><thead>"
        '<tr><th scope="col">Page</th><th scope="col">Written from</th>'
        f'<th scope="col">State</th></tr></thead><tbody>{rows}</tbody></table></div>'
        "</section>"
    )


def _state(entry) -> str:
    if entry.state == "current":
        return "Current"
    if entry.state == "behind":
        plural = "s" if entry.newer != 1 else ""
        return (
            f'<span class="late">Out of date: {entry.newer} newer commit{plural}</span>'
        )
    return f"Not checked: {REASON_TEXT[entry.reason]}"


def render_glossary(plan: Plan, terms: dict) -> str:
    """Istilah untuk pemula, dikelompokkan per halaman yang memakainya."""
    spec = plan.spec
    used = [
        (number, page)
        for number, page in enumerate(spec["pages"], 1)
        if terms.get(page["slug"])
    ]
    parts = [
        '<nav class="top" aria-label="Pages"><a href="index.html">All documents</a></nav>',
        _cover(
            ["Glossary"],
            f"Words used in {spec['title']}",
            "Each word has a plain meaning, an everyday comparison, and an example "
            "from this system.",
            f"As of {spec['as_of']}",
            [
                _count(sum(len(terms[page["slug"]]) for _, page in used), "word"),
                f"from {_count(len(used), 'page')}",
            ],
            [
                (f"#g-{page['slug']}", f"Page {number}. {page['title']}")
                for number, page in used
            ],
        ),
        _find("Find a word", "A word or part of its meaning"),
    ]
    for number, page in enumerate(spec["pages"], 1):
        items = terms.get(page["slug"]) or []
        if not items:
            continue
        entries = "".join(_term(item) for item in items)
        parts.append(
            f'<section id="g-{page["slug"]}" data-group><h2>Page {number}. '
            f"{escape(page['title'])}</h2>{entries}"
            f'<p><a href="{page["slug"]}.html">Back to page {number}</a></p></section>'
        )
    if not terms:
        parts.append("<p>No words yet.</p>")
    parts.append(FOOT)
    return _document(
        spec,
        f"Words | {spec['title']}",
        "".join(parts),
        "",
        f"<script>{SEARCH}</script>",
    )


def _term(item: dict) -> str:
    keys = ("term", "meaning", "comparison", "example")
    search = " ".join(item[key] for key in keys if _filled(item.get(key))).lower()
    extra = ""
    for key, label in (
        ("comparison", "Everyday comparison"),
        ("example", "In this system"),
    ):
        if _filled(item.get(key)):
            extra += f'<p><span class="lbl">{label}:</span> {inline(item[key])}</p>'
    return (
        f'<div class="term" data-search="{escape(search)}"><h3>{escape(item["term"])}'
        f"</h3><p>{inline(item['meaning'])}</p>{extra}</div>"
    )


def render_media(plan: Plan, item: dict) -> str:
    """Halaman untuk satu gambar atau video: untuk apa, apa isinya, kapan dipakai."""
    spec = plan.spec
    ctx = Context(plan.folder, plan.out, plan.out / "media", plan.media)
    kind = MEDIA_KINDS[_suffix(item)]
    used = [
        f'<a href="../{page["slug"]}.html">{escape(page["title"])}</a>'
        for page in spec["pages"]
        if item["slug"] in _media_used(page)
    ]
    rows = [
        ("What it is for", inline(item["purpose"])),
        ("What you can see", inline(item["visible"])),
        ("When it is used", inline(item["used_when"])),
    ]
    if item.get("date"):
        rows.append(("Date", escape(item["date"])))
    src = ctx.href(plan.folder / item["file"])
    rows.append(("File", f'<a href="{src}">{escape(item["file"])}</a>'))
    rows.append(("Used on", ", ".join(used) or "Not used on a page yet."))
    facts = "".join(f"<dt>{name}</dt><dd>{value}</dd>" for name, value in rows)
    body = (
        '<nav class="top" aria-label="Pages"><a href="../index.html">All documents</a>'
        "</nav>"
        + _cover(
            [kind],
            item["title"],
            "",
            item.get("date"),
            [f"Used on {_count(len(used), 'page')}"],
            [],
        )
        + f'<figure class="media">{_shown(item, ctx)}</figure>'
        f'<dl class="facts">{facts}</dl>{FOOT}'
    )
    head = f'<meta name="description" content="{escape(_plain(item["purpose"]))}">'
    return _document(spec, f"{item['title']} | {spec['title']}", body, head)


def _media_used(page: dict) -> set[str]:
    used = {ref["media"] for ref in page.get("references") or [] if "media" in ref}
    for section in page["sections"]:
        for block in section["blocks"]:
            if "figure" in block:
                used.add(block["figure"]["media"])
    return used


# ---------------------------------------------------------------------------
# Baris perintah
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Membangun dokumen induk sistem dari handbook.json."
    )
    parser.add_argument("source", type=Path, help="file handbook.json")
    parser.add_argument(
        "-o", "--output", type=Path, help="folder hasil (bawaan: folder handbook.json)"
    )
    parser.add_argument(
        "--periksa", action="store_true", help="hanya memeriksa isi, tanpa menulis file"
    )
    parser.add_argument(
        "--strict", action="store_true", help="peringatan juga menggagalkan build"
    )
    parser.add_argument(
        "--fetch",
        action="store_true",
        help="git fetch dulu, lalu bandingkan commit dengan origin/<cabang>",
    )
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        spec = json.loads(args.source.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        print(f"GAGAL      {args.source} tidak bisa dibaca: {error}")
        return 2
    plan = prepare(spec, args.source.resolve().parent, args.output, fetch=args.fetch)
    for warning in plan.warnings:
        print(f"PERINGATAN {warning}")
    for problem in plan.errors:
        print(f"GAGAL      {problem}")
    if plan.errors:
        return 1
    if args.strict and plan.warnings:
        print(f"GAGAL      --strict: ada {len(plan.warnings)} peringatan.")
        return 1
    if args.periksa:
        print("LOLOS")
        return 0
    for path in write_site(plan):
        print(f"OK         {path} ({max(1, path.stat().st_size // 1024)} KB)")
    return 0


# ---------------------------------------------------------------------------
# Gaya dan skrip halaman
# ---------------------------------------------------------------------------

LIGHT = (
    "color-scheme:light;--surface:#fff;--panel:#f4f6f8;--text-1:#1a1d21;"
    "--text-2:#59626b;--border:#d6dbe1;--accent:#1f6fc5;--accent-soft:#e6effa;"
    "--warn:#8a5000;--warn-line:#d08a1c;--warn-soft:#fff4e0;--edge:#8693a0"
)
DARK = (
    "color-scheme:dark;--surface:#16181b;--panel:#1f2327;--text-1:#eceff2;"
    "--text-2:#a3abb4;--border:#363c43;--accent:#6aaef5;--accent-soft:#1b2a3c;"
    "--warn:#f2bd5c;--warn-line:#c98a2a;--warn-soft:#2a2113;--edge:#7d8996"
)

# ---------------------------------------------------------------------------
# Tampilan deck
# ---------------------------------------------------------------------------
#
# Warna dan ukuran sampul sama dengan laporan_html, supaya laporan dan
# dokumen induk terlihat satu keluarga. Halaman ini hanya 46rem, jadi
# kartu Contents selalu berada di bawah judul dan tidak terpotong.
#
# Gaya terang hanya berlaku di mode terang dan saat dicetak. Mode gelap
# tetap memakai warnanya sendiri, dan hanya sampulnya yang berubah.

DECK_TEXT_FONT = (
    '"Segoe UI Variable Text","Segoe UI",system-ui,-apple-system,"Noto Sans",sans-serif'
)
DECK_TITLE_FONT = (
    '"Segoe UI Variable Display","Segoe UI",system-ui,-apple-system,sans-serif'
)
DECK_SHADOW = "0 1px 2px rgba(20,22,40,.06),0 6px 18px rgba(20,22,40,.05)"
DECK_COVER = (
    ".dk-cover{display:flex;flex-direction:column;gap:26px;margin:18px 0 26px;"
    "padding:40px 44px 36px;border-radius:14px;color:#fff;line-height:1.45;"
    f"font-family:{DECK_TEXT_FONT};background:#12141f;background-image:"
    "radial-gradient(520px 420px at 86% 14%,rgba(98,74,210,.55),transparent 70%),"
    "radial-gradient(520px 360px at 8% 100%,rgba(40,96,190,.45),transparent 70%),"
    "radial-gradient(480px 300px at 60% 96%,rgba(16,140,110,.30),transparent 70%);"
    "box-shadow:0 2px 12px rgba(0,0,0,.14);-webkit-print-color-adjust:exact;"
    "print-color-adjust:exact}.dk-cl{min-width:0}"
    ".dk-ck{display:flex;flex-wrap:wrap;align-items:center;gap:6px 10px;margin:0;"
    "font-size:10.5px;font-weight:600;letter-spacing:.14em;text-transform:uppercase;"
    "color:#c9cbe0}.dk-ck::before{content:'';flex:none;width:6px;height:6px;"
    "border-radius:50%;background:#5b78ff}"
    ".dk-ck span+span{padding-left:10px;border-left:1px solid rgba(255,255,255,.28)}"
    f".dk-cover .dk-h{{margin:26px 0 0;font-family:{DECK_TITLE_FONT};font-size:36px;"
    "line-height:1.12;font-weight:800;letter-spacing:-.02em;color:#fff;"
    "text-wrap:balance}"
    ".dk-sub{max-width:600px;margin:14px 0 0;font-size:15px;color:#d7d9ea}"
    ".dk-sub a{color:#fff}"
    ".dk-chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:22px}"
    ".dk-chip{padding:6px 11px;border-radius:8px;background:#fff;color:#12131a;"
    "font-size:12px;font-weight:600;font-variant-numeric:tabular-nums}"
    ".dk-chip.g{background:rgba(255,255,255,.12);color:#e7e8f3;font-weight:500}"
    ".dk-toc{padding:14px 16px;border:1px solid rgba(255,255,255,.14);"
    "border-radius:12px;background:rgba(255,255,255,.06)}"
    ".dk-toc .t{margin:0 0 6px;font-size:10px;font-weight:600;letter-spacing:.14em;"
    "text-transform:uppercase;color:#c9cbe0}"
    ".dk-toc ol{margin:0;padding:0;list-style:none}"
    ".dk-toc li{padding:5px 0;border-top:1px solid rgba(255,255,255,.10);"
    "font-size:13px;line-height:1.4}.dk-toc li:first-child{border-top:0}"
    ".dk-toc a{color:#eef0fa;font-weight:500;text-decoration:none}"
    ".dk-toc a:hover,.dk-toc a:focus-visible{text-decoration:underline}"
    "@media (max-width:600px){.dk-cover{gap:22px;padding:30px 24px}"
    ".dk-cover .dk-h{margin-top:22px;font-size:30px}}"
    "@media (max-width:420px){.dk-cover{padding:22px 16px;border-radius:12px}"
    ".dk-cover .dk-h{margin-top:18px;font-size:24px}.dk-toc{padding:10px 12px}}"
)
DECK_LIGHT = (
    ":root{--panel:#fff;--text-1:#12131a;--accent:#2f4fd0;--accent-soft:#e8ebfb}"
    "html{background:#e6e8ef}"
    f"body{{font-family:{DECK_TEXT_FONT};background:#f4f4f8;background-image:"
    "radial-gradient(900px 500px at 100% 0%,#eceaf8 0%,transparent 60%);"
    "background-attachment:fixed}"
    f"h2,h3{{font-family:{DECK_TITLE_FONT};letter-spacing:-.01em}}"
    "h2{font-size:25px;line-height:1.25;margin-top:40px;padding:22px 0 0;"
    "border-top:1px solid #e3e5ec}"
    "h2::before{content:'';display:inline-block;width:7px;height:7px;"
    "margin-right:10px;border-radius:50%;background:#3f5bd9;vertical-align:middle;"
    "position:relative;top:-3px}"
    ".short h2{padding:0;border:0}.short h2::before{content:none}"
    f".short,details.about,.wrap,figure{{background:#fff;border-radius:12px;"
    f"box-shadow:{DECK_SHADOW}}}details.about{{border:0}}"
    "figure{padding:14px 16px}.sim{border-color:#e3e5ec;border-radius:12px}"
    "figure .wrap{box-shadow:none;border:1px solid #e3e5ec}"
    ".wrap caption{padding:12px 14px 8px}.path a{background:#fff}"
    "th{color:#3a3f52;font-size:12.5px;font-weight:600}"
    "td,th{border:0;border-bottom:1px solid #eef0f4}th{border-bottom-color:#e3e5ec}"
    "tr:last-child td{border-bottom:0}td+td,th+th{border-left:1px solid #f1f2f6}"
)
DECK_CSS = (
    f"{DECK_COVER}@media (prefers-color-scheme:light),print{{{DECK_LIGHT}}}"
    "@media print{html,body{background:#fff}.dk-cover{break-after:page;"
    "box-shadow:none}.short,details.about,.wrap,figure{box-shadow:none;"
    "border:1px solid #e3e5ec}}"
)
CSS = (
    ":root{" + LIGHT + "}@media (prefers-color-scheme:dark){:root{" + DARK + "}}"
    "@media print{:root{" + LIGHT + "}}"
    "*{box-sizing:border-box}[hidden]{display:none!important}"
    "body{font-family:system-ui,-apple-system,'Segoe UI',sans-serif;max-width:46rem;"
    "margin:0 auto;padding:12px 18px 40px;color:var(--text-1);"
    "background:var(--surface);line-height:1.6;overflow-wrap:break-word}"
    "a{color:var(--accent)}"
    ".top{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 16px;"
    "font-size:14px;padding:6px 0 10px;border-bottom:1px solid var(--border)}"
    ".top .count{color:var(--text-2);font-variant-numeric:tabular-nums}"
    ".top .step{display:flex;gap:14px;margin-left:auto}"
    ".num{display:inline-block;min-width:1.7em;padding:0 .45em;border-radius:.85em;"
    "background:var(--accent-soft);color:var(--accent);font-weight:650;"
    "text-align:center;font-variant-numeric:tabular-nums}a .num{margin-right:8px}"
    "h2{font-size:21px;line-height:1.3;margin:44px 0 10px}"
    "h3{font-size:17px;line-height:1.35;margin:28px 0 6px}"
    ".short{background:var(--panel);border-radius:12px;padding:12px 20px 14px;"
    "margin:18px 0}.short h2{font-size:14px;color:var(--text-2);margin:0 0 4px}"
    ".short ul{margin:0;padding-left:20px}.short li{margin:5px 0}"
    ".stale{border:2px solid var(--warn-line);background:var(--warn-soft);"
    "border-radius:12px;padding:10px 18px;margin:16px 0}.stale p{margin:0}"
    ".stale strong,.late{color:var(--warn)}.stale ul{margin:6px 0 0;padding-left:20px}"
    ".path{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin:16px 0 6px;"
    "font-size:14px;line-height:1.4}.path .lbl{color:var(--text-2);margin-right:4px}"
    ".path a{display:inline-flex;align-items:baseline;gap:6px;max-width:100%;"
    "padding:3px 11px;border:1px solid var(--border);border-radius:15px;"
    "color:var(--text-1);text-decoration:none}"
    ".path a:hover,.path a:focus-visible{border-color:var(--accent)}"
    ".path b{color:var(--accent);font-variant-numeric:tabular-nums}"
    "details.about{margin:12px 0;border:1px solid var(--border);border-radius:12px;"
    "padding:8px 16px;font-size:14px}details.about summary{cursor:pointer;"
    "color:var(--text-2)}"
    "dl.facts{display:grid;grid-template-columns:max-content minmax(0,1fr);"
    "gap:6px 18px;margin:12px 0 4px}dl.facts dt{font-weight:600}"
    "dl.facts dd{margin:0;overflow-wrap:anywhere}"
    "dl.facts ul{margin:0;padding-left:18px}"
    "@media (max-width:32rem){dl.facts{grid-template-columns:minmax(0,1fr);gap:0}"
    "dl.facts dd{margin-bottom:8px}}"
    ".note{background:var(--panel);border-left:4px solid var(--border);"
    "padding:8px 14px;margin:14px 0}"
    ".warn{background:var(--warn-soft);border-left:4px solid var(--warn-line);"
    "padding:8px 14px;margin:14px 0}.warn .lbl{color:var(--warn)}.lbl{font-weight:650}"
    "pre{background:var(--panel);border-radius:8px;padding:10px 14px;"
    "overflow-x:auto;font-size:13px;line-height:1.5}code{font-size:.92em}"
    ".wrap{overflow-x:auto;margin:14px 0 6px}"
    "table{border-collapse:collapse;width:100%;font-size:14px}"
    "caption{text-align:left;font-weight:600;padding-bottom:6px}"
    "th,td{border:1px solid var(--border);padding:5px 10px;text-align:left;"
    "vertical-align:top}th{background:var(--panel)}"
    "@media (max-width:32rem){table{font-size:13px}th,td{padding:4px 6px}}"
    ".n{text-align:right;font-variant-numeric:tabular-nums}"
    ".src{font-size:13px;color:var(--text-2);margin:2px 0 14px}"
    "figure{margin:18px 0}figure img,figure video{display:block;max-width:100%;"
    "height:auto;border:1px solid var(--border);border-radius:8px}"
    "figcaption{font-size:14px;color:var(--text-2);margin-top:6px}"
    "ul.list{list-style:none;padding:0}ul.list li{margin:0 0 16px}"
    "ul.list li::after{content:'';display:block;clear:both}ul.list p{margin:2px 0}"
    ".meta{color:var(--text-2);font-size:14px}"
    ".kind{display:inline-block;font-size:12px;border:1px solid var(--border);"
    "border-radius:6px;padding:0 6px;margin-left:6px;color:var(--text-2);"
    "text-decoration:none;vertical-align:1px}"
    ".thumb{float:left;width:96px;height:72px;object-fit:cover;margin:3px 12px 4px 0;"
    "border:1px solid var(--border);border-radius:6px;background:var(--panel)}"
    ".video{display:grid;place-items:center;font-size:12px;color:var(--text-2)}"
    ".find{margin:20px 0 8px}.find label{display:block;font-weight:600;"
    "margin-bottom:4px}.find input{width:100%;font:inherit;padding:8px 12px;"
    "border:1px solid var(--border);border-radius:8px;background:var(--surface);"
    "color:var(--text-1)}"
    ".term{margin:0 0 18px}.term h3{margin:0 0 2px}.term p{margin:2px 0}"
    ".history{padding-left:20px}.history time{color:var(--text-2);margin-right:10px;"
    "font-variant-numeric:tabular-nums}"
    ".pager{display:flex;flex-wrap:wrap;justify-content:space-between;gap:12px 20px;"
    "margin:44px 0 0;padding-top:14px;border-top:1px solid var(--border)}"
    ".pager a{display:flex;flex-direction:column;text-decoration:none}"
    ".pager span{font-size:13px;color:var(--text-2)}"
    ".foot{margin-top:30px;font-size:13px;color:var(--text-2)}"
    + diagrams.STYLE
    + simulator.STYLE
    + DECK_CSS
    # Aturan ini harus paling akhir, karena .top dan .pager di atas memakai
    # display:flex dan akan menimpanya, sehingga keduanya ikut tercetak.
    + "@media print{.top,.pager,.find{display:none}}"
)
FOOT = (
    '<p class="foot">Built by build_handbook.py from handbook.json. To change this '
    "page, edit handbook.json and build again. Do not edit this HTML by hand.</p>"
)
SEARCH = (
    "(()=>{const box=document.getElementById('find');if(!box)return;"
    "const items=[...document.querySelectorAll('[data-search]')];"
    "const groups=[...document.querySelectorAll('[data-group]')];"
    "const none=document.getElementById('none');"
    "box.addEventListener('input',()=>{const words=box.value.toLowerCase()"
    ".split(/\\s+/).filter(Boolean);let shown=0;for(const item of items){"
    "const hit=words.every(w=>item.dataset.search.includes(w));item.hidden=!hit;"
    "if(hit)shown++;}for(const group of groups){group.hidden="
    "!group.querySelector('[data-search]:not([hidden])');}none.hidden=shown>0;});})();"
)

if __name__ == "__main__":
    raise SystemExit(main())
