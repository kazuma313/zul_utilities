"""Siapkan footage untuk template Clip.

Memotong segmen pendek, meng-crop ke 16:9, menormalkan ke 1920x1080 / 30 fps / H.264 tanpa
audio, menyalinnya ke <project>/public/footage/, lalu menulis <project>/src/clip/footage.json.

Dua cara pakai:

1) Cepat (ambil bagian tengah tiap file, crop di tengah):
   python prepare_footage.py --project ./my-clip --hero raw/beach.mp4 --outro raw/sunset.mp4 \
       --clips raw/montage/ --music raw/song.mp3 --music-start 12.4

2) Rencana (disarankan, terutama untuk footage vertikal): pilih sendiri detik mulai dan posisi
   crop setiap momen dalam file JSON.
   python prepare_footage.py --project ./my-clip --plan plan.json [--preview crops.jpg]

   plan.json:
   {
     "grade": "unified",              // opsional: "cinematic" atau "unified" (lihat di bawah)
     "music": "raw/song.mp3", "music_start": 0,
     "hero":  {"src": "raw/A.MOV", "start": 0.0, "crop_y": 0.7},
     "outro": {"src": "raw/B.MOV", "start": 0.0, "crop_y": 0.5},
     "clips": [
       {"src": "raw/C.MOV", "start": 12.3, "crop_y": 0.45, "note": "senyum di ayunan"},
       {"src": "raw/D.jpg", "crop_y": 0.6}          // foto juga boleh (diam)
     ]
   }
   crop_y/crop_x = posisi PUSAT pita 16:9 sebagai fraksi tinggi/lebar sumber (0 = atas/kiri,
   1 = bawah/kanan). Pada video vertikal, pita 16:9 hanya ±32% tinggi frame, jadi crop_y
   menentukan bagian mana yang terlihat (wajah? horizon?). Path relatif terhadap file plan.
   music harus file audio atau video (misalnya .mp3, .m4a, .wav, atau .mp4), karena file ini
   disalin apa adanya ke public/music/ proyek.

   --preview crops.jpg membuat satu lembar berisi frame pertama setiap momen setelah crop,
   tanpa encoding. Periksa lembar ini dan perbaiki crop_y sebelum menjalankan tanpa --preview.

   grade: "cinematic" memberi satu filter teal-oranye yang sama ke semua momen, jadi beda
   warna antarkamera tetap ada. "unified" mengukur setiap momen dari bagian yang dipakai,
   menggeser white balance, titik hitam-putih, eksposur, dan saturasinya sebagian ke satu
   target, lalu memberi look matte yang sama (hijau ke olive, cyan ke teal, hitam terangkat).

3) Ukur sebaran warna hasil encode (makin kecil makin seragam):
   python prepare_footage.py --spread ./my-clip/public/footage

Video yang display matrix-nya memuat cermin (sering terjadi pada rekaman ulang video HP)
dibalik lagi otomatis, karena ffmpeg menjalankan cerminnya sedangkan pemutar biasa tidak.

Hanya butuh Python 3 (stdlib) dan ffmpeg/ffprobe di PATH.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import statistics
import subprocess
import tempfile
from pathlib import Path

VIDEO_EXT = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
AUDIO_EXT = {".mp3", ".m4a", ".aac", ".wav", ".flac", ".ogg", ".opus"}
# Target normalisasi grade unified diambil dari median footage
# siang di luar ruangan. Koreksinya sengaja hanya sebagian,
# supaya golden hour tetap hangat dan malam tetap gelap.
TARGET_MID = 0.44
TARGET_SAT = 0.27
WB_STRENGTH = 0.65
EXPO_STRENGTH = 0.6
LOOK = (
    "selectivecolor=greens='-0.12 0 0.10 0':yellows='0 0.04 -0.04 0':cyans='-0.05 0.06 0 0'"
    ":blues='0 0.04 0 0':reds='0 0 0.04 0',"
    "curves=r='0/0.045 0.25/0.235 0.5/0.515 0.75/0.78 1/0.955'"
    ":g='0/0.05 0.25/0.245 0.5/0.505 0.75/0.765 1/0.945'"
    ":b='0/0.075 0.25/0.26 0.5/0.485 0.75/0.715 1/0.89',"
    "eq=contrast=1.05:saturation=0.96,"
    "colorbalance=rs=-0.025:bs=0.025:rh=0.025:gh=0.008:bh=-0.02"
)
GRADES = {
    "none": "",
    # bayangan ke teal, highlight ke hangat, kontras naik sedikit
    "cinematic": "eq=contrast=1.07:saturation=0.9:gamma=0.98,"
                 "colorbalance=rs=-0.04:bs=0.05:rh=0.05:gh=0.01:bh=-0.04",
    # Hijau ke olive, cyan ke teal, hitam terangkat, dan highlight krem.
    # Dipasang sesudah match_filter() menormalkan momen itu sendiri.
    "unified": LOOK,
}
SPREAD_LABELS = {"mid": "kecerahan", "warm": "hangat-dingin", "tint": "hijau-magenta", "sat": "saturasi"}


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


def program(name: str) -> str:
    """find_program untuk ffmpeg dan ffprobe, dengan RuntimeError jika programnya tidak ada."""
    found = find_program(name)
    if found is None:
        raise RuntimeError(f"{name} tidak ada di PATH. Install ffmpeg lebih dulu.")
    return found


def duration(path: Path) -> float:
    if path.suffix.lower() in IMAGE_EXT:
        return 1e9
    out = subprocess.run(
        [program("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    return float(out)


def framing(crop_x: float = 0.5, crop_y: float = 0.5, flip: bool = False) -> str:
    """Pita 16:9 di posisi crop, dengan hflip lebih dulu bila sumbernya tersimpan sebagai cermin."""
    crop = ("crop=w='min(iw,ih*16/9)':h='min(ih,iw*9/16)'"
            f":x='max(0,min(iw-ow,iw*{round(float(crop_x), 4)}-ow/2))'"
            f":y='max(0,min(ih-oh,ih*{round(float(crop_y), 4)}-oh/2))'")
    return f"hflip,{crop}" if flip else crop


def crop_filter(crop_x: float = 0.5, crop_y: float = 0.5, grade: str = "none", flip: bool = False,
                match: str = "") -> str:
    parts = [framing(crop_x, crop_y, flip), "scale=1920:1080:flags=lanczos", "setsar=1"]
    if match:
        parts.append(match)
    if GRADES.get(grade):
        parts.append(GRADES[grade])
    parts += ["fps=30", "format=yuv420p"]
    return ",".join(parts)


def mirrored(src: Path) -> bool:
    """True bila display matrix video memuat cermin (determinannya negatif).

    Rekaman ulang video HP kadang menyimpan matriks putar + cermin. Pemutar biasa hanya membaca
    sudut putarnya, tetapi ffmpeg menjalankan cerminnya juga, jadi hasil encode terbalik
    kiri-kanan. hflip sesudah rotasi otomatis ffmpeg mengembalikan gambar yang dilihat pemutar.
    """
    if src.suffix.lower() in IMAGE_EXT:
        return False
    out = subprocess.run(
        [program("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries", "stream_side_data",
         "-of", "json", str(src)],
        capture_output=True, text=True, check=True,
    ).stdout
    for stream in json.loads(out or "{}").get("streams", []):
        for side in stream.get("side_data_list", []):
            rows = [line.split(":", 1)[1].split() for line in side.get("displaymatrix", "").splitlines()
                    if ":" in line]
            if len(rows) >= 2:
                (a, b), (c, d) = (float(v) for v in rows[0][:2]), (float(v) for v in rows[1][:2])
                return a * d - b * c < 0
    return False


def sample(src: Path, start: float = 0.0, length: float | None = None, vf: str = "null",
           count: int = 3) -> list[tuple[int, int, int]]:
    """Piksel RGB 96x54 dari beberapa frame di bagian yang dipakai, sesudah filter vf."""
    still = src.suffix.lower() in IMAGE_EXT
    last = duration(src)
    length = last - start if length is None else length
    times = [start] if still else [start + length * (i + 0.5) / count for i in range(count)]
    pixels: list[tuple[int, int, int]] = []
    for t in times:
        seek = [] if still else ["-ss", f"{min(t, max(0.0, last - 0.1)):.3f}"]
        raw = subprocess.run([program("ffmpeg"), "-v", "error", *seek, "-i", str(src), "-vf", f"{vf},scale=96:54",
                              "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                             capture_output=True, check=True).stdout
        pixels += [(raw[i], raw[i + 1], raw[i + 2]) for i in range(0, len(raw) - 2, 3)]
    if not pixels:
        raise RuntimeError(f"tidak ada frame yang bisa diukur dari {src}")
    return pixels


def _luma(p: tuple[float, float, float]) -> float:
    return 0.2126 * p[0] + 0.7152 * p[1] + 0.0722 * p[2]


def _sat(p: tuple[float, float, float]) -> float:
    return (max(p) - min(p)) / (max(p) + 1e-6)


def _clip(value: float, low: float, high: float) -> float:
    return min(max(value, low), high)


def _percentile(ordered: list[float], q: float) -> float:
    pos = (len(ordered) - 1) * q / 100
    low = math.floor(pos)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (pos - low)


def match_filter(pixels: list[tuple[int, int, int]]) -> str:
    """Filter ffmpeg yang membawa satu momen ke target bersama grade unified.

    Empat koreksi kecil, masing-masing hanya sebagian: white balance dari midtone yang hampir
    netral, titik hitam dan putih, eksposur midtone (lebih lemah untuk klip malam), lalu
    saturasi. format=gbrp di depan wajib: tanpa itu colorlevels menghasilkan gambar hitam
    pada video 10-bit HLG dari iPhone.
    """
    a = [(r / 255, g / 255, b / 255) for r, g, b in pixels]
    neutral = [p for p in a if 0.15 < _luma(p) < 0.85 and _sat(p) < 0.3]
    if len(neutral) < 300:
        neutral = [p for p in a if 0.1 < _luma(p) < 0.9] or a
    means = [sum(p[k] for p in neutral) / len(neutral) for k in range(3)]
    gains = [_clip(1 + (sum(means) / 3 / max(m, 1e-3) - 1) * WB_STRENGTH, 0.82, 1.15) for m in means]
    gains = [g / max(gains) for g in gains]  # hanya meredam kanal, highlight tidak meletup
    balanced = [tuple(min(v * g, 1.0) for v, g in zip(p, gains)) for p in a]
    ys = sorted(_luma(p) for p in balanced)
    in_lo = _clip(_percentile(ys, 0.5) * 0.6, 0.0, 0.12)
    in_hi = _clip(1 - (1 - _percentile(ys, 99.5)) * 0.6, 0.8, 1.0)
    leveled = [tuple(_clip((v - in_lo) / (in_hi - in_lo), 0.0, 1.0) for v in p) for p in balanced]
    med = _clip(statistics.median(_luma(p) for p in leveled), 0.03, 0.97)
    strength = EXPO_STRENGTH if med > 0.22 else EXPO_STRENGTH * 0.45
    gamma = _clip((math.log(med) / math.log(TARGET_MID)) ** strength, 0.8, 1.3)
    lit = [tuple(v ** (1 / gamma) for v in p) for p in leveled]
    mids = [_sat(p) for p in lit if 0.12 < _luma(p) < 0.9]
    now = sum(mids) / len(mids) if mids else TARGET_SAT
    sat = _clip((TARGET_SAT / max(now, 0.05)) ** 0.6, 0.66, 1.22)
    r, g, b = gains
    return (f"format=gbrp,colorchannelmixer=rr={r:.4f}:gg={g:.4f}:bb={b:.4f},"
            f"colorlevels=rimin={in_lo:.4f}:gimin={in_lo:.4f}:bimin={in_lo:.4f}"
            f":rimax={in_hi:.4f}:gimax={in_hi:.4f}:bimax={in_hi:.4f},"
            f"eq=gamma={gamma:.4f}:saturation={sat:.4f}")


def measure(pixels: list[tuple[int, int, int]]) -> dict[str, float]:
    """Kecerahan median, hangat-dingin dan hijau-magenta di midtone, dan saturasi midtone."""
    a = [(r / 255, g / 255, b / 255) for r, g, b in pixels]
    mid = [p for p in a if 0.15 < _luma(p) < 0.85]
    if len(mid) < 200:
        mid = a
    r, g, b = (sum(p[k] for p in mid) / len(mid) for k in range(3))
    return {"mid": statistics.median(_luma(p) for p in a), "warm": r - b, "tint": g - (r + b) / 2,
            "sat": sum(_sat(p) for p in mid) / len(mid)}


def color_spread(paths: list[Path]) -> dict[str, float]:
    """Simpangan baku ukuran measure() antar-file. Makin kecil, makin seragam warnanya."""
    rows = [measure(sample(Path(p))) for p in paths]
    return {key: statistics.pstdev(row[key] for row in rows) for key in SPREAD_LABELS}


def input_args(src: Path, start: float, length: float) -> list[str]:
    if src.suffix.lower() in IMAGE_EXT:
        return ["-loop", "1", "-framerate", "30", "-t", f"{length:.3f}", "-i", str(src)]
    return ["-ss", f"{start:.3f}", "-t", f"{length:.3f}", "-i", str(src)]


def cut(src: Path, dst: Path, start: float, length: float, vf: str) -> None:
    pad = max(0.0, length - (duration(src) - start))
    if pad > 0:  # sumber terlalu pendek: tahan frame terakhir
        vf += f",tpad=stop_mode=clone:stop_duration={pad:.3f}"
    cmd = [program("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", *input_args(src, start, length),
           "-vf", vf, "-an", "-c:v", "libx264", "-crf", "18", "-preset", "fast", "-t", f"{length:.3f}", str(dst)]
    subprocess.run(cmd, check=True)


def grab(src: Path, dst: Path, start: float, vf: str) -> None:
    cmd = [program("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", *input_args(src, start + 0.15, 0.2),
           "-vf", vf, "-frames:v", "1", str(dst)]
    # drawtext memicu peringatan Fontconfig yang
    # tidak berbahaya di Windows; redam stderr.
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg gagal untuk {src}:\n{r.stderr[-800:]}")


def write_manifest(project: Path, clips: list[str], music_rel: str | None, music_start: float) -> None:
    manifest = {"hero": "footage/hero.mp4", "clips": clips, "outro": "footage/outro.mp4",
                "music": music_rel, "musicStartSec": music_start}
    (project / "src" / "clip" / "footage.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def copy_music(project: Path, music: str | None) -> str | None:
    if not music:
        return None
    check_music(music, "music")
    mdir = project / "public" / "music"
    mdir.mkdir(parents=True, exist_ok=True)
    m = Path(music)
    shutil.copy2(m, mdir / m.name)
    return f"music/{m.name}"


class PlanError(ValueError):
    """plan.json tidak lengkap atau isinya salah; pesannya bisa langsung dibaca pengguna."""


def number(entry: dict, key: str, default: float, where: str, high: float | None = None) -> float:
    """Angka dari plan.json, 0 sampai `high`. Nilai lain ditolak sebelum masuk ke filter ffmpeg."""
    value = entry.get(key, default)
    try:
        result = math.nan if isinstance(value, bool) else float(value)
    except (TypeError, ValueError):
        result = math.nan
    if not math.isfinite(result) or result < 0 or (high is not None and result > high):
        limit = "0 atau lebih" if high is None else f"0 sampai {high:g}"
        raise PlanError(f"{where}: {key} harus angka {limit}, bukan {value!r}")
    return result


def check_music(music: object, where: str) -> None:
    """Tolak musik yang bukan file audio atau video, supaya plan tidak bisa menyalin file lain ke proyek."""
    if music and Path(str(music)).suffix.lower() not in AUDIO_EXT | VIDEO_EXT:
        raise PlanError(f"{where} harus file audio atau video, bukan {music!r}")


def load_plan(plan_path: Path) -> dict:
    try:
        plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise PlanError(f"plan tidak bisa dibaca: {error}") from error
    for key in ("hero", "outro", "clips"):
        if key not in plan:
            raise PlanError(f"plan tidak punya '{key}'")
    if not plan["clips"]:
        raise PlanError("plan.clips kosong; montase butuh minimal satu klip")
    grade = plan.get("grade", "none")
    if grade not in GRADES:
        raise PlanError(f"grade tidak dikenal: {grade} (pilihan: {', '.join(GRADES)})")
    number(plan, "music_start", 0.0, "plan")
    check_music(plan.get("music"), "plan: music")
    return plan


def plan_jobs(plan: dict, base: Path, intro_sec: float = 5.13, clip_sec: float = 0.4) -> list[dict]:
    """Satu job per file keluaran: hero, clip-01 ... clip-NN, outro, dengan path sumber yang sudah absolut."""
    grade = plan.get("grade", "none")
    entries = [("hero.mp4", plan["hero"], intro_sec + 0.5)]
    entries += [(f"clip-{i:02d}.mp4", c, clip_sec + 0.2) for i, c in enumerate(plan["clips"], 1)]
    entries.append(("outro.mp4", plan["outro"], 4.6))
    jobs = []
    for name, entry, length in entries:
        if "src" not in entry:
            raise PlanError(f"{name}: tidak ada 'src'")
        src = Path(entry["src"])
        src = src if src.is_absolute() else base / src
        if not src.is_file():
            raise PlanError(f"{name}: file sumber tidak ada: {src}")
        crop_x = number(entry, "crop_x", 0.5, name, high=1.0)
        crop_y = number(entry, "crop_y", 0.5, name, high=1.0)
        jobs.append({
            "name": name,
            "src": src,
            "start": number(entry, "start", 0.0, name),
            "length": length,
            "crop_x": crop_x,
            "crop_y": crop_y,
            "grade": grade,
            "vf": crop_filter(crop_x, crop_y, grade),
            "note": entry.get("note", ""),
        })
    return jobs


def final_filter(job: dict, flip: bool) -> str:
    """Filter encode satu job dari plan_jobs(): cermin dibalik, grade unified diukur dari job itu."""
    match = ""
    if job["grade"] == "unified":
        view = framing(job["crop_x"], job["crop_y"], flip)
        match = match_filter(sample(job["src"], job["start"], job["length"], view))
    return crop_filter(job["crop_x"], job["crop_y"], job["grade"], flip, match)


def preview_plan(plan_path: Path, out_jpg: Path, intro_sec: float = 5.13, clip_sec: float = 0.4) -> int:
    """Satu lembar berisi frame pertama setiap momen setelah crop, tanpa encoding. Mengembalikan jumlah momen."""
    plan_path = Path(plan_path)
    jobs = plan_jobs(load_plan(plan_path), plan_path.parent, intro_sec, clip_sec)
    if Path(out_jpg).resolve() in {job["src"].resolve() for job in jobs}:
        raise PlanError(f"{out_jpg} adalah footage di plan; pilih nama lain untuk lembar pratinjau")
    with tempfile.TemporaryDirectory() as tmp:
        for k, job in enumerate(jobs):
            label = f"{k:02d} {job['name']} {job['src'].name} @{job['start']:.1f}s y={job['crop_y']}"
            label = label.replace(":", r"\:").replace("'", "")
            vf = final_filter(job, mirrored(job["src"]))
            grab(job["src"], Path(tmp) / f"{k:03d}.jpg", job["start"],
                 vf + f",scale=480:270,drawtext=text='{label}':x=4:y=4:fontsize=13:fontcolor=yellow"
                             ":box=1:boxcolor=black@0.7")
        cols = 6
        rows = -(-len(jobs) // cols)
        subprocess.run([program("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", "-framerate", "1",
                        "-i", str(Path(tmp) / "%03d.jpg"), "-vf", f"tile={cols}x{rows}:color=black",
                        "-frames:v", "1", str(out_jpg)], check=True)
    return len(jobs)


def render_plan(plan_path: Path, project: Path, intro_sec: float = 5.13, clip_sec: float = 0.4, emit=print) -> int:
    """Encode setiap momen ke <project>/public/footage dan tulis footage.json. Mengembalikan jumlah klip montase."""
    plan_path = Path(plan_path)
    plan = load_plan(plan_path)
    base = plan_path.parent
    jobs = plan_jobs(plan, base, intro_sec, clip_sec)
    project = Path(project)
    out_dir = project / "public" / "footage"
    out_dir.mkdir(parents=True, exist_ok=True)
    names = []
    for job in jobs:
        flip = mirrored(job["src"])
        cut(job["src"], out_dir / job["name"], job["start"], job["length"], final_filter(job, flip))
        if job["name"].startswith("clip-"):
            names.append(f"footage/{job['name']}")
        mark = "  (cermin dibalik)" if flip else ""
        emit(f"{job['name']} <- {job['src'].name} @{job['start']:.2f}s  {job['note']}{mark}")
    music = plan.get("music")
    if music:
        music = str(Path(music) if Path(music).is_absolute() else base / music)
    write_manifest(project, names, copy_music(project, music), float(plan.get("music_start", 0.0)))
    total = intro_sec + len(names) * clip_sec + 131 / 30
    emit(f"Selesai: {len(names)} klip montase, grade={plan.get('grade', 'none')}, perkiraan durasi {total:.1f} dtk.")
    return len(names)


def run_plan(args) -> None:
    try:
        if args.preview:
            count = preview_plan(Path(args.plan), Path(args.preview), args.intro_sec, args.clip_sec)
            print(f"Preview: {args.preview} ({count} momen)")
        else:
            render_plan(Path(args.plan), Path(args.project), args.intro_sec, args.clip_sec)
    except (PlanError, RuntimeError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"plan.json: {error}") from error


def run_simple(args) -> None:
    project = Path(args.project)
    out_dir = project / "public" / "footage"
    out_dir.mkdir(parents=True, exist_ok=True)

    sources: list[Path] = []
    for item in args.clips:
        p = Path(item)
        if p.is_dir():
            sources += sorted(f for f in p.iterdir() if f.suffix.lower() in VIDEO_EXT | IMAGE_EXT)
        else:
            sources.append(p)
    if not sources:
        raise SystemExit("Tidak ada klip montase ditemukan.")

    hero, outro = Path(args.hero), Path(args.outro)
    cut(hero, out_dir / "hero.mp4", 0, args.intro_sec + 0.5, crop_filter(flip=mirrored(hero)))
    cut(outro, out_dir / "outro.mp4", 0, 4.6, crop_filter(flip=mirrored(outro)))
    seg = args.clip_sec + 0.2
    names = []
    for i, src in enumerate(sources, 1):
        d = duration(src)
        start = max(0.0, (d - seg) / 2) if (args.pick == "middle" and d < 1e8) else 0.0
        name = f"clip-{i:02d}.mp4"
        cut(src, out_dir / name, start, seg, crop_filter(flip=mirrored(src)))
        names.append(f"footage/{name}")
        print(f"[{i}/{len(sources)}] {src.name} -> {name}")
    write_manifest(project, names, copy_music(project, args.music), args.music_start)
    total = args.intro_sec + len(names) * args.clip_sec + 131 / 30
    print(f"Selesai: {len(names)} klip montase, perkiraan durasi video {total:.1f} dtk.")


def run_spread(folder: Path) -> None:
    files = sorted(f for f in Path(folder).iterdir() if f.suffix.lower() in VIDEO_EXT | IMAGE_EXT)
    if len(files) < 2:
        raise SystemExit(f"{folder}: butuh minimal dua video atau foto untuk dibandingkan")
    spread = color_spread(files)
    print(f"Sebaran warna antar-{len(files)} file (simpangan baku, makin kecil makin seragam):")
    for key, label in SPREAD_LABELS.items():
        print(f"  {label:14s} {spread[key]:.3f}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", help="folder proyek Remotion (salinan assets/template)")
    ap.add_argument("--plan", help="file JSON rencana momen (lihat docstring)")
    ap.add_argument("--preview", help="dengan --plan: buat lembar preview crop saja, tanpa encoding")
    ap.add_argument("--hero", help="klip latar intro")
    ap.add_argument("--outro", help="klip penutup yang ditahan lalu fade")
    ap.add_argument("--clips", nargs="+", help="file klip atau folder berisi klip, berurutan")
    ap.add_argument("--music", help="file musik")
    ap.add_argument("--music-start", type=float, default=0.0, help="detik musik di frame 0")
    ap.add_argument("--intro-sec", type=float, default=5.13, help="panjang intro (introFrames/30)")
    ap.add_argument("--clip-sec", type=float, default=0.4, help="panjang klip montase (clipFrames/30)")
    ap.add_argument("--pick", choices=["middle", "start"], default="middle",
                    help="mode cepat: ambil segmen dari tengah klip (default) atau dari awal")
    ap.add_argument("--spread", help="ukur sebaran warna antar-file di satu folder, misalnya public/footage")
    args = ap.parse_args()

    if args.spread:
        run_spread(Path(args.spread))
        return

    if args.plan:
        if not args.preview and not args.project:
            ap.error("--project wajib kecuali memakai --preview")
        run_plan(args)
    else:
        if not (args.project and args.hero and args.outro and args.clips):
            ap.error("mode cepat butuh --project, --hero, --outro, --clips (atau pakai --plan)")
        try:
            check_music(args.music, "--music")
        except PlanError as error:
            ap.error(str(error))
        run_simple(args)


if __name__ == "__main__":
    main()
