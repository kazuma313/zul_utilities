r"""Cari kotak orang di setiap foto dan video satu folder, untuk framing Photo Dump.

    uv run --extra detection python framework/agentic/skills/photo_dump/scripts/detect_people.py \
        FOLDER --out FOLDER/people.json

Model RF-DETR keypoint dijalankan lewat zul.computer_vision.detection, jadi butuh extra
detection Zul. Pertama kali dipakai, bobot modelnya diunduh ke cache RF-DETR. Foto dibaca
satu kali, video dua frame per detik.

people.json berisi satu entri per file:
    {"taman.jpg": {"kind": "photo", "frames": [{"t": 0.0, "people": [[x0, y0, x1, y1, skor]]}]}}
Koordinatnya pecahan 0 sampai 1 dari gambar yang sudah tegak. Video yang tersimpan sebagai
cermin dibalik lebih dulu, sama seperti proxy di build_dump.py, jadi kotaknya cocok dengan
gambar yang tampil di video.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import tempfile
from pathlib import Path


def _sibling(name: str):
    """Impor scripts/<name>.py di folder yang sama, juga saat dijalankan dengan python -I."""
    path = Path(__file__).resolve().parent / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"_photo_dump_{name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


dump = _sibling("build_dump")
pf = dump.pf


def read_frames(src: Path, fps: float = 2.0, long_side: int = 1280):
    """Frame BGR yang sudah tegak setiap 1/fps detik, beserta detiknya.

    Foto memberi satu frame. Frame dibaca satu per satu dari pipe ffmpeg, jadi video
    panjang tidak dimuat sekaligus ke memori.
    """
    import numpy as np

    still = src.suffix.lower() in pf.IMAGE_EXT
    parts = ["hflip"] if pf.mirrored(src) else []
    parts += [] if still else [f"fps={fps:g}"]
    parts.append(
        f"scale='min({long_side},iw)':'min({long_side},ih)':force_original_aspect_ratio=decrease"
    )
    vf = ",".join(parts)
    with tempfile.TemporaryDirectory() as tmp:
        first = Path(tmp) / "first.png"
        dump._ffmpeg(["-i", str(src), "-vf", vf, "-frames:v", "1", str(first)])
        width, height = dump.probe_size(first)
    size = width * height * 3
    command = [dump.pf.program("ffmpeg"), "-v", "error", "-i", str(src), "-vf", vf]
    command += ["-frames:v", "1"] if still else []
    command += ["-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    process = subprocess.Popen(
        command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
    )
    try:
        count = 0
        while True:
            data = process.stdout.read(size)
            if len(data) < size:
                break
            frame = np.frombuffer(data, np.uint8).reshape(height, width, 3)
            yield (0.0 if still else round(count / fps, 3)), frame
            count += 1
    finally:
        process.stdout.close()
        if process.poll() is None:
            process.kill()
        process.wait()


def detect_folder(folder: Path, find, fps: float = 2.0, emit=print) -> dict:
    """Kotak orang untuk setiap foto dan video langsung di dalam `folder`.

    `find(frame)` menerima frame BGR dan mengembalikan [[x0, y0, x1, y1, skor], ...]
    dalam piksel frame itu. Hasilnya dinormalkan ke pecahan 0 sampai 1.
    """
    result = {}
    files = sorted(
        item
        for item in Path(folder).iterdir()
        if item.is_file() and item.suffix.lower() in dump.MEDIA_EXT
    )
    for src in files:
        frames = []
        for second, frame in read_frames(src, fps):
            height, width = frame.shape[:2]
            people = [
                [
                    round(x0 / width, 4),
                    round(y0 / height, 4),
                    round(x1 / width, 4),
                    round(y1 / height, 4),
                    round(score, 3),
                ]
                for x0, y0, x1, y1, score in find(frame)
            ]
            frames.append({"t": second, "people": people})
        kind = "photo" if src.suffix.lower() in pf.IMAGE_EXT else "video"
        result[src.name] = {"kind": kind, "frames": frames}
        most = max((len(item["people"]) for item in frames), default=0)
        emit(f"{src.name}: {len(frames)} frame, paling banyak {most} orang")
    return result


def rfdetr_finder(weights: str | None = None, confidence: float = 0.35):
    """Fungsi find() untuk detect_folder dari model RF-DETR keypoint Zul."""
    from zul.computer_vision.detection import detect, load_model, standardise_frame

    model = load_model("keypoint", weights=weights)

    def find(frame) -> list[list[float]]:
        prepared, scale = standardise_frame(frame, size=640)
        people = detect(model, prepared, confidence=confidence).rescale(scale)
        return [
            [*map(float, box), float(score)]
            for box, score in zip(people.xyxy, people.confidence)
        ]

    return find


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Cari kotak orang di foto dan video satu folder."
    )
    parser.add_argument("folder", help="folder footage, sama dengan folder dump.json")
    parser.add_argument("--out", required=True, help="file people.json yang ditulis")
    parser.add_argument(
        "--fps", type=float, default=2.0, help="frame per detik yang diperiksa"
    )
    parser.add_argument(
        "--weights", help="file bobot RF-DETR keypoint; tanpa ini diunduh ke cache"
    )
    args = parser.parse_args(argv)
    folder = Path(args.folder)
    if not folder.is_dir():
        parser.error(f"{folder} bukan folder")
    if args.fps <= 0:
        parser.error("--fps harus lebih dari 0")
    result = detect_folder(folder, rfdetr_finder(args.weights), args.fps)
    Path(args.out).write_text(json.dumps(result) + "\n", encoding="utf-8")
    print(f"Selesai: {len(result)} file, {args.out}")


if __name__ == "__main__":
    main()
