"""Analisis musik untuk menentukan titik drop (introFrames) dan durasi klip (clipFrames).

Menjalankan deteksi tempo dan ketukan (librosa) dan, jika --words, transkripsi kata demi kata
(faster-whisper, model large-v3-turbo di CPU) supaya drop bisa diletakkan tepat di awal frasa lirik.

Jalankan dengan uv (tanpa instalasi global):
  uv run --no-project --python 3.11 --with librosa --with faster-whisper \
      python -I analyze_audio.py song.mp3 --start 12.4 --words --json beats.json

Juga bisa diimpor tanpa librosa: drop_candidates dan clip_frame_options.
"""

from __future__ import annotations

import argparse
import json

FPS = 30
DROP_WINDOW = (3.5, 7.5)
# Drop sebelum 4,6 dtk tidak memberi waktu roll (4,17 dtk) selesai.
EARLIEST_GOOD_DROP = 4.6
PHRASE_TOLERANCE = 0.15


def clip_frame_options(beat_sec: float) -> dict:
    return {
        "reference_fixed_12f": 12,
        "two_thirds_beat": int(round(beat_sec * 2 / 3 * FPS)),
        "half_beat": int(round(beat_sec / 2 * FPS)),
        "one_beat": int(round(beat_sec * FPS)),
    }


def drop_candidates(beats: list[float], phrase_starts: list[dict], onset_at, limit: int = 4) -> list[dict]:
    """Ketukan di jendela 3,5 sampai 7,5 dtk, yang terbaik lebih dulu.

    Urutannya: ketukan yang berimpit (0,15 dtk) dengan awal baris lirik, lalu yang jatuh sesudah
    4,6 dtk, lalu yang onset-nya paling kuat. Drop referensi jatuh di 5,11 dtk, tepat di awal
    baris kedua.
    """
    found = []
    for t in beats:
        if not DROP_WINDOW[0] <= t <= DROP_WINDOW[1]:
            continue
        near = [p for p in phrase_starts if abs(p["sec"] - t) <= PHRASE_TOLERANCE]
        found.append({
            "sec": round(float(t), 2),
            "frame": int(round(t * FPS)),
            "onset": round(float(onset_at(t)), 2),
            "phrase": near[0]["text"] if near else None,
        })
    found.sort(key=lambda c: (c["phrase"] is not None, c["sec"] >= EARLIEST_GOOD_DROP, c["onset"]), reverse=True)
    return found[:limit]


def transcribe(audio: str, start: float, length: float) -> tuple[str, list[dict], list[dict]]:
    """Bahasa, kata dengan stempel waktu, dan awal baris lirik (relatif ke `start`)."""
    from faster_whisper import WhisperModel

    model = WhisperModel("large-v3-turbo", device="cpu", compute_type="int8")
    segments, info = model.transcribe(audio, word_timestamps=True, clip_timestamps=[start, start + length])
    words, phrase_starts = [], []
    for segment in segments:
        items = [{"w": w.word.strip(), "s": round(w.start - start, 2), "e": round(w.end - start, 2)}
                 for w in segment.words]
        if items:
            # Awal baris lirik = awal segmen Whisper. Ini lebih
            # andal daripada jeda antarkata, karena baris
            # baru sering menempel pada kata sebelumnya.
            phrase_starts.append({"sec": round(segment.start - start, 2), "text": segment.text.strip()})
        words += items
    return info.language, words, phrase_starts


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("audio")
    parser.add_argument("--start", type=float, default=0.0, help="detik lagu yang menjadi frame 0 video")
    parser.add_argument("--length", type=float, default=35.0, help="panjang potongan yang dianalisis (detik)")
    parser.add_argument("--words", action="store_true", help="juga transkripsi lirik kata demi kata")
    parser.add_argument("--json", help="simpan hasil ke file JSON")
    args = parser.parse_args()

    import librosa
    import numpy as np

    y, sr = librosa.load(args.audio, sr=22050, offset=args.start, duration=args.length)
    tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
    tempo = float(np.atleast_1d(tempo)[0])
    beats = [float(t) for t in librosa.frames_to_time(beat_frames, sr=sr)]
    envelope = librosa.onset.onset_strength(y=y, sr=sr)
    times = librosa.times_like(envelope, sr=sr)
    beat_sec = 60.0 / tempo if tempo else 0.6

    def onset_at(t: float) -> float:
        i = int(np.argmin(np.abs(times - t)))
        return float(envelope[max(0, i - 2):i + 3].max())

    result = {
        "tempo_bpm": round(tempo, 1),
        "beat_sec": round(beat_sec, 3),
        "beats": [round(t, 2) for t in beats],
        "clip_frames_options": clip_frame_options(beat_sec),
    }
    phrase_starts: list[dict] = []
    if args.words:
        language, words, phrase_starts = transcribe(args.audio, args.start, args.length)
        result.update(language=language, words=words, phrase_starts=phrase_starts)
    result["drop_candidates"] = drop_candidates(beats, phrase_starts, onset_at)

    print(json.dumps(result, indent=1, ensure_ascii=False))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
