"""Pembungkus Python untuk utility laporan HTML satu file.

Semua pekerjaan ada di `scripts/build_report.py` (library standar saja). File ini
memanggilnya dari Python dan dari agent LangChain:

    from utilities.laporan_html.laporan_html_skill import buat_laporan, periksa_laporan

    hasil = periksa_laporan(isi_json)                  # LOLOS, atau GAGAL beserta perbaikannya
    hasil = buat_laporan(isi_json, "uji-cache")        # hasil/uji-cache/report.html
    hasil = buat_laporan(isi_json, "uji-cache", pdf=True)

`isi_json` boleh berupa dict, teks JSON, atau teks JSON yang dibungkus tanda ```
(model kecil sering begitu). Bentuknya sama dengan contoh/kosong.json. Kedua
fungsi mengembalikan teks pendek yang bisa dibaca model dan tidak pernah
melempar exception.

Berkas ditulis di bawah `LAPORAN_OUTPUT_DIR` (bawaan `./hasil`), di subfolder yang
namanya hanya huruf, angka, `_`, `-`, dan `.`, jadi nama folder dari model tidak bisa
keluar dari folder itu. Path gambar yang relatif dibaca dari subfolder itu.
"""

from __future__ import annotations

import importlib
import json
import os
import re
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent / "scripts"
FOLDER_NAME = re.compile(r"[\w.-]{1,60}")


def _load_builder():
    """Impor scripts/build_report.py tanpa meninggalkan namanya di sys.modules."""
    aside = sys.modules.pop("build_report", None)
    sys.path.insert(0, str(_SCRIPTS))
    try:
        return importlib.import_module("build_report")
    finally:
        sys.modules.pop("build_report", None)
        if aside is not None:
            sys.modules["build_report"] = aside
        sys.path.remove(str(_SCRIPTS))


_builder = _load_builder()


def _read(isi) -> tuple[dict | None, str]:
    if isinstance(isi, dict):
        return isi, ""
    text = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", str(isi).strip())
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        return (
            None,
            "GAGAL      isian bukan JSON. Jawab hanya dengan JSON seperti contoh/kosong.json.",
        )
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError as error:
        return None, (
            f"GAGAL      JSON rusak di baris {error.lineno}: {error.msg}. Biasanya koma "
            "kurang atau berlebih, atau tanda kutip tidak berpasangan."
        )
    if not isinstance(data, dict):
        return (
            None,
            "GAGAL      isian harus satu objek JSON seperti contoh/kosong.json.",
        )
    return data, ""


def _lines(errors: list[str], warnings: list[str]) -> list[str]:
    return [f"PERINGATAN {w}" for w in warnings] + [f"GAGAL      {e}" for e in errors]


def periksa_laporan(isi_json, folder: str | os.PathLike = ".") -> str:
    """Periksa isi laporan tanpa menulis file.

    Mengembalikan baris GAGAL dan PERINGATAN beserta cara memperbaikinya, lalu LOLOS
    atau BELUM LOLOS. Perbaiki yang GAGAL, lalu panggil lagi sampai LOLOS. `folder`
    adalah tempat mencari gambar yang path-nya relatif.
    """
    data, problem = _read(isi_json)
    if data is None:
        return problem
    errors, warnings = _builder.check_report(data, Path(folder))
    verdict = "BELUM LOLOS" if errors else "LOLOS"
    return "\n".join([*_lines(errors, warnings), verdict])


def buat_laporan(isi_json, folder_keluar: str = "laporan", pdf: bool = False) -> str:
    """Periksa lalu tulis report.json dan report.html, dan report.pdf bila `pdf=True`.

    `folder_keluar` adalah nama folder saja, di bawah LAPORAN_OUTPUT_DIR (bawaan
    ./hasil). Bila isinya belum lolos, tidak ada yang ditulis dan pesannya
    dikembalikan.
    """
    data, problem = _read(isi_json)
    if data is None:
        return problem
    name = str(folder_keluar)
    if not FOLDER_NAME.fullmatch(name) or name in {".", ".."}:
        return (
            "GAGAL      nama folder hanya boleh berisi huruf, angka, _, -, dan titik, "
            "tanpa garis miring."
        )
    target = Path(os.environ.get("LAPORAN_OUTPUT_DIR", "hasil")).resolve() / name
    errors, warnings = _builder.check_report(data, target)
    if errors:
        return "\n".join([*_lines(errors, warnings), "BELUM LOLOS"])
    source = target / "report.json"
    try:
        target.mkdir(parents=True, exist_ok=True)
        source.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        result = _builder.write_report(data, target, pdf=pdf)
    except _builder.ReportError as error:
        return "\n".join([*_lines(error.problems, warnings), "BELUM LOLOS"])
    except OSError as error:
        return f"GAGAL      tidak bisa menulis ke {target}: {error.strerror or error}."
    written = [source, result["html"], *([result["pdf"]] if result["pdf"] else [])]
    lines = _lines([], warnings) + [f"OK         {path}" for path in written]
    return "\n".join(lines)


def _make_tools():
    try:
        from langchain_core.tools import tool
    except ImportError:  # pragma: no cover - langchain-core tidak ter-install
        return None, None

    @tool
    def periksa_laporan_tool(isi_json: str) -> str:
        """Periksa report.json laporan HTML. Perbaiki baris GAGAL, ulangi sampai LOLOS."""
        return periksa_laporan(isi_json)

    @tool
    def buat_laporan_tool(isi_json: str, folder_keluar: str = "laporan") -> str:
        """Tulis report.html satu file dari report.json yang sudah LOLOS pemeriksaan."""
        return buat_laporan(isi_json, folder_keluar)

    return periksa_laporan_tool, buat_laporan_tool


periksa_laporan_tool, buat_laporan_tool = _make_tools()

__all__ = [
    "periksa_laporan",
    "buat_laporan",
    "periksa_laporan_tool",
    "buat_laporan_tool",
]
