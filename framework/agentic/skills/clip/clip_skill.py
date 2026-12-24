"""Pembungkus Python untuk skill Clip (video recap akhir tahun ala kredit film).

Model di agent yang memilih momen: ia melihat lembar pratinjau crop, memperbaiki plan.json, lalu
meminta footage di-encode. File ini memberi langkah-langkah itu sebagai fungsi biasa dan tool
LangChain:

    from skills.clip.clip_skill import salin_template, pratinjau_rencana, siapkan_footage

    salin_template("proyek/recap-2026")                         # template Remotion, tanpa node_modules
    pratinjau_rencana("proyek/plan.json", "proyek/crops.jpg")    # lihat gambarnya, perbaiki crop_y
    siapkan_footage("proyek/plan.json", "proyek/recap-2026")     # public/footage/*.mp4 + footage.json

Rendernya tetap lewat Remotion (`npm install`, lalu `npx remotion render`) karena butuh Node.js.
Semua fungsi mengembalikan teks pendek dan tidak pernah melempar exception. Butuh ffmpeg dan
ffprobe di PATH. Lembar pratinjau dan folder proyek harus berada di dalam `CLIP_ROOT` (bawaan
folder kerja), jadi path dari model tidak bisa menulis di luar folder itu.
"""

from __future__ import annotations

import importlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_SCRIPTS = _HERE / "scripts"
TEMPLATE = _HERE / "assets" / "template"
FPS = 30
TAIL_FRAMES = 131  # outro 64 + fade 39 + hitam 28


def _load(name: str):
    """Impor scripts/<name>.py tanpa meninggalkan namanya di sys.modules."""
    aside = sys.modules.pop(name, None)
    sys.path.insert(0, str(_SCRIPTS))
    try:
        return importlib.import_module(name)
    finally:
        sys.modules.pop(name, None)
        if aside is not None:
            sys.modules[name] = aside
        sys.path.remove(str(_SCRIPTS))


_footage = _load("prepare_footage")


def durasi_video(jumlah_klip: int, intro_frames: int = 154, clip_frames: int = 12) -> float:
    """Panjang video dalam detik: intro + montase + outro, fade, dan ekor hitam."""
    return (intro_frames + jumlah_klip * clip_frames + TAIL_FRAMES) / FPS


def _outside_root(path: str) -> str:
    """Teks GAGAL bila path berada di luar CLIP_ROOT, atau teks kosong bila aman ditulis."""
    root = Path(os.environ.get("CLIP_ROOT", ".")).resolve()
    if Path(path).resolve().is_relative_to(root):
        return ""
    return f"GAGAL {path} berada di luar {root}. Pakai path di dalam folder itu, atau atur CLIP_ROOT."


def _ffmpeg_missing() -> str:
    missing = [tool for tool in ("ffmpeg", "ffprobe") if _footage.find_program(tool) is None]
    return f"GAGAL {' dan '.join(missing)} tidak ada di PATH. Install ffmpeg lebih dulu." if missing else ""


def salin_template(folder_tujuan: str) -> str:
    """Salin template Remotion ke folder baru. Folder yang sudah berisi tidak ditimpa."""
    problem = _outside_root(folder_tujuan)
    if problem:
        return problem
    target = Path(folder_tujuan)
    if target.exists() and any(target.iterdir()):
        return f"GAGAL {target} sudah berisi file. Pilih folder baru supaya tidak ada yang tertimpa."
    shutil.copytree(TEMPLATE, target, dirs_exist_ok=True, ignore=shutil.ignore_patterns("node_modules", "out"))
    return f"OK {target}\nLangkah berikutnya: cd {target} && npm install"


def pratinjau_rencana(path_plan: str, path_jpg: str, intro_frames: int = 154, clip_frames: int = 12) -> str:
    """Buat lembar pratinjau crop dari plan.json tanpa encoding video."""
    if Path(path_jpg).suffix.lower() != ".jpg":
        return f"GAGAL {path_jpg}: lembar pratinjau harus berakhiran .jpg."
    problem = _outside_root(path_jpg) or _ffmpeg_missing()
    if problem:
        return problem
    try:
        count = _footage.preview_plan(Path(path_plan), Path(path_jpg), intro_frames / FPS, clip_frames / FPS)
    except (_footage.PlanError, RuntimeError, subprocess.CalledProcessError, OSError) as error:
        return f"GAGAL {error}"
    return (f"OK {path_jpg} ({count} momen: hero, {count - 2} klip montase, outro). Periksa wajah dan horizon "
            "di setiap kotak; ubah crop_y di plan.json bila ada yang terpotong, lalu buat pratinjau lagi.")


def siapkan_footage(path_plan: str, folder_proyek: str, intro_frames: int = 154, clip_frames: int = 12) -> str:
    """Encode setiap momen di plan.json ke folder proyek dan tulis src/clip/footage.json."""
    problem = _outside_root(folder_proyek) or _ffmpeg_missing()
    if problem:
        return problem
    project = Path(folder_proyek)
    if not (project / "src" / "clip").is_dir():
        return f"GAGAL {project} bukan proyek Clip. Jalankan salin_template lebih dulu."
    lines: list[str] = []
    try:
        count = _footage.render_plan(Path(path_plan), project, intro_frames / FPS, clip_frames / FPS, emit=lines.append)
    except (_footage.PlanError, RuntimeError, subprocess.CalledProcessError, OSError) as error:
        return "\n".join([*lines, f"GAGAL {error}"])
    seconds = durasi_video(count, intro_frames, clip_frames)
    return "\n".join([*lines[-3:], f"OK {count} klip montase, video sekitar {seconds:.1f} dtk."])


def _make_tools():
    try:
        from langchain_core.tools import tool
    except ImportError:  # pragma: no cover - langchain-core tidak ter-install
        return None, None

    @tool
    def pratinjau_clip_tool(path_plan: str, path_jpg: str) -> str:
        """Buat lembar pratinjau crop untuk plan.json video Clip. Lihat gambarnya sebelum encoding."""
        return pratinjau_rencana(path_plan, path_jpg)

    @tool
    def siapkan_footage_clip_tool(path_plan: str, folder_proyek: str) -> str:
        """Encode footage dari plan.json yang crop-nya sudah diperiksa ke proyek Remotion Clip."""
        return siapkan_footage(path_plan, folder_proyek)

    return pratinjau_clip_tool, siapkan_footage_clip_tool


pratinjau_clip_tool, siapkan_footage_clip_tool = _make_tools()

__all__ = [
    "durasi_video",
    "salin_template",
    "pratinjau_rencana",
    "siapkan_footage",
    "pratinjau_clip_tool",
    "siapkan_footage_clip_tool",
]
