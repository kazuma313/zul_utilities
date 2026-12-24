"""Pembungkus Python untuk skill Photo Dump (recap foto dan klip yang jatuh di ketukan lagu).

Model di agent yang menyusun dump.json: ia melihat lembar pratinjau, memperbaiki fokus,
detik mulai, atau urutan, lalu meminta proxy dan plan.json dibuat. File ini memberi
langkah-langkah itu sebagai fungsi biasa dan tool LangChain:

    from skills.photo_dump.photo_dump_skill import salin_template, pratinjau_dump, siapkan_dump

    salin_template("proyek/recap-foto")                       # template Remotion
    pratinjau_dump("footage/dump.json", "proyek/lembar.jpg")  # lihat gambarnya dulu
    siapkan_dump("footage/dump.json", "proyek/recap-foto")    # proxy dan plan.json

Rendernya lewat Remotion (`npm install`, lalu `npm run render`) karena butuh Node.js.
Semua fungsi mengembalikan teks pendek dan tidak pernah melempar exception. Butuh ffmpeg
dan ffprobe di PATH, dan skill clip di folder sebelahnya. Lembar pratinjau dan folder
proyek harus berada di dalam `PHOTO_DUMP_ROOT` (bawaan folder kerja), jadi path dari
model tidak bisa menulis di luar folder itu.
"""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
from pathlib import Path

_HERE = Path(__file__).resolve().parent
TEMPLATE = _HERE / "assets" / "template"


def _script(name: str):
    """Impor scripts/<name>.py tanpa menaruh namanya di sys.modules."""
    spec = importlib.util.spec_from_file_location(
        f"_photo_dump_{name}", _HERE / "scripts" / f"{name}.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_dump = _script("build_dump")
_ERRORS = (_dump.PlanError, RuntimeError, subprocess.CalledProcessError, OSError)


def _outside_root(path: str) -> str:
    """Teks GAGAL bila path berada di luar PHOTO_DUMP_ROOT, atau teks kosong bila aman."""
    root = Path(os.environ.get("PHOTO_DUMP_ROOT", ".")).resolve()
    if Path(path).resolve().is_relative_to(root):
        return ""
    return f"GAGAL {path} berada di luar {root}. Pakai path di dalam folder itu, atau atur PHOTO_DUMP_ROOT."


def _ffmpeg_missing() -> str:
    missing = [
        tool for tool in ("ffmpeg", "ffprobe") if _dump.pf.find_program(tool) is None
    ]
    return (
        f"GAGAL {' dan '.join(missing)} tidak ada di PATH. Install ffmpeg lebih dulu."
        if missing
        else ""
    )


def salin_template(folder_tujuan: str) -> str:
    """Salin template Remotion ke folder baru. Folder yang sudah berisi tidak ditimpa."""
    problem = _outside_root(folder_tujuan)
    if problem:
        return problem
    target = Path(folder_tujuan)
    if target.exists() and any(target.iterdir()):
        return f"GAGAL {target} sudah berisi file. Pilih folder baru supaya tidak ada yang tertimpa."
    shutil.copytree(
        TEMPLATE,
        target,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("node_modules", "out"),
    )
    return f"OK {target}\nLangkah berikutnya: cd {target} && npm install"


def pratinjau_dump(path_dump: str, path_jpg: str) -> str:
    """Buat lembar pratinjau semua slot di dump.json tanpa encoding video."""
    if Path(path_jpg).suffix.lower() != ".jpg":
        return f"GAGAL {path_jpg}: lembar pratinjau harus berakhiran .jpg."
    problem = _outside_root(path_jpg) or _ffmpeg_missing()
    if problem:
        return problem
    try:
        count = _dump.preview(Path(path_dump), Path(path_jpg), emit=lambda line: None)
    except _ERRORS as error:
        return f"GAGAL {error}"
    return (
        f"OK {path_jpg} ({count} slot). Kotak hijau: orang yang dijaga tetap terlihat. Putih: "
        "bagian yang terlihat di tema full. Merah: bagian kartu yang tertutup kredit. Perbaiki "
        "focus, in, atau urutan di dump.json bila ada yang salah, lalu buat pratinjau lagi."
    )


def siapkan_dump(path_dump: str, folder_proyek: str) -> str:
    """Buat proxy footage dan src/dump/plan.json di proyek hasil salin_template."""
    problem = _outside_root(folder_proyek) or _ffmpeg_missing()
    if problem:
        return problem
    project = Path(folder_proyek)
    if not (project / "src" / "dump").is_dir():
        return f"GAGAL {project} bukan proyek Photo Dump. Jalankan salin_template lebih dulu."
    lines: list[str] = []
    try:
        summary = _dump.build(Path(path_dump), project, emit=lines.append)
    except _ERRORS as error:
        return "\n".join([*lines, f"GAGAL {error}"])
    notes = [line for line in lines if line.startswith("PERINGATAN")]
    return "\n".join(
        [*notes, f"OK {summary['slots']} slot, video {summary['seconds']:.1f} dtk."]
    )


def _make_tools():
    try:
        from langchain_core.tools import tool
    except ImportError:  # pragma: no cover - langchain-core tidak ter-install
        return None, None

    @tool
    def pratinjau_dump_tool(path_dump: str, path_jpg: str) -> str:
        """Buat lembar pratinjau slot di dump.json video Photo Dump. Lihat gambarnya sebelum build."""
        return pratinjau_dump(path_dump, path_jpg)

    @tool
    def siapkan_dump_tool(path_dump: str, folder_proyek: str) -> str:
        """Buat proxy footage dan plan.json Photo Dump di proyek Remotion yang sudah disalin."""
        return siapkan_dump(path_dump, folder_proyek)

    return pratinjau_dump_tool, siapkan_dump_tool


pratinjau_dump_tool, siapkan_dump_tool = _make_tools()

__all__ = [
    "pratinjau_dump",
    "pratinjau_dump_tool",
    "salin_template",
    "siapkan_dump",
    "siapkan_dump_tool",
]
