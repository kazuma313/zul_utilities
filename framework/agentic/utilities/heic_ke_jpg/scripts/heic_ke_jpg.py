# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow>=10", "pi-heif>=0.18"]
# ///
"""Konversi foto HEIC/HEIF (format foto iPhone) ke JPG dengan kualitas setinggi mungkin.

Yang dipertahankan:
  - resolusi penuh (tanpa resize)
  - profil warna ICC (misalnya Display P3 dari iPhone), jadi warna tidak pucat
  - metadata EXIF (tanggal ambil, kamera, GPS), dengan Orientation diset ke 1
  - tanggal modifikasi file
Pengaturan JPEG: quality 95 (bisa 100), chroma subsampling 4:4:4, optimized Huffman.

JPEG selalu lossy dan hanya 8-bit. Gambar HEIC 10-bit diturunkan ke 8-bit. Pada quality 95
dengan 4:4:4, selisihnya tidak terlihat mata (PSNR sekitar 46 sampai 54 dB).

Dekoder yang dipakai adalah pi-heif (BSD-3, membawa libheif dan libde265 berlisensi LGPL).
pillow-heif tidak dipakai karena wheel-nya membawa encoder x265 yang berlisensi GPL.

Contoh:
  uv run heic_ke_jpg.py foto.heic
  uv run heic_ke_jpg.py D:/Foto/iPhone -r -o D:/Foto/jpg
  uv run heic_ke_jpg.py D:/Foto -r --quality 100 --workers 8

Juga bisa diimpor: find_inputs, convert_one, convert_all.
"""

from __future__ import annotations

import argparse
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

HEIC_EXT = {".heic", ".heif", ".hif"}


def find_inputs(paths: list[str], recursive: bool) -> tuple[list[tuple[Path, Path]], list[str]]:
    """Pasangan (file, folder_akar) agar struktur subfolder bisa dicerminkan, dan path yang tidak ada."""
    found: list[tuple[Path, Path]] = []
    missing: list[str] = []
    for raw in paths:
        path = Path(raw)
        if path.is_dir():
            items = path.rglob("*") if recursive else path.iterdir()
            found += [(f, path) for f in sorted(items) if f.is_file() and f.suffix.lower() in HEIC_EXT]
        elif path.is_file():
            found.append((path, path.parent))
        else:
            missing.append(str(path))
    return found, missing


def target_path(src: Path, root: Path, out_dir: Path | None, index: int | None) -> Path:
    stem = src.stem if index is None else f"{src.stem}_{index}"
    if out_dir is None:
        return src.with_name(stem + ".jpg")
    return out_dir / src.parent.relative_to(root) / (stem + ".jpg")


def to_rgb8(img, background=(255, 255, 255)):
    """Ke RGB 8-bit. Transparansi diratakan ke latar putih, karena JPEG tidak punya alpha."""
    from PIL import Image

    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        flat = Image.new("RGB", rgba.size, background)
        flat.paste(rgba, mask=rgba.getchannel("A"))
        return flat
    if img.mode != "RGB":
        return img.convert("RGB")
    return img


def fixed_exif(img) -> bytes | None:
    """EXIF asli dengan Orientation=1, karena piksel sudah diputar saat dekode.

    Tanpa ini, Windows Photos dan browser memutar foto dua kali.
    """
    exif = img.getexif()
    if not exif:
        return None
    exif[0x0112] = 1
    return exif.tobytes()


def psnr(a, b) -> float:
    from PIL import ImageChops, ImageStat

    diff = ImageChops.difference(a, b)
    mse = sum(v * v for v in ImageStat.Stat(diff).rms) / 3
    return float("inf") if mse == 0 else 20 * math.log10(255 / math.sqrt(mse))


def convert_one(src: str, root: str, out_dir: str | None, quality: int = 95, overwrite: bool = False,
                all_images: bool = False, verify: bool = False) -> list[str]:
    """Konversi satu file. Mengembalikan baris `[ok] ...` atau `[ada] ...` per JPG."""
    from PIL import Image, ImageOps
    from pi_heif import register_heif_opener

    register_heif_opener()
    src_path, root_path = Path(src), Path(root)
    out_path = Path(out_dir) if out_dir else None
    lines: list[str] = []

    with Image.open(src_path) as im:
        count = getattr(im, "n_frames", 1)
        frames = range(count) if (all_images and count > 1) else [None]
        for k in frames:
            if k is not None:
                im.seek(k)
            dst = target_path(src_path, root_path, out_path, None if k is None else k + 1)
            if dst.exists() and not overwrite:
                lines.append(f"[ada] {dst.name} (pakai --overwrite untuk menimpa)")
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)

            # libheif sudah memutar piksel dan melaporkan Orientation 1,
            # jadi exif_transpose hanya untuk sisa orientasi EXIF.
            frame = ImageOps.exif_transpose(im.copy()) if im.getexif().get(0x0112, 1) != 1 else im.copy()
            rgb = to_rgb8(frame)
            options = {"quality": quality, "subsampling": 0, "optimize": True}
            icc = im.info.get("icc_profile")
            if icc:
                options["icc_profile"] = icc
            exif = fixed_exif(im)
            if exif:
                options["exif"] = exif

            # Ditulis ke .part lalu di-rename, jadi konversi yang
            # terputus tidak meninggalkan JPG setengah jadi.
            tmp = dst.with_suffix(".jpg.part")
            rgb.save(tmp, "JPEG", **options)
            os.replace(tmp, dst)
            stat = src_path.stat()
            os.utime(dst, (stat.st_atime, stat.st_mtime))

            line = f"[ok] {src_path.name} -> {dst.name}  {rgb.width}x{rgb.height}"
            line += f"  {stat.st_size / 1e6:.1f}MB -> {dst.stat().st_size / 1e6:.1f}MB"
            line += "  ICC" if icc else "  (tanpa ICC)"
            if verify:
                with Image.open(dst) as back:
                    line += f"  PSNR {psnr(rgb, back.convert('RGB')):.1f} dB"
            lines.append(line)
    return lines


def convert_all(items: list[tuple[Path, Path]], out_dir: str | None, quality: int = 95, overwrite: bool = False,
                all_images: bool = False, verify: bool = False, workers: int = 1, emit=print) -> dict:
    """Konversi banyak file. File yang gagal tidak menghentikan yang lain.

    workers=1 berjalan di proses ini; angka lebih besar memakai beberapa proses (hanya dari CLI,
    karena proses anak harus bisa mengimpor modul ini).
    """
    counts = {"dibuat": 0, "dilewati": 0, "gagal": 0, "file_gagal": []}

    def record(lines: list[str]) -> None:
        for line in lines:
            emit(line)
            counts["dibuat"] += line.startswith("[ok]")
            counts["dilewati"] += line.startswith("[ada]")

    def failed(path: Path, error: Exception) -> None:
        counts["gagal"] += 1
        counts["file_gagal"].append(str(path))
        emit(f"[gagal] {path}: {error}")

    args = (out_dir, quality, overwrite, all_images, verify)
    if workers <= 1:
        for path, root in items:
            try:
                record(convert_one(str(path), str(root), *args))
            except Exception as error:  # noqa: BLE001 - file rusak atau varian HEIF yang tidak didukung
                failed(path, error)
        return counts

    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs = {pool.submit(convert_one, str(path), str(root), *args): path for path, root in items}
        for job in as_completed(jobs):
            try:
                record(job.result())
            except Exception as error:  # noqa: BLE001 - file rusak atau varian HEIF yang tidak didukung
                failed(jobs[job], error)
    return counts


def summary(counts: dict) -> str:
    return f"Selesai: {counts['dibuat']} JPG dibuat, {counts['dilewati']} dilewati (sudah ada), {counts['gagal']} gagal."


def main() -> int:
    parser = argparse.ArgumentParser(description="Konversi HEIC/HEIF ke JPG kualitas tinggi.")
    parser.add_argument("inputs", nargs="+", help="file .heic atau folder")
    parser.add_argument("-o", "--out", help="folder tujuan (default: di samping file asli)")
    parser.add_argument("-r", "--recursive", action="store_true", help="masuk ke subfolder")
    parser.add_argument("-q", "--quality", type=int, default=95, help="kualitas JPEG 1-100 (default 95)")
    parser.add_argument("--overwrite", action="store_true", help="timpa JPG yang sudah ada")
    parser.add_argument("--all-images", action="store_true",
                        help="ekspor semua gambar dalam satu HEIC (burst/sekuens) sebagai _1, _2, ...")
    parser.add_argument("--verify", action="store_true", help="cetak PSNR hasil terhadap dekode HEIC")
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    args = parser.parse_args()

    if not 1 <= args.quality <= 100:
        parser.error("--quality harus 1-100")
    items, missing = find_inputs(args.inputs, args.recursive)
    for path in missing:
        print(f"[lewati] tidak ditemukan: {path}", file=sys.stderr)
    if not items:
        print("Tidak ada file .heic/.heif ditemukan.")
        return 1

    print(f"{len(items)} file, quality {args.quality}, subsampling 4:4:4, {args.workers} proses")
    counts = convert_all(items, args.out, args.quality, args.overwrite, args.all_images, args.verify,
                         args.workers)
    print(summary(counts))
    return 0 if counts["gagal"] == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
