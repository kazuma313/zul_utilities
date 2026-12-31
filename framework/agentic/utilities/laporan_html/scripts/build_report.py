"""Membangun laporan HTML satu file dari report.json.

    python build_report.py report.json              # report.html di folder report.json
    python build_report.py report.json --pdf        # juga report.pdf lewat Edge atau Chrome
    python build_report.py report.json --periksa    # hanya memeriksa isinya
    python build_report.py report.json -o hasil     # report.html di folder lain

Urutan halamannya tetap, mengikuti cara laporan diminta di SKILL.md: judul yang
berisi jawaban, kotak jawaban untuk pembaca umum, jalur baca bernomor, bagian
bernomor, detail untuk tim teknis, lalu lampiran. Lampiran A selalu Istilah dan
bagian terakhirnya selalu Referensi. Tabel yang lebih dari 4 kolom dan sel yang
hanya berisi angka tanpa satuan mendapat peringatan. Setiap istilah diberi arti,
perumpamaan sehari-hari, dan contoh dari laporan itu sendiri. Tabel berisi angka
dari sistem yang sedang berjalan mencatat sumber dan jam angka itu dibaca.

Tampilannya bergaya deck presentasi. Halaman dibuka dengan sampul gelap berisi
judul, chip berisi tanggal dan jumlah isi, dan kartu daftar isi. Di mode terang,
isinya berada di latar lavender muda, dengan tabel dan grafik di kartu putih
membulat. Di PDF latarnya putih, dan kartunya tanpa bayangan. Di mode gelap
hanya sampulnya yang bergaya deck, dan warna gelap halaman tetap seperti biasa.
Isi halaman tidak berubah karena tampilan ini.

Grafik dan alur disusun dari elemen HTML beserta tabel atau versi teksnya, jadi
hurufnya tetap terbaca dari layar 240 px sampai desktop. Gambar ditanam sebagai
data URI, jadi hasilnya satu file yang bisa dikirim. Warnanya mengikuti mode
terang atau gelap perangkat pembaca; PDF selalu memakai mode terang.

PDF memakai kertas A4. Sampul mengisi halaman pertama, dan setiap halaman
sesudahnya diberi judul laporan dan nomor halaman. Tabel yang tidak muat
menyambung ke halaman berikutnya dengan judul kolom yang berulang.

Hanya library standar Python. Kode keluar: 0 berhasil, 1 isi perlu diperbaiki
atau PDF gagal dibuat, 2 report.json tidak bisa dibaca.
"""

from __future__ import annotations

import argparse
import base64
import json
import math
import os
import re
import shutil
import string
import subprocess
import sys
import tempfile
import time
from html import escape
from pathlib import Path, PurePosixPath, PureWindowsPath

BLOCK_KINDS = ("paragraf", "poin", "tabel", "grafik", "alur", "gambar", "catatan")
CHART_KINDS = ("batang", "garis")
COLORED_SERIES = 3
BAR_LABEL_CHARS = 32
UNIT_CHARS = 12
BAR_COUNT = 12
FLOW_STEPS = (2, 5)
FLOW_NAME_CHARS = 20
FLOW_TEXT_CHARS = 44
FLOW_ARROW_CHARS = 14
FLOW_MARKS = ("gagal", "berubah")
ANSWER_POINTS = (2, 5)
SENTENCE_WORDS = 30
TABLE_COLUMNS = 4
ROW_NUMBER_COLUMNS = ("#", "no", "no.")
APPENDIX_SECTIONS = 20
IMAGE_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
}
IMAGE_BYTES = 5_000_000
DASHES = ("\u2014", "\u2013")
DETAIL_FOR = "tim teknis"
COVER_COUNTS = (
    ("tabel", "tabel"),
    ("grafik", "grafik"),
    ("alur", "diagram alur"),
    ("gambar", "gambar"),
)
MONTHS = (
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
)
ISO_DATE = re.compile(r"(\d{4})-(\d{2})-(\d{2})")
READ_AT = re.compile(r"(\d{4}-\d{2}-\d{2}) (\d{2}):(\d{2})")
GLOSSARY_EXTRAS = (
    ("perumpamaan", "Perumpamaan", "perumpamaan sehari-hari"),
    ("contoh", "Contoh", "contoh dari sistem atau data di laporan ini"),
)
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
NUMERIC_TEXT = re.compile(
    r"[-+]?\d[\d.,]*\s?(%|x|×|ms|s|detik|menit|jam|KB|MB|GB|fps|px)?"
)
BARE_NUMBER = re.compile(r"[≈~<>±+−-]?\s*\d[\d.,]*(\s*(→|->|/|-)\s*[≈~]?\s*\d[\d.,]*)?")
BOLD = re.compile(r"\*\*(.+?)\*\*")
CODE = re.compile(r"`([^`]+)`")
LONG_WORD = re.compile(r"[^\s<>]{31,}")
SLASHES = re.compile(r"[/\\]+(?=[^/\\])")
BROWSER_NAMES = ("msedge", "chrome", "google-chrome", "chromium", "chromium-browser")
BROWSER_PATHS = (
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
)
PDF_TIMEOUT_SECONDS = 120
PDF_WAIT_SECONDS = 30


class ReportError(Exception):
    """Laporan tidak bisa dibuat. `problems` berisi satu kalimat perbaikan per masalah."""

    def __init__(self, problems: list[str] | str):
        self.problems = [problems] if isinstance(problems, str) else list(problems)
        super().__init__("\n".join(self.problems))


# ---------------------------------------------------------------------------
# Membaca dan memeriksa
# ---------------------------------------------------------------------------


def load_report(path: Path) -> dict:
    """Membaca report.json. Melempar ReportError bila file tidak ada atau JSON-nya rusak."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ReportError(f"{path}: file tidak ditemukan.") from None
    except UnicodeDecodeError:
        raise ReportError(f"{path}: simpan file ini sebagai UTF-8.") from None
    except json.JSONDecodeError as error:
        raise ReportError(
            f"{path}: JSON rusak di baris {error.lineno}: {error.msg}. Biasanya koma "
            "kurang atau berlebih, atau tanda kutip tidak berpasangan."
        ) from None
    if not isinstance(data, dict):
        raise ReportError(
            f"{path}: isinya harus satu objek JSON, seperti contoh/kosong.json."
        )
    return data


def check_report(report: dict, folder: Path) -> tuple[list[str], list[str]]:
    """Memeriksa isi laporan. Mengembalikan (masalah yang harus diperbaiki, peringatan).

    `folder` dipakai untuk mencari file gambar yang path-nya relatif.
    """
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(report, dict):
        return ["Isi laporan harus berupa objek JSON."], []
    if not _filled(report.get("judul")):
        errors.append(
            "judul: tulis jawabannya sebagai judul, misalnya 'Cache Redis paling cepat'."
        )
    if not _filled(report.get("tanggal")):
        warnings.append(
            "tanggal: kosong. Tulis tanggal pengukuran, misalnya 2026-12-13."
        )
    _check_answer(report.get("jawaban"), errors, warnings)
    if not isinstance(report.get("bagian"), list) or not report["bagian"]:
        errors.append("bagian: tulis minimal satu bagian untuk pembaca umum.")
    for group in ("bagian", "detail", "lampiran"):
        sections = report.get(group, [])
        if not isinstance(sections, list):
            if group != "bagian":
                errors.append(f"{group}: harus berupa daftar bagian.")
            continue
        for index, section in enumerate(sections):
            _check_section(section, f"{group}[{index}]", folder, errors, warnings)
    appendix = report.get("lampiran")
    if isinstance(appendix, list) and len(appendix) > APPENDIX_SECTIONS:
        errors.append(f"lampiran: paling banyak {APPENDIX_SECTIONS} bagian.")
    _check_glossary(report.get("istilah"), errors, warnings)
    _check_references(report.get("referensi"), errors)
    dashed = [
        where for where, text in _strings(report, "") if any(d in text for d in DASHES)
    ]
    if dashed:
        warnings.append(
            f"{', '.join(dashed[:3])}: ada em dash atau en dash. Ganti dengan titik, "
            "koma, atau kata 'sampai'."
        )
    return errors, warnings


def _filled(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _check_answer(answer, errors: list[str], warnings: list[str]) -> None:
    if not isinstance(answer, dict) or not _filled(answer.get("utama")):
        errors.append(
            "jawaban.utama: tulis satu kalimat yang langsung menjawab pertanyaan "
            "laporan, misalnya pilihan mana yang terbaik."
        )
        return
    points = answer.get("poin", [])
    if not isinstance(points, list) or not all(_filled(point) for point in points):
        errors.append("jawaban.poin: harus berupa daftar kalimat.")
        return
    low, high = ANSWER_POINTS
    if not low <= len(points) <= high:
        warnings.append(
            f"jawaban.poin: ada {len(points)} poin. Pakai {low} sampai {high}: "
            "untungnya, harganya, dan statusnya."
        )
    for index, text in enumerate([answer["utama"], *points]):
        where = "jawaban.utama" if index == 0 else f"jawaban.poin[{index - 1}]"
        _check_sentences(text, where, warnings)


def _check_sentences(text: str, where: str, warnings: list[str]) -> None:
    for sentence in SENTENCE_END.split(text.strip()):
        words = len(sentence.split())
        if words > SENTENCE_WORDS:
            warnings.append(
                f"{where}: satu kalimat berisi {words} kata ('{' '.join(sentence.split()[:6])} "
                f"...'). Pecah menjadi kalimat di bawah {SENTENCE_WORDS} kata."
            )


def _check_section(section, where: str, folder: Path, errors, warnings) -> None:
    if not isinstance(section, dict):
        errors.append(f"{where}: harus berupa objek dengan judul dan isi.")
        return
    if not _filled(section.get("judul")):
        errors.append(f"{where}.judul: kosong.")
    blocks = section.get("isi")
    if not isinstance(blocks, list) or not blocks:
        errors.append(
            f'{where}.isi: tulis minimal satu blok, misalnya {{"paragraf": "..."}}.'
        )
        return
    for index, block in enumerate(blocks):
        _check_block(block, f"{where}.isi[{index}]", folder, errors, warnings)


def _kind(block) -> str | None:
    if isinstance(block, dict) and len(block) == 1:
        kind = next(iter(block))
        return kind if kind in BLOCK_KINDS else None
    return None


def _check_block(block, where: str, folder: Path, errors, warnings) -> None:
    kind = _kind(block)
    if kind is None:
        errors.append(
            f"{where}: satu blok berisi tepat satu kunci, salah satu dari "
            f"{', '.join(BLOCK_KINDS)}."
        )
        return
    value = block[kind]
    where = f"{where}.{kind}"
    if kind in ("paragraf", "catatan"):
        if not _filled(value):
            errors.append(f"{where}: harus berupa teks.")
        else:
            _check_sentences(value, where, warnings)
    elif kind == "poin":
        if (
            not isinstance(value, list)
            or not value
            or not all(_filled(v) for v in value)
        ):
            errors.append(f"{where}: harus berupa daftar kalimat yang tidak kosong.")
        else:
            for index, text in enumerate(value):
                _check_sentences(text, f"{where}[{index}]", warnings)
    elif kind == "tabel":
        _check_table(value, where, errors, warnings)
    elif kind == "grafik":
        _check_chart(value, where, errors, warnings)
    elif kind == "alur":
        _check_flow(value, where, errors)
    else:
        _check_image(value, where, folder, errors, warnings)


def _is_number(value) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _check_table(table, where: str, errors, warnings) -> None:
    columns = table.get("kolom") if isinstance(table, dict) else None
    rows = table.get("baris") if isinstance(table, dict) else None
    if (
        not isinstance(columns, list)
        or not columns
        or not all(_filled(c) for c in columns)
    ):
        errors.append(f"{where}.kolom: tulis nama setiap kolom.")
        return
    if not isinstance(rows, list) or not rows:
        errors.append(f"{where}.baris: tulis minimal satu baris.")
        return
    found = len(errors)
    for index, row in enumerate(rows):
        if not isinstance(row, list) or len(row) != len(columns):
            errors.append(
                f"{where}.baris[{index}]: harus berisi {len(columns)} sel, sama dengan "
                "jumlah kolom."
            )
        elif not all(
            cell is None or isinstance(cell, str) or _is_number(cell) for cell in row
        ):
            errors.append(
                f"{where}.baris[{index}]: sel hanya boleh teks, angka, atau null."
            )
    live = table.get("live")
    if live is not None and not (
        isinstance(live, dict)
        and _filled(live.get("sumber"))
        and isinstance(live.get("dibaca"), str)
        and READ_AT.fullmatch(live["dibaca"])
    ):
        errors.append(
            f"{where}.live: angka dari sistem yang sedang berjalan butuh sumber (nama "
            "sistem dan satu instance) dan dibaca (YYYY-MM-DD HH:MM saat angka itu "
            "dibaca ulang)."
        )
    if len(errors) > found:
        return
    if len(columns) > TABLE_COLUMNS:
        warnings.append(
            f"{where}.kolom: ada {len(columns)} kolom. Pakai paling banyak "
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
            f"baris[{index}] kolom '{column}' ({shown}). Tulis satuannya di sel, "
            "misalnya '820 ms' atau '12 orang'. Skor 0 sampai 1 ditulis sebagai persen."
        )
    for column, name in enumerate(columns):
        units = set()
        for row in rows:
            cell = row[column]
            match = (
                NUMERIC_TEXT.fullmatch(cell.strip()) if isinstance(cell, str) else None
            )
            if match and match.group(1):
                units.add(match.group(1))
        if len(units) > 1:
            warnings.append(
                f"{where}.kolom '{name}': satuannya campur ({', '.join(sorted(units))}). "
                "Pakai satu satuan dalam satu kolom."
            )


def _bare(cell) -> bool:
    if _is_number(cell):
        return True
    if not isinstance(cell, str):
        return False
    text = cell.strip()
    return bool(BARE_NUMBER.fullmatch(text)) and not ISO_DATE.fullmatch(text)


def _check_chart(chart, where: str, errors, warnings) -> None:
    if not isinstance(chart, dict):
        errors.append(
            f"{where}: harus berupa objek dengan jenis, judul, label, dan seri."
        )
        return
    if chart.get("jenis") not in CHART_KINDS:
        errors.append(f"{where}.jenis: pilih {' atau '.join(CHART_KINDS)}.")
        return
    if not _filled(chart.get("judul")):
        errors.append(f"{where}.judul: tulis apa yang ditunjukkan grafik ini.")
    if not _filled(chart.get("keterangan")):
        warnings.append(
            f"{where}.keterangan: sebutkan asal angkanya (file, data, atau alat ukur)."
        )
    unit = chart.get("satuan", "")
    if unit is not None and (not isinstance(unit, str) or len(unit) > UNIT_CHARS):
        errors.append(
            f"{where}.satuan: tulis satuan pendek, paling banyak {UNIT_CHARS} huruf, "
            "misalnya ms atau %."
        )
    labels = chart.get("label")
    least = 2 if chart["jenis"] == "garis" else 1
    if (
        not isinstance(labels, list)
        or len(labels) < least
        or not all(map(_filled, labels))
    ):
        errors.append(f"{where}.label: tulis minimal {least} label teks.")
        return
    if chart["jenis"] == "batang":
        if len(labels) > BAR_COUNT:
            warnings.append(
                f"{where}.label: ada {len(labels)} batang. Pilih paling banyak {BAR_COUNT} "
                "yang penting, sisanya taruh di tabel."
            )
        long = [label for label in labels if len(label) > BAR_LABEL_CHARS]
        if long:
            warnings.append(
                f"{where}.label: '{long[0]}' lebih dari {BAR_LABEL_CHARS} huruf dan bisa "
                "terpotong. Singkatkan."
            )
    series = chart.get("seri")
    if not isinstance(series, list) or not series:
        errors.append(f"{where}.seri: tulis minimal satu seri.")
        return
    for index, item in enumerate(series):
        place = f"{where}.seri[{index}]"
        values = item.get("nilai") if isinstance(item, dict) else None
        if not isinstance(item, dict) or not _filled(item.get("nama")):
            errors.append(f"{place}.nama: kosong.")
        elif not isinstance(values, list) or len(values) != len(labels):
            errors.append(
                f"{place}.nilai: harus berisi {len(labels)} nilai, satu per label."
            )
        elif not all(v is None or _is_number(v) for v in values):
            errors.append(f"{place}.nilai: hanya boleh angka atau null.")
        elif not any(_is_number(v) for v in values):
            errors.append(f"{place}.nilai: semua null. Isi minimal satu angka.")
    baselines = [
        s for s in series if isinstance(s, dict) and s.get("pembanding") is True
    ]
    if len(baselines) > 1:
        errors.append(f"{where}.seri: hanya satu seri yang boleh menjadi pembanding.")
    if len(series) - len(baselines) > COLORED_SERIES:
        errors.append(
            f"{where}.seri: paling banyak {COLORED_SERIES} seri berwarna ditambah satu "
            "pembanding abu-abu. Pecah menjadi dua grafik, atau gabungkan sisanya "
            "menjadi 'Lainnya'."
        )


def _check_flow(flow, where: str, errors) -> None:
    steps = flow.get("langkah") if isinstance(flow, dict) else None
    low, high = FLOW_STEPS
    if not isinstance(steps, list) or not low <= len(steps) <= high:
        errors.append(
            f"{where}.langkah: tulis {low} sampai {high} komponen. Untuk alur yang lebih "
            "besar, gambar diagramnya sendiri dan pakai blok gambar."
        )
        return
    for index, step in enumerate(steps):
        place = f"{where}.langkah[{index}]"
        if not isinstance(step, dict) or not _filled(step.get("nama")):
            errors.append(f"{place}.nama: kosong.")
            continue
        if len(step["nama"]) > FLOW_NAME_CHARS:
            errors.append(
                f"{place}.nama: lebih dari {FLOW_NAME_CHARS} huruf. Singkatkan."
            )
        text = step.get("isi", "")
        if not isinstance(text, str) or len(text) > FLOW_TEXT_CHARS:
            errors.append(f"{place}.isi: teks paling banyak {FLOW_TEXT_CHARS} huruf.")
        if step.get("tanda") not in (None, *FLOW_MARKS):
            errors.append(
                f"{place}.tanda: pilih {' atau '.join(FLOW_MARKS)}, atau hapus."
            )
    arrows = flow.get("panah")
    if arrows is None:
        return
    if not isinstance(arrows, list) or len(arrows) != len(steps) - 1:
        errors.append(
            f"{where}.panah: harus berisi {len(steps) - 1} teks, satu per panah."
        )
    elif not all(isinstance(a, str) and len(a) <= FLOW_ARROW_CHARS for a in arrows):
        errors.append(
            f"{where}.panah: setiap teks paling banyak {FLOW_ARROW_CHARS} huruf."
        )


def _check_image(image, where: str, folder: Path, errors, warnings) -> None:
    if not isinstance(image, dict) or not _filled(image.get("file")):
        errors.append(f"{where}.file: tulis path gambar, relatif terhadap report.json.")
        return
    path = _image_path(folder, image["file"])
    if path is None:
        errors.append(
            f"{where}.file: tulis path di dalam folder report.json, misalnya "
            "gambar/layar.png. Path absolut dan path yang keluar dari folder itu "
            "tidak dibaca."
        )
    elif path.suffix.lower() not in IMAGE_TYPES:
        errors.append(f"{where}.file: pakai {', '.join(IMAGE_TYPES)}.")
    elif not path.is_file():
        errors.append(f"{where}.file: {path} tidak ditemukan.")
    elif path.stat().st_size > IMAGE_BYTES:
        warnings.append(f"{where}.file: lebih dari 5 MB. Perkecil gambarnya.")
    if not _filled(image.get("alt")):
        errors.append(
            f"{where}.alt: tulis isi gambar dalam satu kalimat untuk pembaca layar."
        )


def _check_glossary(glossary, errors, warnings) -> None:
    if not glossary:
        warnings.append(
            "istilah: kosong. Tulis arti setiap istilah teknis yang dipakai, satu kalimat "
            "per istilah."
        )
        return
    if not isinstance(glossary, list):
        errors.append('istilah: harus berupa daftar {"istilah": ..., "arti": ...}.')
        return
    for index, item in enumerate(glossary):
        if not isinstance(item, dict) or not (
            _filled(item.get("istilah")) and _filled(item.get("arti"))
        ):
            errors.append(f"istilah[{index}]: isi istilah dan arti.")
            continue
        for key, _, hint in GLOSSARY_EXTRAS:
            value = item.get(key)
            if value is not None and not isinstance(value, str):
                errors.append(f"istilah[{index}].{key}: harus berupa teks.")
            elif not _filled(value):
                warnings.append(
                    f"istilah[{index}].{key}: tulis {hint} untuk "
                    f"'{item['istilah']}', supaya pembaca pemula tidak perlu bertanya."
                )


def _check_references(references, errors) -> None:
    if references is None:
        return
    if not isinstance(references, list):
        errors.append('referensi: harus berupa daftar {"teks": ..., "lokasi": ...}.')
        return
    for index, item in enumerate(references):
        if not isinstance(item, dict) or not _filled(item.get("teks")):
            errors.append(f"referensi[{index}].teks: kosong.")
        elif not isinstance(item.get("lokasi", ""), str):
            errors.append(
                f"referensi[{index}].lokasi: harus berupa path atau alamat web."
            )


def _strings(value, where: str):
    if isinstance(value, str):
        yield where or "isi", value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from _strings(item, f"{where}.{key}" if where else key)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _strings(item, f"{where}[{index}]")


# ---------------------------------------------------------------------------
# Menyusun halaman
# ---------------------------------------------------------------------------


def render_report(report: dict, folder: Path) -> str:
    """Menyusun report.html dari isi yang sudah lolos check_report."""
    errors, _ = check_report(report, folder)
    if errors:
        raise ReportError(errors)
    appendix = _appendix(report, folder)
    parts = [
        '<!doctype html><html lang="id"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width,initial-scale=1">',
        f"<title>{escape(report['judul'])}</title>",
        f"<style>{CSS}{_page_title(report['judul'])}</style></head><body>",
        _cover(report, bool(appendix)),
        _answer(report["jawaban"]),
        _path(report, bool(appendix)),
    ]
    for number, section in enumerate(report["bagian"], 1):
        parts.append(
            _section(
                f"{number}. {section['judul']}", section, folder, f"bagian-{number}"
            )
        )
    details = report.get("detail") or []
    if details:
        parts.append(
            f'<h2 class="detail" id="detail">Detail untuk {escape(_audience(report))}</h2>'
        )
        for number, section in enumerate(details, 1):
            parts.append(
                _section(
                    f"Detail {number}. {section['judul']}",
                    section,
                    folder,
                    f"detail-{number}",
                )
            )
    parts.append(appendix)
    parts.append(
        '<p class="meta foot">Halaman ini dibangun dari <code>report.json</code> '
        "dengan <code>build_report.py</code>.</p>"
    )
    parts.append(f"<script>{SCRIPT}</script></body></html>")
    return "\n".join(part for part in parts if part)


def _page_title(title: str) -> str:
    """CSS yang menulis judul laporan di kiri bawah setiap halaman PDF.

    Selain huruf, angka, dan spasi, setiap karakter ditulis sebagai kode
    heksadesimal. Judul berisi tanda kutip atau `</style>` tetap menjadi teks.
    """
    text = "".join(c if c.isalnum() or c == " " else f"\\{ord(c):x} " for c in title)
    return f'@page{{@bottom-left{{content:"{text}"}}}}'


def _inline(text: str) -> str:
    return CODE.sub(r"<code>\1</code>", BOLD.sub(r"<b>\1</b>", escape(text)))


def _audience(report: dict) -> str:
    audience = report.get("detail_untuk")
    return audience if _filled(audience) else DETAIL_FOR


def _date(text: str) -> str:
    found = ISO_DATE.fullmatch(text.strip())
    if not found or not 1 <= int(found.group(2)) <= 12:
        return text
    year, month, day = found.groups()
    return f"{int(day)} {MONTHS[int(month) - 1]} {year}"


def _cover(report: dict, appendix: bool) -> str:
    """Sampul gelap gaya deck: kicker, judul, `tentang`, chip, lalu kartu daftar isi.

    Sampul memuat semua keterangan laporan. Pembaca bagian atas ada di kicker,
    `tentang` di bawah judul, serta tanggal dan pembaca detail di chip.
    """
    kicker = "Laporan"
    if _filled(report.get("untuk")):
        kicker += f" untuk {report['untuk']}"
    about = report.get("tentang")
    sub = f'<p class="dk-sub">{escape(about)}</p>' if _filled(about) else ""
    chips = []
    if _filled(report.get("tanggal")):
        chips.append(f'<span class="dk-chip">{escape(_date(report["tanggal"]))}</span>')
    chips += [f'<span class="dk-chip g">{escape(text)}</span>' for text in _counts(report)]
    contents = "".join(
        f'<li><a href="#{anchor}">{escape(title)}</a></li>'
        for anchor, title in _contents(report, appendix)
    )
    return (
        '<header class="dk-cover"><div class="dk-cl">'
        f'<p class="dk-ck">{escape(kicker)}</p>'
        f'<h1 class="dk-h">{escape(report["judul"])}</h1>{sub}'
        f'<div class="dk-chips">{"".join(chips)}</div></div>'
        '<nav class="dk-toc" aria-label="Daftar isi"><p class="t">Daftar isi</p>'
        f"<ol>{contents}</ol></nav></header>"
    )


def _counts(report: dict) -> list[str]:
    """Teks chip sampul: jumlah bagian, pembaca detail, lalu jumlah tiap jenis isi."""
    texts = [f"{len(report['bagian'])} bagian"]
    if report.get("detail"):
        texts.append(f"detail untuk {_audience(report)}")
    sections = (
        report["bagian"] + (report.get("detail") or []) + (report.get("lampiran") or [])
    )
    kinds = [_kind(block) for section in sections for block in section["isi"]]
    for kind, name in COVER_COUNTS:
        if kind in kinds:
            texts.append(f"{kinds.count(kind)} {name}")
    return texts


def _contents(report: dict, appendix: bool) -> list[tuple[str, str]]:
    """Isi kartu daftar isi: id dan teks setiap judul h2 di halaman, berurutan."""
    items = [
        (f"bagian-{number}", f"{number}. {section['judul']}")
        for number, section in enumerate(report["bagian"], 1)
    ]
    details = report.get("detail") or []
    if details:
        items.append(("detail", f"Detail untuk {_audience(report)}"))
        items += [
            (f"detail-{number}", f"Detail {number}. {section['judul']}")
            for number, section in enumerate(details, 1)
        ]
    if appendix:
        items.append(("lampiran", "Lampiran"))
    return items


def _answer(answer: dict) -> str:
    points = "".join(f"<li>{_inline(point)}</li>" for point in answer.get("poin", []))
    items = f"<ul>{points}</ul>" if points else ""
    return f'<div class="answer"><p class="big">{_inline(answer["utama"])}</p>{items}</div>'


def _path(report: dict, appendix: bool) -> str:
    """Jalur baca bernomor di bawah kotak jawaban: bagian, detail, lalu lampiran."""
    links = [
        f'<a href="#bagian-{number}"><b>{number}</b> {escape(section["judul"])}</a>'
        for number, section in enumerate(report["bagian"], 1)
    ]
    if report.get("detail"):
        links.append(f'<a href="#detail">Detail untuk {escape(_audience(report))}</a>')
    if appendix:
        links.append('<a href="#lampiran">Lampiran</a>')
    return (
        '<nav class="path" aria-label="Baca dengan urutan ini">'
        f'<span class="lbl">Baca dengan urutan ini</span>{"".join(links)}</nav>'
    )


def _section(title: str, section: dict, folder: Path, anchor: str = "") -> str:
    opening = f'<section id="{anchor}">' if anchor else "<section>"
    return (
        f"{opening}<h2>{escape(title)}</h2>{_blocks(section['isi'], folder)}</section>"
    )


def _blocks(blocks: list, folder: Path) -> str:
    html = []
    for block in blocks:
        kind = _kind(block)
        value = block[kind]
        if kind == "paragraf":
            html.append(f"<p>{_inline(value)}</p>")
        elif kind == "catatan":
            html.append(f'<div class="how">{_inline(value)}</div>')
        elif kind == "poin":
            html.append(
                "<ul>" + "".join(f"<li>{_inline(v)}</li>" for v in value) + "</ul>"
            )
        elif kind == "tabel":
            html.append(_table(value))
        elif kind == "grafik":
            html.append(_chart(value))
        elif kind == "alur":
            html.append(_flow(value))
        else:
            html.append(_image(value, folder))
    return "\n".join(html)


def _appendix(report: dict, folder: Path) -> str:
    letters = iter(string.ascii_uppercase)
    items = []
    if report.get("istilah"):
        rows = "".join(_term(item) for item in report["istilah"])
        table = _wrap_table("<th>Istilah</th><th>Arti</th>", rows)
        items.append((next(letters), "Istilah", table))
    for section in report.get("lampiran") or []:
        items.append((next(letters), section["judul"], _blocks(section["isi"], folder)))
    if report.get("referensi"):
        rows = "".join(_reference(item) for item in report["referensi"])
        items.append((next(letters), "Referensi", f"<ul>{rows}</ul>"))
    if not items:
        return ""
    body = "".join(
        f"<h3>{letter}. {escape(title)}</h3>{html}" for letter, title, html in items
    )
    return f'<section id="lampiran"><h2>Lampiran</h2>{body}</section>'


def _term(item: dict) -> str:
    extras = "".join(
        f'<span class="gl"><b>{label}:</b> {_inline(item[key])}</span>'
        for key, label, _ in GLOSSARY_EXTRAS
        if _filled(item.get(key))
    )
    return (
        f"<tr><td>{escape(item['istilah'])}</td>"
        f"<td>{_inline(item['arti'])}{extras}</td></tr>"
    )


def _read_at(text: str) -> str:
    day, hour, minute = READ_AT.fullmatch(text).groups()
    return f"{_date(day)} pukul {hour}.{minute}"


def _reference(item: dict) -> str:
    place = item.get("lokasi") or ""
    if place.startswith(("http://", "https://")):
        link = f': <a href="{escape(place)}">{escape(place)}</a>'
    elif place:
        link = f": <code>{escape(place)}</code>"
    else:
        link = ""
    return f"<li>{_inline(item['teks'])}{link}</li>"


def _number(value: float) -> str:
    if float(value).is_integer():
        text = f"{int(value):,}"
    else:
        size = abs(value)
        digits = 0 if size >= 100 else 1 if size >= 10 else 2
        text = f"{value:,.{digits}f}"
        if "." in text:
            text = text.rstrip("0").rstrip(".")
    return text.replace(",", "\0").replace(".", ",").replace("\0", ".")


def _image_path(folder: Path, name: str) -> Path | None:
    """Path gambar di dalam folder laporan, atau None jika path itu keluar darinya.

    Isi report.json bisa ditulis oleh model, jadi path absolut, drive, UNC,
    dan `..` atau symlink yang keluar dari folder tidak pernah dibaca.
    """
    if PureWindowsPath(name).anchor or PurePosixPath(name).is_absolute():
        return None
    base = folder.resolve()
    path = (base / name).resolve()
    return path if path.is_relative_to(base) else None


def _with_unit(value: float, unit: str) -> str:
    text = _number(value)
    if not unit:
        return text
    return f"{text}{unit}" if unit in ("%", "x", "×") else f"{text} {unit}"


def _cell(value) -> str:
    if value is None:
        return ""
    return _number(value) if _is_number(value) else _inline(value)


def _numeric(value) -> bool:
    return _is_number(value) or (
        isinstance(value, str) and bool(NUMERIC_TEXT.fullmatch(value.strip()))
    )


def _wrap_table(head: str, rows: str) -> str:
    """Tabel di dalam kartunya, dengan judul kolom yang berulang di setiap halaman PDF.

    Browser tidak memotong path atau URL di garis miringnya. Yang panjang diberi
    <wbr> yang hanya berlaku di cetakan, supaya tabelnya muat di kertas. Di
    layar, tabel yang terlalu lebar tetap digeser di dalam kartunya.
    """
    rows = LONG_WORD.sub(lambda word: SLASHES.sub(r"\g<0><wbr>", word.group()), rows)
    return (
        f'<div class="wrap"><table><thead><tr>{head}</tr></thead>'
        f"<tbody>{rows}</tbody></table></div>"
    )


def _table(table: dict) -> str:
    columns = table["kolom"]
    numeric = [
        all(_numeric(row[i]) for row in table["baris"] if row[i] not in (None, ""))
        and any(row[i] not in (None, "") for row in table["baris"])
        for i in range(len(columns))
    ]
    head = "".join(
        f'<th class="n">{escape(c)}</th>' if numeric[i] else f"<th>{escape(c)}</th>"
        for i, c in enumerate(columns)
    )
    rows = "".join(
        "<tr>"
        + "".join(
            (
                f'<td class="n">{_cell(cell)}</td>'
                if numeric[i]
                else f"<td>{_cell(cell)}</td>"
            )
            for i, cell in enumerate(row)
        )
        + "</tr>"
        for row in table["baris"]
    )
    live = table.get("live")
    note = (
        f'<p class="sumber">Angka live, dibaca dari {escape(live["sumber"])} pada '
        f"{_read_at(live['dibaca'])}.</p>"
        if live
        else ""
    )
    return f"{_wrap_table(head, rows)}{note}"


# ---------------------------------------------------------------------------
# Grafik
# ---------------------------------------------------------------------------
#
# Warna seri diambil berurutan dari tiga warna, yaitu biru, oranye, dan
# merah anggur. Seri pembanding, misalnya versi yang sedang dipakai,
# selalu abu-abu. Keempatnya sudah diperiksa jaraknya untuk pembaca
# buta warna (protan, deutan, tritan) di mode terang dan gelap.
#
# Teks memakai warna teks, bukan warna seri, dan setiap grafik punya tabel
# datanya di bawahnya. Grafik disusun dari elemen HTML yang diletakkan
# dengan persen, jadi ukuran hurufnya sama di layar 240 px dan di
# layar desktop. SVG hanya dipakai untuk garis di grafik garis.
#
# Saat isi figure lebih sempit dari 30rem, susunan grafik berganti
# lewat container query. Label batang naik ke atas batangnya,
# nama di ujung garis pindah ke bawah grafik, dan label
# nilai yang terlalu panjang turun ke bawah batangnya.
#
# Label sumbu tidak pernah disembunyikan. Di setiap rentang lebar, label
# yang akan menabrak label sebelumnya pindah ke baris berikutnya, dan
# lebarnya dibatasi oleh jarak ke tetangganya di baris yang sama.
#
# TEXT_PX dan BOLD_PX adalah perkiraan lebar satu huruf 11 px dan satu huruf
# 12,5 px. FIGURE_PX berisi lebar isi figure terkecil di rentang 40rem,
# 30rem, 20rem, dan di layar 240 px. Browser tetap menghitung ukuran
# yang sebenarnya; angka ini hanya dipakai untuk memilih susunan.
#

TEXT_PX = 6.5
BOLD_PX = 8
FIGURE_PX = (640, 480, 320, 170)
AXIS_GAP_PX = 4
UPRIGHT_PX = 15
VALUE_SHARE = 0.4
PLOT_PX = 260
END_LINE_PX = 18


def _series_classes(series: list[dict]) -> list[str]:
    colors = iter(f"s{n}" for n in range(1, COLORED_SERIES + 1))
    return [
        "base" if item.get("pembanding") is True else next(colors) for item in series
    ]


def _ticks(low: float, high: float, count: int = 5) -> list[float]:
    if high <= low:
        high = low + 1
    raw = (high - low) / (count - 1)
    power = 10 ** math.floor(math.log10(raw))
    step = next(m * power for m in (1, 2, 2.5, 5, 10) if m * power >= raw)
    start = math.floor(low / step + 1e-9) * step
    end = math.ceil(high / step - 1e-9) * step
    return [
        round(start + i * step, 10) for i in range(int(round((end - start) / step)) + 1)
    ]


def _tip(name: str, label: str, value, unit: str, single: bool) -> str:
    shown = "tidak ada data" if value is None else _with_unit(value, unit)
    return f"{label}: {shown}" if single else f"{name}\n{label}: {shown}"


def _hit(tip: str, body: str, style: str = "", negative: bool = False) -> str:
    label = tip.replace("\n", ", ")
    css = f' style="{style}"' if style else ""
    kind = "hit neg" if negative else "hit"
    return (
        f'<span class="{kind}" tabindex="0"{css} data-tip="{escape(tip)}" '
        f'aria-label="{escape(label)}">{body}</span>'
    )


def _room(chars: int) -> str:
    return f"calc({chars + 1}ch + 6px)" if chars else "0px"


def _room_px(chars: int) -> float:
    return (chars + 1) * TEXT_PX + 6 if chars else 0


def _axis(items: list[tuple[float, str]], plots: list[float]) -> str:
    """Label sumbu di posisi persennya. Setiap label digeser sebanding dengan
    posisinya, jadi label di 0% rata kiri, label di 100% rata kanan, dan semua
    label tetap di dalam grafik.

    `plots` berisi perkiraan lebar sumbu dalam px saat isi figure selebar setiap
    angka di FIGURE_PX. Untuk setiap rentang, baris label ditulis ke --r, --rl,
    --rm, dan --rs, dan lebar maksimumnya ke --w, --wl, --wm, dan --ws. Jika
    label tegak dipakai di sebuah rentang, sumbunya mendapat kelas v, vl, vm,
    atau vs.
    """
    fractions = [position / 100 for position, _ in items]
    widths = [len(text) * TEXT_PX + AXIS_GAP_PX for _, text in items]
    layouts = [_axis_layout(fractions, widths, plot) for plot in plots]
    suffixes = ("", "l", "m", "s")
    spans = []
    for k, (position, text) in enumerate(items):
        style = f"--p:{position:.2f}%"
        for suffix, (rows, rooms, _) in zip(suffixes, layouts):
            style += f";--r{suffix}:{rows[k]};--w{suffix}:{rooms[k]:.2f}%"
        spans.append(f'<span class="at" style="{style}">{escape(text)}</span>')
    upright = "".join(
        f" v{suffix}" for suffix, (_, _, vertical) in zip(suffixes, layouts) if vertical
    )
    return f'<div class="ax{upright}">{"".join(spans)}</div>'


def _axis_layout(
    fractions: list[float], widths: list[float], plot: float
) -> tuple[list[int], list[float], bool]:
    """Baris setiap label, lebar maksimumnya dalam persen sumbu, dan apakah
    labelnya ditulis tegak, jika sumbu selebar `plot` px.

    Lebar maksimum sebuah label adalah bagiannya dari jarak ke tetangga di
    baris yang sama, sebanding dengan lebar perkiraannya. Batas ini tetap
    mencegah tabrakan walaupun huruf aslinya lebih lebar. Jika label butuh tiga
    baris atau lebih tetapi muat dalam satu baris saat ditulis tegak, label
    ditulis tegak. Label tegak selebar UPRIGHT_PX, yaitu tinggi satu baris
    huruf 11 px ditambah jarak antarlabel.
    """
    rows = _rows(fractions, widths, plot)
    count = len(widths)
    if max(rows) >= 3 and max(_rows(fractions, [UPRIGHT_PX] * count, plot)) == 1:
        return [1] * count, [100.0] * count, True
    rooms = [100.0] * count
    for i, row in enumerate(rows):
        j = next((j for j in range(i + 1, len(rows)) if rows[j] == row), None)
        if j is None:
            continue
        reach = (1 - fractions[i]) * widths[i] + fractions[j] * widths[j]
        share = (fractions[j] - fractions[i]) / reach * 100
        rooms[i] = min(rooms[i], share * widths[i])
        rooms[j] = min(rooms[j], share * widths[j])
    return rows, rooms, False


def _rows(fractions: list[float], widths: list[float], plot: float) -> list[int]:
    """Nomor baris setiap label: baris pertama yang tidak bertabrakan dengannya
    jika sumbu selebar `plot` px. Label yang digeser sebanding dengan posisinya
    mulai di posisi * (plot - lebar).
    """
    ends: list[float] = []
    rows = []
    for fraction, width in zip(fractions, widths):
        left = fraction * (plot - width)
        row = next((r for r, end in enumerate(ends) if end <= left), len(ends))
        if row == len(ends):
            ends.append(0.0)
        ends[row] = left + width
        rows.append(row + 1)
    return rows


def _chart(chart: dict) -> str:
    classes = _series_classes(chart["seri"])
    body = (
        _bar_chart(chart, classes)
        if chart["jenis"] == "batang"
        else _line_chart(chart, classes)
    )
    caption = f"<b>{escape(chart['judul'])}</b>"
    if _filled(chart.get("keterangan")):
        caption += f"<span>{_inline(chart['keterangan'])}</span>"
    legend = ""
    if len(chart["seri"]) > 1:
        legend = (
            '<div class="legend">'
            + "".join(
                f'<span class="lg"><span class="sw sw-{cls}"></span>{escape(item["nama"])}</span>'
                for item, cls in zip(chart["seri"], classes)
            )
            + "</div>"
        )
    unit = chart.get("satuan") or ""
    head = f"<th>{escape(chart.get('judul_label') or 'Label')}</th>" + "".join(
        f'<th class="n">{escape(item["nama"])}</th>' for item in chart["seri"]
    )
    rows = "".join(
        f"<tr><td>{escape(label)}</td>"
        + "".join(
            f'<td class="n">{"" if item["nilai"][i] is None else escape(_with_unit(item["nilai"][i], unit))}</td>'
            for item in chart["seri"]
        )
        + "</tr>"
        for i, label in enumerate(chart["label"])
    )
    table = (
        f"<details><summary>Lihat tabel</summary>{_wrap_table(head, rows)}</details>"
    )
    return f"<figure><figcaption>{caption}</figcaption>{legend}{body}{table}</figure>"


def _bar_chart(chart: dict, classes: list[str]) -> str:
    labels, series = chart["label"], chart["seri"]
    unit = chart.get("satuan") or ""
    single = len(series) == 1
    values = [v for item in series for v in item["nilai"] if v is not None]
    ticks = _ticks(min(0, min(values)), max(0, max(values)))
    low, high = ticks[0], ticks[-1]

    def x(value: float) -> float:
        return (value - low) / (high - low) * 100

    left = max((len(_with_unit(v, unit)) for v in values if v < 0), default=0)
    right = max((len(_with_unit(v, unit)) for v in values if v >= 0), default=0)
    style = (
        f"--lroom:{_room(left)};--rroom:{_room(right)};--z:{x(0) / 100:.4f};"
        f"--n:{len(ticks) - 1};--bh:{18 if single else 14}px"
    )
    rows = []
    for i, label in enumerate(labels):
        bars = []
        for item, cls in zip(series, classes):
            value = item["nilai"][i]
            tip = _tip(item["nama"], label, value, unit, single)
            if value is None:
                bars.append(_hit(tip, ""))
                continue
            start, end = sorted((x(0), x(value)))
            body = (
                f'<span class="m bar c-{cls}"></span>'
                f'<span class="val">{escape(_with_unit(value, unit))}</span>'
            )
            bars.append(_hit(tip, body, f"--a:{start:.2f}%;--b:{end:.2f}%", value < 0))
        rows.append(
            f'<span class="lab">{escape(label)}</span>'
            f'<span class="track">{"".join(bars)}</span>'
        )
    rooms = _room_px(left) + _room_px(right)
    below = [rooms > VALUE_SHARE * figure for figure in FIGURE_PX[2:]]
    kind = "bars vb-md" if below[0] else "bars vb-sm" if below[1] else "bars"
    names = max(map(len, labels)) * BOLD_PX + 8
    plots = [figure - min(names, 0.4 * figure) - rooms for figure in FIGURE_PX[:2]]
    plots += [
        figure - (0 if moved else rooms) for figure, moved in zip(FIGURE_PX[2:], below)
    ]
    axis = _axis([(x(tick), _number(tick)) for tick in ticks], plots)
    if unit:
        axis += f'<span class="unit">{escape(unit)}</span>'
    return (
        f'<div class="{kind}" role="group" aria-label="{escape(chart["judul"])}" '
        f'style="{style}">{"".join(rows)}{axis}</div>'
    )


def _line_chart(chart: dict, classes: list[str]) -> str:
    labels, series = chart["label"], chart["seri"]
    unit = chart.get("satuan") or ""
    single = len(series) == 1
    values = [v for item in series for v in item["nilai"] if v is not None]
    low, high = min(values), max(values)
    if 0 <= low <= high * 0.5:
        low = 0
    ticks = _ticks(low, high)
    low, high = ticks[0], ticks[-1]
    last = len(labels) - 1
    every = math.ceil(len(labels) / 10)

    def x(index: int) -> float:
        return index / last * 100

    def y(value: float) -> float:
        return (high - value) / (high - low) * 100

    numbers = [_number(tick) for tick in ticks]
    scale = "".join(
        f'<span class="yt" style="--y:{y(tick):.2f}%">{text}</span>'
        for tick, text in zip(ticks, numbers)
    )
    grid = "".join(
        f'<line class="grid" x1="0" x2="100" y1="{y(tick):.2f}" y2="{y(tick):.2f}"/>'
        for tick in ticks
    )
    grid += '<line class="axis" x1="0" x2="100" y1="100" y2="100"/>'
    paths, dots, ends = [], [], []
    for item, cls in zip(series, classes):
        path, previous = [], None
        for i, value in enumerate(item["nilai"]):
            if value is None:
                previous = None
                continue
            path.append(
                f"{'L' if previous is not None else 'M'}{x(i):.2f},{y(value):.2f}"
            )
            previous = i
            dots.append(
                _hit(
                    _tip(item["nama"], labels[i], value, unit, single),
                    f'<span class="m dot c-{cls}"></span>',
                    f"--x:{x(i):.2f}%;--y:{y(value):.2f}%",
                )
            )
        paths.append(f'<path class="ln c-{cls}" d="{"".join(path)}"/>')
        end = next(v for v in reversed(item["nilai"]) if v is not None)
        ends.append((y(end) / 100 * PLOT_PX, item["nama"], cls))
    names = ""
    if not single:
        bottom = None
        for center, name, cls in sorted(ends):
            top = center - END_LINE_PX / 2
            margin = top if bottom is None else max(0, top - bottom)
            bottom = (top if bottom is None else bottom + margin) + END_LINE_PX
            names += (
                f'<span class="end" style="--m:{margin:.1f}px">'
                f'<span class="sw sw-{cls}"></span>{escape(name)}</span>'
            )
        names = f'<div class="ends">{names}</div>'
    shown = [i for i in range(len(labels)) if i % every == 0 or i == last]
    scale_px = max(map(len, numbers)) * TEXT_PX + 8
    ends_px = 0 if single else max(len(item["nama"]) for item in series) * BOLD_PX + 10
    plots = [
        figure - scale_px - min(ends_px, 0.35 * figure) for figure in FIGURE_PX[:2]
    ]
    plots += [figure - scale_px for figure in FIGURE_PX[2:]]
    axis = _axis([(x(i), labels[i]) for i in shown], plots)
    if unit:
        axis += f'<span class="unit">{escape(unit)}</span>'
    svg = (
        '<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">'
        f'{grid}{"".join(paths)}</svg>'
    )
    return (
        f'<div class="lines" role="group" aria-label="{escape(chart["judul"])}" '
        f'style="--yw:{max(map(len, numbers))}ch"><div class="ylab">{scale}</div>'
        f'<div class="plot">{svg}{"".join(dots)}</div>{names}{axis}</div>'
    )


# ---------------------------------------------------------------------------
# Alur dan gambar
# ---------------------------------------------------------------------------
#
# Alur digambar sebagai kotak dari kiri ke kanan dengan panah di antaranya,
# seperti diagram system design. Kotak bertanda "gagal" bergaris merah dan
# kotak bertanda "berubah" bergaris biru. Kata tandanya ikut ditulis di
# kotak itu. Versi teksnya ada di bawah diagram untuk pembaca layar.
#
# Lebar satu baris alur diperkirakan dari kata terpanjang di setiap kotak
# dan panah, lalu dikirim ke CSS sebagai --measure. Jika isi figure
# lebih sempit dari perkiraan itu, kotak disusun dari atas ke
# bawah dan panah di antaranya berbalik menunjuk ke bawah.
#

FLOW_BOX_PX = 112
FLOW_BOX_PAD = 25
FLOW_CONN_PX = 56


def _longest_word(text: str) -> int:
    return max(map(len, text.split()), default=0)


def _flow(flow: dict) -> str:
    steps = flow["langkah"]
    arrows = flow.get("panah") or [""] * (len(steps) - 1)
    widest = max(
        max(
            _longest_word(step["nama"]) * BOLD_PX,
            _longest_word(step.get("isi", "")) * TEXT_PX,
        )
        for step in steps
    )
    box = max(FLOW_BOX_PX, widest + FLOW_BOX_PAD)
    conn = max(FLOW_CONN_PX, max(map(_longest_word, arrows)) * TEXT_PX + 12)
    measure = len(steps) * box + (len(steps) - 1) * conn
    parts = []
    for i, step in enumerate(steps):
        mark = step.get("tanda") or ""
        inside = f'<span class="mk mark-{mark}">{mark}</span>' if mark else ""
        inside += f"<b>{escape(step['nama'])}</b>"
        if step.get("isi"):
            inside += f'<span class="nt">{escape(step["isi"])}</span>'
        kind = f"node {mark}" if mark else "node"
        parts.append(f'<div class="{kind}">{inside}</div>')
        if i < len(steps) - 1:
            label = f'<span class="al">{escape(arrows[i])}</span>' if arrows[i] else ""
            parts.append(
                f'<div class="conn"><div class="cv">{label}<i class="ar"></i></div></div>'
            )
    marks = {step.get("tanda") for step in steps}
    legend = ""
    if marks & set(FLOW_MARKS):
        legend = '<div class="legend">'
        if "gagal" in marks:
            legend += (
                '<span class="lg"><span class="sw sw-bad"></span>titik gagal</span>'
            )
        if "berubah" in marks:
            legend += (
                '<span class="lg"><span class="sw sw-new"></span>yang berubah</span>'
            )
        legend += "</div>"
    items = []
    for i, step in enumerate(steps):
        text = escape(step["nama"])
        if step.get("isi"):
            text += f": {escape(step['isi'])}"
        if step.get("tanda"):
            text += f" ({step['tanda']})"
        if i < len(arrows) and arrows[i]:
            text += f", lalu {escape(arrows[i])}"
        items.append(f"<li>{text}</li>")
    text_version = f"<details><summary>Lihat sebagai teks</summary><ol>{''.join(items)}</ol></details>"
    caption = ""
    if _filled(flow.get("judul")):
        caption = f"<b>{escape(flow['judul'])}</b>"
    if _filled(flow.get("keterangan")):
        caption += f"<span>{_inline(flow['keterangan'])}</span>"
    caption = f"<figcaption>{caption}</figcaption>" if caption else ""
    diagram = (
        f'<div class="flow" role="img" '
        f'aria-label="{escape(flow.get("judul") or "Diagram alur")}" '
        f'style="--measure:{measure:.0f}px;--conn:{conn:.0f}px">{"".join(parts)}</div>'
    )
    return f"<figure>{caption}{diagram}{legend}{text_version}</figure>"


def _image(image: dict, folder: Path) -> str:
    path = _image_path(folder, image["file"])
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    source = f"data:{IMAGE_TYPES[path.suffix.lower()]};base64,{data}"
    caption = ""
    if _filled(image.get("keterangan")):
        caption = (
            f"<figcaption><span>{_inline(image['keterangan'])}</span></figcaption>"
        )
    return (
        f'<figure><img alt="{escape(image["alt"])}" src="{source}">{caption}</figure>'
    )


# ---------------------------------------------------------------------------
# Menulis file
# ---------------------------------------------------------------------------


def write_report(
    report: dict, folder: Path, output: Path | None = None, pdf: bool = False
) -> dict:
    """Memeriksa lalu menulis report.html, dan report.pdf bila `pdf=True`.

    Mengembalikan {"html": Path, "pdf": Path atau None, "warnings": [...]}. Melempar
    ReportError berisi semua masalahnya bila isi belum lolos atau PDF gagal dibuat.
    """
    errors, warnings = check_report(report, folder)
    if errors:
        raise ReportError(errors)
    target = Path(output) if output else Path(folder)
    target.mkdir(parents=True, exist_ok=True)
    page = target / "report.html"
    page.write_text(render_report(report, folder), encoding="utf-8")
    printed = print_pdf(page, target / "report.pdf") if pdf else None
    return {"html": page, "pdf": printed, "warnings": warnings}


def find_program(name: str) -> str | None:
    """Path lengkap program dari folder PATH yang absolut, atau None jika tidak ada.

    Di Windows, shutil.which dan nama program saja dicari di folder kerja
    sebelum PATH, jadi file program yang kebetulan ada di folder tempat skrip
    dijalankan akan dipakai, bukan program yang ter-install. Fungsi ini
    melewati folder kerja dan folder PATH yang relatif, dan di Windows mencoba
    ekstensi dari PATHEXT seperti shutil.which.
    """
    extensions = [""]
    if os.name == "nt":
        pathext = os.environ.get("PATHEXT") or ".COM;.EXE;.BAT;.CMD"
        extensions = [ext for ext in pathext.split(";") if ext]
        if name.lower().endswith(tuple(ext.lower() for ext in extensions)):
            extensions = [""]
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        if not os.path.isabs(folder):
            continue
        for ext in extensions:
            program = os.path.join(folder, name + ext)
            if os.path.isfile(program) and os.access(program, os.X_OK):
                return program
    return None


def find_browser() -> str | None:
    """Path Edge atau Chrome: CHROME_PATH, lalu PATH, lalu lokasi instalasi biasa."""
    candidates = [os.environ.get("CHROME_PATH", "")]
    candidates += [find_program(name) or "" for name in BROWSER_NAMES]
    candidates += list(BROWSER_PATHS)
    return next((path for path in candidates if path and Path(path).is_file()), None)


def print_pdf(page: Path, target: Path) -> Path:
    """Mencetak report.html menjadi PDF dengan browser headless (mode terang).

    msedge.exe di Windows bisa selesai sebelum browser yang dijalankannya selesai
    menulis PDF. Karena itu PDF ditunggu sampai ukurannya berhenti berubah, paling
    lama PDF_WAIT_SECONDS detik, dan folder profil sementara yang masih dipakai
    browser dibiarkan jika belum bisa dihapus.
    """
    browser = find_browser()
    if browser is None:
        raise ReportError(
            "Edge atau Chrome tidak ditemukan, jadi PDF tidak dibuat. Setel CHROME_PATH "
            "ke file browser-nya, atau buka report.html lalu cetak ke PDF."
        )
    target.unlink(missing_ok=True)
    profile = tempfile.mkdtemp(prefix="laporan-")
    command = [
        browser,
        "--headless=new",
        "--disable-gpu",
        f"--user-data-dir={profile}",
        "--no-pdf-header-footer",
        "--generate-pdf-document-outline",
        f"--print-to-pdf={target.resolve()}",
        page.resolve().as_uri(),
    ]
    try:
        subprocess.run(
            command, capture_output=True, timeout=PDF_TIMEOUT_SECONDS, check=False
        )
        _wait_for_file(target, PDF_WAIT_SECONDS)
    except subprocess.TimeoutExpired:
        raise ReportError(
            f"Browser tidak selesai dalam {PDF_TIMEOUT_SECONDS} detik."
        ) from None
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    if not target.is_file() or target.stat().st_size == 0:
        raise ReportError(f"PDF tidak terbentuk. Coba buka {page} lalu cetak ke PDF.")
    return target


def _wait_for_file(path: Path, seconds: float) -> None:
    deadline = time.monotonic() + seconds
    size = 0
    while True:
        current = path.stat().st_size if path.is_file() else 0
        if (current and current == size) or time.monotonic() >= deadline:
            return
        size = current
        time.sleep(0.5)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Membangun report.html satu file dari report.json."
    )
    parser.add_argument("source", type=Path, help="file report.json")
    parser.add_argument(
        "-o", "--output", type=Path, help="folder hasil (bawaan: folder report.json)"
    )
    parser.add_argument(
        "--pdf",
        action="store_true",
        help="juga membuat report.pdf lewat Edge atau Chrome",
    )
    parser.add_argument(
        "--periksa", action="store_true", help="hanya memeriksa isi, tanpa menulis file"
    )
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        report = load_report(args.source)
    except ReportError as error:
        print(f"GAGAL      {error}")
        return 2
    folder = args.source.resolve().parent
    errors, warnings = check_report(report, folder)
    for warning in warnings:
        print(f"PERINGATAN {warning}")
    for problem in errors:
        print(f"GAGAL      {problem}")
    if errors:
        return 1
    if args.periksa:
        print("LOLOS")
        return 0
    try:
        result = write_report(report, folder, args.output, pdf=args.pdf)
    except ReportError as error:
        for problem in error.problems:
            print(f"GAGAL      {problem}")
        return 1
    for key in ("html", "pdf"):
        if result[key]:
            print(
                f"OK         {result[key].resolve()} ({result[key].stat().st_size // 1024} KB)"
            )
    return 0


# ---------------------------------------------------------------------------
# Gaya dan skrip halaman
# ---------------------------------------------------------------------------


def _axis_css(suffix: str) -> str:
    """CSS label sumbu untuk satu rentang lebar figure: baris dan lebar
    maksimum dari variabel rentang itu, lalu tulisan tegak jika sumbunya
    berkelas v + `suffix`. :where() menjaga kedua aturan sama kuat, jadi
    aturan rentang yang lebih sempit selalu menang.
    """
    shift = "translateX(calc(var(--p) * -1))"
    return (
        f".ax .at{{grid-row:var(--r{suffix});max-width:calc(var(--w{suffix}) - "
        f"{AXIS_GAP_PX}px);writing-mode:horizontal-tb;transform:{shift};"
        "align-self:auto;line-height:inherit;white-space:normal}"
        f".ax:where(.v{suffix}) .at{{max-width:none;writing-mode:vertical-rl;"
        f"transform:{shift} rotate(180deg);align-self:start;line-height:1.15;"
        "white-space:nowrap}"
    )


def _values_below(name: str) -> str:
    """CSS yang memindahkan label nilai ke baris di bawah batangnya untuk
    grafik batang berkelas `name`, jadi batangnya memakai seluruh lebar.
    Label itu digeser sebanding dengan ujung batangnya supaya tetap di dalam
    grafik.
    """
    return (
        f".bars.{name}{{grid-template-columns:0 minmax(0,1fr) 0}}"
        f".{name} .track .hit{{height:calc(var(--bh) + 15px)}}.{name} .bar{{bottom:15px}}"
        f".{name} .val{{top:auto;bottom:0;left:var(--b);"
        "transform:translateX(calc(var(--b) * -1))}"
        f".{name} .neg .val{{left:var(--a);right:auto;"
        "transform:translateX(calc(var(--a) * -1))}"
    )


LIGHT = (
    "color-scheme:light;--surface:#fff;--text-1:#191919;--text-2:#5f5f5f;"
    "--grid:#e7e7e7;--axis:#b5b5b5;--border:#d9d9d9;--th:#f3f4f6;--how:#f6f6f6;"
    "--boxline:#257de0;--s1:#257de0;--s2:#e0611f;--s3:#7e304f;--base:#8c8c8c;"
    "--bad:#dc3c3d;--bad-text:#b42324;--accent-text:#1f6fc5"
)
DARK = (
    "color-scheme:dark;--surface:#191919;--text-1:#efefef;--text-2:#a3a3a3;"
    "--grid:#303030;--axis:#5a5a5a;--border:#3a3a3a;--th:#242424;--how:#222;"
    "--boxline:#338ced;--s1:#338ced;--s2:#e76624;--s3:#a63f7d;--base:#adadad;"
    "--bad:#eb6263;--bad-text:#eb6263;--accent-text:#6aaef5"
)
DECK_TEXT_FONT = (
    '"Segoe UI Variable Text","Segoe UI",system-ui,-apple-system,"Noto Sans",sans-serif'
)
DECK_TITLE_FONT = (
    '"Segoe UI Variable Display","Segoe UI",system-ui,-apple-system,sans-serif'
)
DECK_SHADOW = "0 1px 2px rgba(20,22,40,.06),0 6px 18px rgba(20,22,40,.05)"
DECK_COVER = f"""
.dk-cover{{display:flex;gap:40px;align-items:flex-start;box-sizing:border-box;min-height:360px;margin:0 0 30px;padding:44px 52px 40px;border-radius:14px;color:#fff;line-height:1.45;font-family:{DECK_TEXT_FONT};background:#12141f;background-image:radial-gradient(520px 420px at 86% 14%,rgba(98,74,210,.55),transparent 70%),radial-gradient(520px 360px at 8% 100%,rgba(40,96,190,.45),transparent 70%),radial-gradient(480px 300px at 60% 96%,rgba(16,140,110,.30),transparent 70%);box-shadow:0 2px 12px rgba(0,0,0,.14);-webkit-print-color-adjust:exact;print-color-adjust:exact}}
.dk-cover *{{box-sizing:border-box}}.dk-cl{{flex:1 1 auto;min-width:0}}
.dk-ck{{display:flex;gap:8px;align-items:center;margin:0;font-size:10.5px;font-weight:600;letter-spacing:.14em;text-transform:uppercase;color:#c9cbe0}}
.dk-ck::before{{content:"";flex:none;width:6px;height:6px;border-radius:50%;background:#5b78ff}}
.dk-cover .dk-h{{margin:34px 0 0;font-family:{DECK_TITLE_FONT};font-size:40px;line-height:1.1;font-weight:800;letter-spacing:-.02em;color:#fff}}
.dk-sub{{max-width:640px;margin:16px 0 0;font-size:14px;color:#d7d9ea}}
.dk-chips{{display:flex;flex-wrap:wrap;gap:8px;margin-top:24px}}
.dk-chip{{padding:6px 11px;border-radius:8px;background:#fff;color:#12131a;font-size:12px;font-weight:600}}
.dk-chip.g{{background:rgba(255,255,255,.12);color:#e7e8f3;font-weight:500}}
.dk-toc{{flex:0 0 330px;max-height:420px;overflow:auto;padding:14px 16px;border:1px solid rgba(255,255,255,.14);border-radius:12px;background:rgba(255,255,255,.06)}}
.dk-toc .t{{margin:0 0 6px;font-size:10px;font-weight:600;letter-spacing:.14em;text-transform:uppercase;color:#c9cbe0}}
.dk-toc ol{{margin:0;padding:0;list-style:none}}.dk-toc li{{padding:5px 0;border-top:1px solid rgba(255,255,255,.10);font-size:12.5px;line-height:1.4}}.dk-toc li:first-child{{border-top:0}}
.dk-toc a{{color:#eef0fa;font-weight:500;text-decoration:none}}.dk-toc a:hover,.dk-toc a:focus-visible{{text-decoration:underline}}
@media (max-width:860px){{.dk-cover{{flex-direction:column;min-height:0;padding:30px 24px}}.dk-toc{{flex-basis:auto;width:100%;max-height:none;overflow:visible}}.dk-cover .dk-h{{font-size:30px}}}}
@media (max-width:420px){{.dk-cover{{gap:22px;padding:22px 16px;border-radius:12px}}.dk-cover .dk-h{{margin-top:22px;font-size:24px}}.dk-toc{{padding:10px 12px}}}}
"""
DECK_LIGHT = f"""
html{{background:#e6e8ef}}
body{{font-family:{DECK_TEXT_FONT};color:#12131a;background:#f4f4f8;background-image:radial-gradient(900px 500px at 100% 0%,#eceaf8 0%,transparent 60%);background-attachment:fixed}}
h2,h3{{font-family:{DECK_TITLE_FONT};letter-spacing:-.01em}}h3{{font-size:17px}}
h2{{font-size:25px;line-height:1.25;margin-top:40px;padding:22px 0 0;border:0;border-top:1px solid #e3e5ec}}
h2::before{{content:"";display:inline-block;width:7px;height:7px;margin-right:10px;border-radius:50%;background:#3f5bd9;vertical-align:middle;position:relative;top:-3px}}
h2.detail{{margin-top:64px;border:0;border-top:3px solid #d5d8e3}}
a{{color:#2f4fd0}}code{{font-family:"Cascadia Mono",Consolas,monospace}}
.answer{{background:#fff;box-shadow:{DECK_SHADOW}}}.path a{{background:#fff}}
.how{{background:#fff;border-left:3px solid #3f5bd9;border-radius:0 10px 10px 0}}
figure{{background:#fff;border:0;border-radius:12px;box-shadow:{DECK_SHADOW}}}img{{border-radius:10px}}
.wrap{{margin:10px 0;background:#fff;border-radius:12px;box-shadow:{DECK_SHADOW}}}.wrap table{{margin:0}}
figure .wrap{{box-shadow:none;border:1px solid #e3e5ec}}
th{{background:#fff;color:#3a3f52;font-size:12.5px;font-weight:600}}
td,th{{border:0;border-bottom:1px solid #eef0f4}}th{{border-bottom-color:#e3e5ec}}tr:last-child td{{border-bottom:0}}td+td,th+th{{border-left:1px solid #f1f2f6}}
"""
DECK_CSS = (
    f"{DECK_COVER}@media (prefers-color-scheme:light),print{{{DECK_LIGHT}}}"
    "@media print{html,body{background:#fff}.dk-cover{break-after:page}"
    ".dk-toc{max-height:none;overflow:visible}"
    ".answer,.wrap,figure{box-shadow:none}figure{border:1px solid #e3e5ec}}"
)

# ---------------------------------------------------------------------------
# Cetak
# ---------------------------------------------------------------------------
#
# CSS ini ada di akhir CSS halaman, jadi ia menang atas aturan layar
# yang sama kuat. Ukuran di dalam body ditulis sebelum diperkecil
# oleh zoom. Tinggi isi kertas A4, yaitu 266 mm, menjadi 300 mm.
# Sampul setinggi 298 mm mengisi satu halaman, dan gambar 220
# mm masih menyisakan tempat untuk judul dan keterangannya.
#
# Tabel boleh menyambung ke halaman berikutnya. Tabel yang selalu pindah
# utuh meninggalkan halaman yang setengah kosong. Garis tepinya ada di
# sel, bukan di kartunya, supaya setiap potongannya tetap tertutup.
#
# Browser menggambar garis di sel bersudut bulat lebih tipis, jadi
# semua sel tepi diberi sudut .1px supaya garisnya sama tebal.
#
# Garis bantu grafik setebal 1px hilang di beberapa pembesaran PDF,
# jadi di cetakan tebalnya 1.5px. Bagian <details> tidak ikut
# dicetak, karena pembaca tidak bisa membukanya di kertas.

PRINT_CSS = f"""
@page{{size:A4;margin:14mm 13mm 17mm;font:8.5pt {DECK_TEXT_FONT};color:#5b6070;@bottom-right{{content:"Halaman " counter(page) " dari " counter(pages);padding-left:8mm;white-space:nowrap}}}}
@page:first{{@bottom-left{{content:none}}@bottom-right{{content:none}}}}
@media print{{
body{{max-width:none;margin:0;padding:0;zoom:.885}}
.dk-cover{{flex-direction:column;min-height:298mm;margin:0;padding:44px 40px;box-shadow:none}}.dk-cover .dk-h{{font-size:40px}}.dk-sub{{font-size:16px}}
.dk-toc{{flex:none;width:100%;margin-top:auto;padding:20px 24px}}.dk-toc ol{{columns:2;column-gap:34px}}.dk-toc li,.dk-toc li:first-child{{border-top:1px solid rgba(255,255,255,.1);break-inside:avoid}}
.answer{{margin:0 0 14px}}h2{{margin-top:26px;padding-top:18px}}.track{{--line:1.5px}}
h2,h3,p:has(+.wrap),p:has(+figure),p:has(+ul){{break-after:avoid}}.answer,.how,figure,p,li,tr{{break-inside:avoid}}
.sumber,tbody tr:first-child,tbody tr:last-child{{break-before:avoid}}
.wrap{{margin:10px 0 12px;border-radius:0;background:none}}wbr{{display:inline}}table{{border-collapse:separate;border-spacing:0}}
th{{border-top:1px solid #e3e5ec}}tr:last-child td{{border-bottom:1px solid #e3e5ec}}tr>:first-child{{border-left:1px solid #e3e5ec}}tr>:last-child{{border-right:1px solid #e3e5ec}}
th,tr:last-child td{{border-radius:.1px}}th:first-child{{border-top-left-radius:12px}}th:last-child{{border-top-right-radius:12px}}tr:last-child td:first-child{{border-bottom-left-radius:12px}}tr:last-child td:last-child{{border-bottom-right-radius:12px}}
figure{{margin:12px 0;padding:10px 12px}}figure img{{display:block;max-height:220mm;margin:0 auto}}img+figcaption{{margin:6px 0 0}}
details,.viz-tip{{display:none}}
}}
"""
CSS = f"""
:root{{{LIGHT}}}
@media (prefers-color-scheme:dark){{:root{{{DARK}}}}}
@media print{{:root{{{LIGHT}}}}}
body{{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;max-width:1080px;margin:24px auto;padding:0 18px;color:var(--text-1);background:var(--surface);line-height:1.6;overflow-wrap:break-word}}
h1{{font-size:26px;line-height:1.3;margin-bottom:4px}}h2{{margin-top:44px;border-bottom:1px solid var(--border);padding-bottom:4px}}
h2.detail{{margin-top:64px;border-bottom:3px solid var(--border)}}h3{{margin-top:26px}}
.meta{{color:var(--text-2);margin-top:0}}.foot{{margin-top:40px;font-size:13px}}
.answer{{border:2px solid var(--boxline);border-radius:10px;padding:14px 20px;margin:18px 0}}
.answer .big{{font-size:21px;font-weight:650;line-height:1.4;margin:0}}.answer ul{{margin:8px 0 2px;padding-left:20px}}.answer li{{margin:3px 0}}
.path{{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin:14px 0 4px;font-size:13px;line-height:1.4}}.path .lbl{{color:var(--text-2);margin-right:2px}}
.path a{{display:inline-flex;align-items:baseline;gap:6px;max-width:100%;padding:3px 10px;border:1px solid var(--border);border-radius:14px;color:var(--text-1);text-decoration:none}}
.path a:hover,.path a:focus-visible{{border-color:var(--boxline)}}.path b{{color:var(--accent-text);font-variant-numeric:tabular-nums}}
.how{{background:var(--how);border-left:4px solid var(--axis);padding:8px 14px;margin:12px 0;font-size:14px}}
.wrap{{overflow-x:auto}}wbr{{display:none}}table{{border-collapse:collapse;margin:10px 0;font-size:14px;width:100%}}
td,th{{border:1px solid var(--border);padding:5px 10px;text-align:left;vertical-align:top}}th{{background:var(--th)}}
td.n,th.n{{text-align:right;font-variant-numeric:tabular-nums}}img{{max-width:100%}}code{{font-size:13px}}
.gl{{display:block;margin-top:4px;font-size:13px;color:var(--text-2)}}.gl b{{color:var(--text-1)}}
.sumber{{margin:-4px 0 12px;font-size:13px;color:var(--text-2)}}
figure{{margin:22px 0;padding:14px 16px;border:1px solid var(--border);border-radius:8px;container:fig/inline-size}}
figcaption{{margin-bottom:6px}}figcaption b{{display:block;font-size:16px}}figcaption span{{display:block;font-size:13px;color:var(--text-2)}}
.legend{{display:flex;flex-wrap:wrap;gap:6px 18px;margin:8px 0 4px;font-size:13px;color:var(--text-2)}}.lg{{display:inline-flex;align-items:center;gap:6px}}
.sw{{width:12px;height:12px;border-radius:3px;display:inline-block;box-sizing:border-box}}
.sw-s1{{background:var(--s1)}}.sw-s2{{background:var(--s2)}}.sw-s3{{background:var(--s3)}}.sw-base{{background:var(--base)}}
.sw-bad{{border:2px solid var(--bad)}}.sw-new{{border:2px solid var(--s1)}}
.bars,.lines,.flow,.legend{{-webkit-print-color-adjust:exact;print-color-adjust:exact}}
.c-s1{{--c:var(--s1)}}.c-s2{{--c:var(--s2)}}.c-s3{{--c:var(--s3)}}.c-base{{--c:var(--base)}}
.hit{{outline:none}}.hit:hover .m,.hit:focus-visible .m{{opacity:.72}}.hit:focus-visible{{outline:1px solid var(--text-2);outline-offset:1px}}
.ax{{display:grid;font-size:11px;line-height:1.35;color:var(--text-2);font-variant-numeric:tabular-nums}}
.at{{grid-column:1;justify-self:start;position:relative;left:var(--p);text-align:center}}{_axis_css("")}
@container fig (width < 40rem){{{_axis_css("l")}}}
.unit{{font-size:11px;line-height:1.35;color:var(--text-2)}}
.bars{{display:grid;grid-template-columns:fit-content(40%) var(--lroom) minmax(0,1fr) var(--rroom);margin-top:6px;font-size:12px}}
.bars .lab{{grid-column:1;align-self:center;padding:2px 8px 2px 0;text-align:right;font-size:12.5px;line-height:1.35}}
.track{{--line:1px;grid-column:3;display:flex;flex-direction:column;justify-content:center;gap:2px;padding:8px 0;background:linear-gradient(to right,transparent calc(var(--z)*(100% - var(--line))),var(--axis) 0 calc(var(--z)*(100% - var(--line)) + var(--line)),transparent 0),repeating-linear-gradient(to right,var(--grid) 0 var(--line),transparent var(--line) calc((100% - var(--line))/var(--n)))}}
.track .hit{{position:relative;display:block;height:var(--bh)}}
.bar{{position:absolute;top:0;bottom:0;left:var(--a);width:calc(var(--b) - var(--a));border-radius:0 4px 4px 0;background:var(--c)}}.neg .bar{{border-radius:4px 0 0 4px}}
.val{{position:absolute;top:50%;left:calc(var(--b) + 6px);transform:translateY(-50%);font-weight:600;line-height:1;white-space:nowrap;font-variant-numeric:tabular-nums}}.neg .val{{left:auto;right:calc(100% - var(--a) + 6px)}}
.bars .ax,.bars .unit{{grid-column:3}}.bars .unit{{text-align:right}}
.lines{{display:grid;grid-template-columns:calc(var(--yw) + 8px) minmax(0,1fr) fit-content(35%);margin-top:6px;padding-top:10px;font-size:11px}}
.ylab{{grid-column:1;position:relative}}.yt{{position:absolute;right:8px;top:var(--y);transform:translateY(-50%);line-height:1;color:var(--text-2);white-space:nowrap;font-variant-numeric:tabular-nums}}
.plot{{grid-column:2;position:relative;height:{PLOT_PX}px}}.plot svg{{position:absolute;inset:0;width:100%;height:100%;overflow:visible}}.plot line,.plot path{{vector-effect:non-scaling-stroke}}
.grid{{stroke:var(--grid);stroke-width:1}}.axis{{stroke:var(--axis);stroke-width:1}}.ln{{fill:none;stroke:var(--c);stroke-width:2;stroke-linecap:round;stroke-linejoin:round}}
.plot .hit{{position:absolute;left:var(--x);top:var(--y);width:24px;height:24px;margin:-12px 0 0 -12px;border-radius:50%}}
.dot{{position:absolute;left:8px;top:8px;width:8px;height:8px;border-radius:50%;background:var(--c);box-shadow:0 0 0 2px var(--surface)}}
.ends{{grid-column:3;height:0;padding-left:10px;font-size:12.5px;line-height:{END_LINE_PX}px}}.end{{display:block;margin-top:var(--m)}}.end .sw{{display:none;margin-right:6px}}
.lines .ax{{grid-column:2;padding-top:10px}}.lines .unit{{grid-column:1/-1}}
@container fig (width < 30rem){{.bars{{grid-template-columns:var(--lroom) minmax(0,1fr) var(--rroom)}}.bars .lab{{grid-column:1/-1;padding:6px 0 0;text-align:left}}.track,.bars .ax,.bars .unit{{grid-column:2}}.plot{{height:200px}}.ends{{grid-row:4;grid-column:1/-1;height:auto;display:flex;flex-wrap:wrap;gap:2px 14px;padding:6px 0 0}}.end{{margin-top:0}}.end .sw{{display:inline-block}}{_axis_css("m")}{_values_below("vb-md")}}}
@container fig (width < 20rem){{{_axis_css("s")}{_values_below("vb-sm")}}}
.flow{{display:flex;flex-wrap:wrap;align-items:center;margin-top:8px}}
.node{{flex:1 1 calc((var(--measure) - 100%) * 999);align-self:stretch;min-width:0;padding:8px 10px;border:1.5px solid var(--axis);border-radius:8px;background:var(--surface);text-align:center;line-height:1.35}}
.node.gagal{{border:2.5px solid var(--bad)}}.node.berubah{{border:2.5px solid var(--s1)}}
.node b{{display:block;font-size:12.5px;font-weight:650}}.nt{{display:block;margin-top:2px;font-size:11px;color:var(--text-2)}}
.mk{{display:block;font-size:11px;font-weight:650}}.mark-gagal{{color:var(--bad-text)}}.mark-berubah{{color:var(--accent-text)}}
.conn{{flex:0 0 max(var(--conn),calc((var(--measure) - 100%) * 999));max-width:100%;container:conn/inline-size}}
.cv{{display:flex;flex-direction:column;align-items:center;padding:0 4px}}.al{{margin-bottom:8px;font-size:11px;line-height:1.3;color:var(--text-2);text-align:center}}
.ar{{align-self:stretch;position:relative;height:0;margin-right:4px;border-top:2px solid var(--axis)}}
.ar::after{{content:"";position:absolute;right:-4px;top:-7px;border:6px solid transparent;border-right:0;border-left:9px solid var(--axis)}}
@container conn (width > 8rem){{.cv{{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;padding:3px 0}}.ar{{grid-area:1/2;width:0;height:24px;margin:0 0 8px;border-top:0;border-left:2px solid var(--axis)}}.ar::after{{right:auto;top:auto;left:-7px;bottom:-9px;border:6px solid transparent;border-bottom:0;border-top:9px solid var(--axis)}}.al{{grid-area:1/3;margin:0 0 0 10px;text-align:left}}}}
details{{margin-top:8px;font-size:14px}}summary{{cursor:pointer;color:var(--text-2)}}
.viz-tip{{position:fixed;z-index:20;background:var(--surface);color:var(--text-1);border:1px solid var(--border);border-radius:6px;padding:6px 10px;font-size:12px;box-shadow:0 2px 10px rgba(0,0,0,.18);pointer-events:none;max-width:340px;line-height:1.45;white-space:pre-line}}
{DECK_CSS}{PRINT_CSS}
"""
SCRIPT = """
(() => {
  const tip = document.createElement('div');
  tip.className = 'viz-tip'; tip.hidden = true; document.body.append(tip);
  const show = (el, x, y) => {
    tip.textContent = el.dataset.tip; tip.hidden = false;
    const box = tip.getBoundingClientRect();
    tip.style.left = Math.min(x + 12, innerWidth - box.width - 8) + 'px';
    tip.style.top = Math.max(8, y - box.height - 12) + 'px';
  };
  document.querySelectorAll('.hit').forEach((el) => {
    el.addEventListener('pointermove', (e) => show(el, e.clientX, e.clientY));
    el.addEventListener('pointerleave', () => { tip.hidden = true; });
    el.addEventListener('focus', () => { const b = el.getBoundingClientRect(); show(el, b.right, b.top); });
    el.addEventListener('blur', () => { tip.hidden = true; });
  });
})();
"""


if __name__ == "__main__":
    sys.exit(main())
