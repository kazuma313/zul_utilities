"""Pembungkus Python untuk utility konversi HEIC ke JPG.

Semua pekerjaan ada di `scripts/heic_ke_jpg.py` (Pillow dan pi-heif). File ini
memanggilnya dari Python dan dari agent LangChain:

    from utilities.heic_ke_jpg.heic_ke_jpg_skill import konversi_heic

    hasil = konversi_heic("D:/Foto/iPhone", folder_keluar="D:/Foto/jpg", rekursif=True)

Fungsi ini mengembalikan teks pendek yang bisa dibaca model, diakhiri baris
ringkasan "Selesai: ...", dan tidak pernah melempar exception. File HEIC asli
tidak pernah diubah atau dihapus, dan JPG yang sudah ada dilewati kecuali
`timpa=True`.

Tool `konversi_heic_tool` hanya menulis JPG di dalam `HEIC_ROOT` (bawaannya
folder kerja), jadi path dari model tidak bisa menulis di luar folder itu.
Fungsi `konversi_heic` tidak dibatasi karena dipanggil dari kode sendiri.
"""

from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent / "scripts"
MAX_BARIS = 40


def _load_converter():
    """Impor scripts/heic_ke_jpg.py tanpa meninggalkan namanya di sys.modules."""
    aside = sys.modules.pop("heic_ke_jpg", None)
    sys.path.insert(0, str(_SCRIPTS))
    try:
        return importlib.import_module("heic_ke_jpg")
    finally:
        sys.modules.pop("heic_ke_jpg", None)
        if aside is not None:
            sys.modules["heic_ke_jpg"] = aside
        sys.path.remove(str(_SCRIPTS))


_converter = _load_converter()


def konversi_heic(
    path: str,
    folder_keluar: str = "",
    rekursif: bool = False,
    kualitas: int = 95,
    timpa: bool = False,
    semua_gambar: bool = False,
) -> str:
    """Konversi satu file atau satu folder HEIC/HEIF ke JPG quality tinggi (4:4:4, ICC dan EXIF ikut).

    Args:
        path: File .heic atau folder berisi file .heic.
        folder_keluar: Folder tujuan; struktur subfolder dicerminkan. Kosong: JPG di samping file asli.
        rekursif: Masuk ke subfolder.
        kualitas: Kualitas JPEG 1 sampai 100.
        timpa: Timpa JPG yang sudah ada.
        semua_gambar: Ekspor semua gambar dalam satu HEIC (burst) sebagai _1.jpg, _2.jpg, dan seterusnya.
    """
    try:
        import pi_heif  # noqa: F401
    except ImportError:
        return "GAGAL pi-heif belum ter-install. Jalankan: pip install pi-heif pillow"
    try:
        kualitas = int(kualitas)
    except (TypeError, ValueError):
        return f"GAGAL kualitas harus angka 1 sampai 100, bukan {kualitas!r}."
    if not 1 <= kualitas <= 100:
        return f"GAGAL kualitas harus 1 sampai 100, bukan {kualitas}."

    items, missing = _converter.find_inputs([str(path)], rekursif)
    if missing:
        return f"GAGAL tidak ditemukan: {missing[0]}"
    if not items:
        tip = "" if rekursif else " Coba rekursif=True bila fotonya ada di subfolder."
        return f"GAGAL tidak ada file .heic/.heif di {path}.{tip}"

    lines: list[str] = []
    counts = _converter.convert_all(
        items, folder_keluar or None, kualitas, timpa, semua_gambar, False, workers=1, emit=lines.append
    )
    if len(lines) > MAX_BARIS:
        hidden = len(lines) - MAX_BARIS
        failed = [line for line in lines[MAX_BARIS:] if line.startswith("[gagal]")]
        lines = lines[:MAX_BARIS] + [f"... {hidden} baris lain tidak ditampilkan"] + failed
    return "\n".join([*lines, _converter.summary(counts)])


def _outside_root(path: str) -> str:
    """Teks GAGAL bila path berada di luar HEIC_ROOT, atau teks kosong bila aman ditulis."""
    root = Path(os.environ.get("HEIC_ROOT", ".")).resolve()
    if Path(path).resolve().is_relative_to(root):
        return ""
    return f"GAGAL {path} berada di luar {root}. Pakai path di dalam folder itu, atau atur HEIC_ROOT."


def _make_tool():
    try:
        from langchain_core.tools import tool
    except ImportError:  # pragma: no cover - langchain-core tidak ter-install
        return None

    @tool
    def konversi_heic_tool(path: str, folder_keluar: str = "", rekursif: bool = False, kualitas: int = 95) -> str:
        """Ubah foto iPhone .heic/.heif menjadi .jpg tanpa turun kualitas yang terlihat.

        Pakai saat pengguna ingin membuka, mengunggah, atau mengedit foto HEIC di aplikasi yang tidak
        mendukungnya. File asli tidak diubah. Laporkan baris "Selesai: ..." dan nama file yang gagal.
        """
        # Tanpa folder_keluar, JPG ditulis di samping file asli, jadi path itulah yang diperiksa.
        problem = _outside_root(folder_keluar or path)
        return problem or konversi_heic(path, folder_keluar, rekursif, kualitas)

    return konversi_heic_tool


konversi_heic_tool = _make_tool()

__all__ = ["konversi_heic", "konversi_heic_tool"]
