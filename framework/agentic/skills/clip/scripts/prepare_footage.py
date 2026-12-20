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
     "grade": "cinematic",            // opsional: grading seragam teal-oranye ringan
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

   --preview crops.jpg membuat satu lembar berisi frame pertama setiap momen setelah crop,
   tanpa encoding. Periksa lembar ini dan perbaiki crop_y sebelum menjalankan tanpa --preview.

Hanya butuh Python 3 (stdlib) dan ffmpeg/ffprobe di PATH.
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path

VIDEO_EXT = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
GRADES = {
    "none": "",
    # bayangan ke teal, highlight ke hangat, kontras naik sedikit
    "cinematic": "eq=contrast=1.07:saturation=0.9:gamma=0.98,"
                 "colorbalance=rs=-0.04:bs=0.05:rh=0.05:gh=0.01:bh=-0.04",
}


def duration(path: Path) -> float:
    if path.suffix.lower() in IMAGE_EXT:
        return 1e9
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    return float(out)


def crop_filter(crop_x: float = 0.5, crop_y: float = 0.5, grade: str = "none") -> str:
    crop = ("crop=w='min(iw,ih*16/9)':h='min(ih,iw*9/16)'"
            f":x='max(0,min(iw-ow,iw*{round(float(crop_x), 4)}-ow/2))'"
            f":y='max(0,min(ih-oh,ih*{round(float(crop_y), 4)}-oh/2))'")
    parts = [crop, "scale=1920:1080:flags=lanczos", "setsar=1"]
    if GRADES.get(grade):
        parts.append(GRADES[grade])
    parts += ["fps=30", "format=yuv420p"]
    return ",".join(parts)


def input_args(src: Path, start: float, length: float) -> list[str]:
    if src.suffix.lower() in IMAGE_EXT:
        return ["-loop", "1", "-framerate", "30", "-t", f"{length:.3f}", "-i", str(src)]
    return ["-ss", f"{start:.3f}", "-t", f"{length:.3f}", "-i", str(src)]


def cut(src: Path, dst: Path, start: float, length: float, vf: str) -> None:
    pad = max(0.0, length - (duration(src) - start))
    if pad > 0:  # sumber terlalu pendek: tahan frame terakhir
        vf += f",tpad=stop_mode=clone:stop_duration={pad:.3f}"
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *input_args(src, start, length),
           "-vf", vf, "-an", "-c:v", "libx264", "-crf", "18", "-preset", "fast", "-t", f"{length:.3f}", str(dst)]
    subprocess.run(cmd, check=True)


def grab(src: Path, dst: Path, start: float, vf: str) -> None:
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *input_args(src, start + 0.15, 0.2),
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
            "crop_y": crop_y,
            "vf": crop_filter(crop_x, crop_y, grade),
            "note": entry.get("note", ""),
        })
    return jobs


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
            grab(job["src"], Path(tmp) / f"{k:03d}.jpg", job["start"],
                 job["vf"] + f",scale=480:270,drawtext=text='{label}':x=4:y=4:fontsize=13:fontcolor=yellow"
                             ":box=1:boxcolor=black@0.7")
        cols = 6
        rows = -(-len(jobs) // cols)
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-framerate", "1",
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
        cut(job["src"], out_dir / job["name"], job["start"], job["length"], job["vf"])
        if job["name"].startswith("clip-"):
            names.append(f"footage/{job['name']}")
        emit(f"{job['name']} <- {job['src'].name} @{job['start']:.2f}s  {job['note']}")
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

    vf = crop_filter()
    cut(Path(args.hero), out_dir / "hero.mp4", 0, args.intro_sec + 0.5, vf)
    cut(Path(args.outro), out_dir / "outro.mp4", 0, 4.6, vf)
    seg = args.clip_sec + 0.2
    names = []
    for i, src in enumerate(sources, 1):
        d = duration(src)
        start = max(0.0, (d - seg) / 2) if (args.pick == "middle" and d < 1e8) else 0.0
        name = f"clip-{i:02d}.mp4"
        cut(src, out_dir / name, start, seg, vf)
        names.append(f"footage/{name}")
        print(f"[{i}/{len(sources)}] {src.name} -> {name}")
    write_manifest(project, names, copy_music(project, args.music), args.music_start)
    total = args.intro_sec + len(names) * args.clip_sec + 131 / 30
    print(f"Selesai: {len(names)} klip montase, perkiraan durasi video {total:.1f} dtk.")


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
    args = ap.parse_args()

    if args.plan:
        if not args.preview and not args.project:
            ap.error("--project wajib kecuali memakai --preview")
        run_plan(args)
    else:
        if not (args.project and args.hero and args.outro and args.clips):
            ap.error("mode cepat butuh --project, --hero, --outro, --clips (atau pakai --plan)")
        run_simple(args)


if __name__ == "__main__":
    main()
