"""Pembungkus Python untuk utility dokumen induk sistem.

Semua pekerjaan ada di `scripts/build_handbook.py` (library standar saja). File ini
memanggilnya dari Python dan dari agent LangChain:

    from utilities.dokumen_induk.dokumen_induk_skill import (
        buat_dokumen_induk,
        periksa_dokumen_induk,
    )

    hasil = periksa_dokumen_induk("docs/handbook.json")   # LOLOS, atau GAGAL
    hasil = buat_dokumen_induk("docs/handbook.json")      # HTML di folder docs/

Kedua fungsi mengembalikan teks pendek yang bisa dibaca model dan tidak pernah
melempar exception. Halaman HTML selalu ditulis di folder handbook.json itu
sendiri, dan handbook.json harus berada di dalam `DOKUMEN_INDUK_ROOT` (bawaan
folder kerja), jadi path dari model tidak bisa menulis di luar folder itu.
"""

from __future__ import annotations

import importlib
import json
import os
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent / "scripts"
_MODULES = (
    "build_handbook",
    "handbook_diagrams",
    "handbook_library",
    "handbook_simulator",
)


def _load_builder():
    """Impor scripts/build_handbook.py tanpa meninggalkan namanya di sys.modules."""
    aside = {name: sys.modules.pop(name) for name in _MODULES if name in sys.modules}
    sys.path.insert(0, str(_SCRIPTS))
    try:
        return importlib.import_module("build_handbook")
    finally:
        for name in _MODULES:
            sys.modules.pop(name, None)
        sys.modules.update(aside)
        sys.path.remove(str(_SCRIPTS))


_builder = _load_builder()


def _read(path) -> tuple[dict | None, Path | None, str]:
    root = Path(os.environ.get("DOKUMEN_INDUK_ROOT", ".")).resolve()
    source = Path(path).resolve()
    if not source.is_relative_to(root):
        return (
            None,
            None,
            (
                f"GAGAL      {path} berada di luar {root}. Pakai handbook.json di dalam "
                "folder itu, atau atur DOKUMEN_INDUK_ROOT."
            ),
        )
    try:
        text = source.read_text(encoding="utf-8")
    except OSError as error:
        return (
            None,
            None,
            (f"GAGAL      {path} tidak bisa dibaca: {error.strerror or error}."),
        )
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        return (
            None,
            None,
            (
                f"GAGAL      JSON rusak di baris {error.lineno}: {error.msg}. Biasanya koma "
                "kurang atau berlebih, atau tanda kutip tidak berpasangan."
            ),
        )
    except ValueError as error:
        return None, None, f"GAGAL      {path} tidak bisa dibaca: {error}."
    return data, source.parent, ""


def _lines(errors: list[str], warnings: list[str]) -> list[str]:
    return [f"PERINGATAN {w}" for w in warnings] + [f"GAGAL      {e}" for e in errors]


def periksa_dokumen_induk(path: str | os.PathLike, strict: bool = False) -> str:
    """Periksa handbook.json tanpa menulis file.

    Mengembalikan baris GAGAL dan PERINGATAN beserta cara memperbaikinya, lalu LOLOS
    atau BELUM LOLOS. Dengan `strict=True`, peringatan juga membuat BELUM LOLOS.
    """
    data, folder, problem = _read(path)
    if data is None:
        return problem
    plan = _builder.prepare(data, folder)
    failed = bool(plan.errors) or (strict and bool(plan.warnings))
    verdict = "BELUM LOLOS" if failed else "LOLOS"
    return "\n".join([*_lines(plan.errors, plan.warnings), verdict])


def buat_dokumen_induk(
    path: str | os.PathLike, strict: bool = False, fetch: bool = False
) -> str:
    """Periksa lalu tulis semua halaman HTML di folder handbook.json.

    Bila isinya belum lolos, tidak ada yang ditulis dan pesannya dikembalikan.
    Dengan `fetch=True`, git fetch berjalan dulu, lalu commit setiap halaman
    dibandingkan dengan origin/<cabang>.
    """
    data, folder, problem = _read(path)
    if data is None:
        return problem
    plan = _builder.prepare(data, folder, fetch=fetch)
    if plan.errors or (strict and plan.warnings):
        return "\n".join([*_lines(plan.errors, plan.warnings), "BELUM LOLOS"])
    try:
        written = _builder.write_site(plan)
    except OSError as error:
        return (
            f"GAGAL      tidak bisa menulis ke {plan.out}: {error.strerror or error}."
        )
    return "\n".join(
        [*_lines([], plan.warnings), *(f"OK         {p}" for p in written)]
    )


def _make_tools():
    try:
        from langchain_core.tools import tool
    except ImportError:  # pragma: no cover - langchain-core tidak ter-install
        return None, None

    @tool
    def periksa_dokumen_induk_tool(path: str) -> str:
        """Periksa handbook.json dokumen induk. Perbaiki baris GAGAL, ulangi sampai LOLOS."""
        return periksa_dokumen_induk(path)

    @tool
    def buat_dokumen_induk_tool(path: str) -> str:
        """Tulis halaman HTML dokumen induk dari handbook.json yang sudah LOLOS."""
        return buat_dokumen_induk(path)

    return periksa_dokumen_induk_tool, buat_dokumen_induk_tool


periksa_dokumen_induk_tool, buat_dokumen_induk_tool = _make_tools()

__all__ = [
    "periksa_dokumen_induk",
    "buat_dokumen_induk",
    "periksa_dokumen_induk_tool",
    "buat_dokumen_induk_tool",
]
