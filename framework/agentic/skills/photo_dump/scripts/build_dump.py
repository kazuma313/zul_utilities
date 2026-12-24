"""Siapkan footage dan rencana untuk template Photo Dump.

Gaya photo dump: foto dan klip muncul satu per satu tepat di ketukan atau setengah
ketukan lagu, judul muncul huruf demi huruf, dan setiap file di folder footage dipakai
tepat satu kali. Skrip ini membaca dump.json, menghitung frame setiap momen dari
ketukan lagu, menghitung posisi kartu, membuat proxy footage, lalu menulis
<proyek>/src/dump/plan.json untuk template Remotion.

Tiga tema, semuanya 1080x1920:
  story    kartu foto berbingkai putih di atas kertas. Kartu lama tetap di meja sampai
           dua kartu berikutnya jatuh, lalu meja dibersihkan di beat reset.
  full     setiap momen memenuhi layar. Crop dipilih supaya orang di dalamnya tetap
           terlihat; bagian yang kosong diisi latar blur dari gambar yang sama.
  credits  satu kartu besar di kiri dan kredit bergulir di kolom kanan. Kartu diperkecil
           sampai orang di dalamnya tidak tertutup kredit.
Di semua tema, kartu dan judul tidak masuk 270 px teratas dan 230 px terbawah, tempat
nama akun dan kotak balasan Instagram Story.

Cara pakai:
   python build_dump.py --plan footage/dump.json --preview lembar.jpg
   python build_dump.py --plan footage/dump.json --project ../recap-foto

dump.json (path relatif terhadap file ini):
{
  "theme": "story",
  "grade": "unified",                 // none, cinematic, atau unified (dari skill clip)
  "music": "lagu.mp3", "music_start": 12.0,
  "beats": "beats.json",              // analyze_audio.py skill clip, --start = music_start
  "people": "people.json",            // opsional, hasil detect_people.py
  "end": 64,                          // video selesai di beat ini
  "resets": [32],                     // story: meja dibersihkan di beat ini
  "date_stamp": true,                 // story dan credits: tanggal ala kamera film
  "ignore": ["cadangan-"],            // awalan nama file yang tidak ikut diperiksa
  "slots": [
    {"src": "taman.jpg", "at": 0, "beats": 1, "label": "Juni"},
    {"src": "pantai.mov", "at": 1, "beats": 0.5, "in": 3.2, "speed": 1.5},
    {"src": "kebun.jpg", "at": 1.5, "beats": 2, "focus": [0.3, 0.2, 0.7, 0.9]}
  ],
  "titles": [{"text": "2026", "at": 0, "end": 4, "style": "big", "color": "rose"}],
  "credits": {"lines": ["TAHUN INI", "", "Sari", "Budi"], "from": 2, "to": 60}
}
`beats` boleh diganti `"bpm": 120` untuk ketukan rata tanpa analisis lagu. Setiap file
foto dan video di folder dump.json harus dipakai tepat satu kali, kecuali yang namanya
diawali salah satu isi `ignore`.

Butuh Python 3.10+, ffmpeg dan ffprobe di PATH, dan skill clip di folder sebelahnya.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import re
import subprocess
import tempfile
from itertools import pairwise
from pathlib import Path


def _clip_script(name: str):
    """Impor scripts/<name>.py milik skill clip, yang berada di sebelah skill ini."""
    path = Path(__file__).resolve().parents[2] / "clip" / "scripts" / f"{name}.py"
    if not path.is_file():
        raise ImportError(f"photo_dump butuh skill clip: {path} tidak ada")
    spec = importlib.util.spec_from_file_location(f"_photo_dump_{name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


pf = _clip_script("prepare_footage")
PlanError = pf.PlanError

W, H, FPS = 1080, 1920, 30
THEMES = ("story", "full", "credits")
MEDIA_EXT = pf.VIDEO_EXT | pf.IMAGE_EXT
HEIC_EXT = {".heic", ".heif", ".hif"}
SAFE_TOP, SAFE_BOTTOM = 270, 230
SAFE_MID = (SAFE_TOP + H - SAFE_BOTTOM) / 2

# Kartu story: seluruh gambar terlihat di dalam bingkai
# putih, dan label bulan atau caption di bawahnya.
CARD_BOX, CARD_CY, CARD_BORDER = (960, 1200), 930, 18
LABEL_Y = 1600

# Kartu credits rata kiri dan kolom kredit mulai di x=800, jadi kartu
# diperkecil sampai tepi kanan orang di foto berhenti di x=775.
BIG_MARGIN, BIG_BORDER = 28, 16
BIG_BOX = (W - 2 * BIG_MARGIN, 1400)
CREDITS_LEFT, FOCUS_RIGHT = 800, 775
CREDIT_LINE_H = 32

# Fokus bawaan bila tidak ada data orang. Ruang tambahan di
# atas fokus lebih lega untuk kepala daripada di bawahnya.
DEFAULT_FOCUS = (0.25, 0.2, 0.75, 0.8)
FOCUS_MARGIN = 0.035

KEEP, MAX_EXTRA = 2, 54
PROXY_LONG, LOW_RES = 1920, 1200
TITLE_SIZES = {"big": 360, "wide": 64}
TITLE_WIDTH = {"big": 0.5, "wide": 0.95}
COLORS = {
    "rose": ("#F2B0B8", "#C8483F"),
    "sky": ("#93BCE6", "#2B5797"),
    "lime": ("#CBE38A", "#58761C"),
    "orchid": ("#DD74CF", "#A23585"),
    "plain": ("#FFFFFF", "#201D1B"),
}


# --------------------------------------------------------------------------
# Ketukan dan fokus
# --------------------------------------------------------------------------


class Beats:
    """Waktu ketukan lagu dalam detik dari frame 0 video.

    Indeks pecahan seperti 2,5 diinterpolasi di antara dua ketukan. Indeks setelah
    ketukan terakhir memakai jarak rata-rata ketukan.
    """

    def __init__(self, times: list[float]):
        self.times = times
        self.step = (times[-1] - times[0]) / (len(times) - 1)

    def sec(self, beat: float) -> float:
        last = len(self.times) - 1
        if beat >= last:
            return self.times[-1] + (beat - last) * self.step
        whole = math.floor(beat)
        gap = self.times[whole + 1] - self.times[whole]
        return self.times[whole] + gap * (beat - whole)

    def frame(self, beat: float) -> int:
        return round(self.sec(beat) * FPS)


def focus_box(entry: dict | None, t0: float = 0.0, t1: float = math.inf):
    """Gabungan kotak orang utama di detik t0 sampai t1, dalam pecahan 0 sampai 1.

    Kotak dengan skor di bawah 0,5 diabaikan, begitu juga orang yang tingginya kurang
    dari 0,3 kali orang tertinggi: mereka orang lewat di belakang. None bila tidak ada.
    """
    if not entry:
        return None
    video = entry.get("kind") == "video"
    boxes = []
    for frame in entry.get("frames", []):
        if video and not t0 - 0.25 <= frame["t"] <= t1 + 0.25:
            continue
        boxes += [box[:4] for box in frame["people"] if box[4] >= 0.5]
    if not boxes:
        return None
    tallest = max(box[3] - box[1] for box in boxes)
    main = [box for box in boxes if box[3] - box[1] >= 0.3 * tallest]
    return [
        min(box[0] for box in main),
        min(box[1] for box in main),
        max(box[2] for box in main),
        max(box[3] for box in main),
    ]


# --------------------------------------------------------------------------
# Posisi kartu dan layar penuh
# --------------------------------------------------------------------------


def tilt(order: int) -> tuple[float, int, int]:
    """Kemiringan dan geseran kartu ke-`order`, tidak acak supaya render ulang sama.

    Sisinya selalu berganti, besarnya 0,8 sampai 2,9 derajat, dan geserannya paling
    jauh 24 px ke samping dan 18 px ke atas atau bawah.
    """
    side = 1 if order % 2 else -1
    turn = side * (0.8 + (order * 7 % 4) * 0.7)
    return round(turn, 2), (order * 5 % 7 - 3) * 8, (order * 3 % 5 - 2) * 9


def story_card(iw: int, ih: int, order: int) -> dict:
    """Kartu berbingkai di tengah meja: seluruh gambar terlihat, sedikit miring."""
    inner_w, inner_h = CARD_BOX[0] - 2 * CARD_BORDER, CARD_BOX[1] - 2 * CARD_BORDER
    scale = min(inner_w / iw, inner_h / ih)
    w, h = iw * scale + 2 * CARD_BORDER, ih * scale + 2 * CARD_BORDER
    rot, dx, dy = tilt(order)
    x, y = W / 2 + dx - w / 2, CARD_CY + dy - h / 2
    return {"box": _round([x, y, w, h]), "rot": rot, "border": CARD_BORDER}


def credits_card(iw: int, ih: int, focus, order: int, center: bool = False) -> dict:
    """Kartu besar rata kiri, diperkecil sampai tepi kanan orang lepas dari kolom kredit.

    Lebar gambar paling besar 992 px dan tepi kanan orang boleh sampai 731 px dari tepi
    kiri gambar, jadi kartu tidak pernah lebih kecil dari 0,74 kali ukuran pasnya.
    `center` menaruh kartu di tengah tanpa diperkecil, misalnya untuk kartu penutup.
    """
    inner_w, inner_h = BIG_BOX[0] - 2 * BIG_BORDER, BIG_BOX[1] - 2 * BIG_BORDER
    scale = min(inner_w / iw, inner_h / ih)
    if not center:
        right = (focus or DEFAULT_FOCUS)[2] * iw
        scale = min(scale, (FOCUS_RIGHT - BIG_MARGIN - BIG_BORDER) / right)
    w, h = iw * scale + 2 * BIG_BORDER, ih * scale + 2 * BIG_BORDER
    x = (W - w) / 2 if center else BIG_MARGIN
    rot = round(tilt(order)[0] * 0.8 / 2.9, 2)
    return {
        "box": _round([x, SAFE_MID - h / 2, w, h]),
        "rot": rot,
        "border": BIG_BORDER,
    }


def cover_layout(iw: int, ih: int, focus) -> dict:
    """Gambar di layar penuh: sebesar mungkin, tetapi fokus beserta marginnya muat.

    Bila fokus muat pada skala cover, gambar memenuhi layar. Bila tidak, gambar
    diperkecil sampai fokus muat, paling kecil sampai seluruh gambar terlihat, dan
    `full` menjadi False supaya template mengisi sisanya dengan latar blur. Pusat
    fokus diletakkan di tengah area aman, dan `origin` menjadi titik zoom pelan.
    """
    x0, y0, x1, y1 = focus or DEFAULT_FOCUS
    x0, x1 = max(0.0, x0 - FOCUS_MARGIN), min(1.0, x1 + FOCUS_MARGIN)
    y0, y1 = max(0.0, y0 - FOCUS_MARGIN * 1.4), min(1.0, y1 + FOCUS_MARGIN * 0.5)
    fw, fh = (x1 - x0) * iw, (y1 - y0) * ih
    cover, contain = max(W / iw, H / ih), min(W / iw, H / ih)
    if fw * cover <= W and fh * cover <= H:
        scale = cover
    else:
        scale = max(contain, min(cover, W / fw, H / fh))
    w, h = iw * scale, ih * scale
    cx, cy = (x0 + x1) / 2 * w, (y0 + y1) / 2 * h
    x, y = _place(w, W, cx, W / 2), _place(h, H, cy, SAFE_MID)
    return {
        "box": _round([x, y, w, h]),
        "rot": 0.0,
        "border": 0,
        "full": w >= W - 0.5 and h >= H - 0.5,
        "origin": _round([x + cx, y + cy]),
    }


def _place(size: float, frame: float, center: float, target: float) -> float:
    """Posisi tepi gambar supaya `center` jatuh di `target`, tanpa membuka tepi
    yang tidak perlu: gambar besar tetap menutup layar, gambar kecil tetap utuh."""
    pos = target - center
    if size >= frame:
        return min(0.0, max(frame - size, pos))
    return min(frame - size, max(0.0, pos))


def _round(values: list[float]) -> list[float]:
    return [round(value, 1) for value in values]


def visible_part(box: list[float]) -> list[float]:
    """Bagian gambar yang terlihat di layar, dalam pecahan 0 sampai 1 dari gambar."""
    x, y, w, h = box
    return [max(0.0, -x) / w, max(0.0, -y) / h, min(w, W - x) / w, min(h, H - y) / h]


# --------------------------------------------------------------------------
# Waktu: tumpukan kartu, label, dan judul
# --------------------------------------------------------------------------


def pile(
    layers: list[dict],
    resets: list[int],
    end: int,
    keep: int = KEEP,
    max_extra: int = MAX_EXTRA,
) -> None:
    """Story: kartu tetap di meja sampai `keep` kartu berikutnya jatuh.

    Kartu paling lama `max_extra` frame lebih panjang dari gilirannya sendiri, dan
    selalu hilang di reset berikutnya. `layers` sudah urut menurut frame masuk;
    fungsi ini mengisi `to` dan `z` di tempat.
    """
    for rank, layer in enumerate(layers):
        later = layers[rank + 1 : rank + 1 + keep]
        until = later[-1]["from"] if len(later) == keep else end
        stay = max(layer["own"], min(until, layer["own"] + max_extra))
        cut = min((reset for reset in resets if reset > layer["from"]), default=end)
        layer["to"] = min(stay, cut, end)
        layer["z"] = rank + 1


def label_runs(layers: list[dict]) -> list[dict]:
    """Label kartu yang sama berturut-turut digabung, jadi teksnya tidak berkedip."""
    runs: list[dict] = []
    for layer in layers:
        text = layer["slot"]["label"]
        if not text:
            continue
        if runs and runs[-1]["text"] == text and runs[-1]["to"] >= layer["from"]:
            runs[-1]["to"] = max(runs[-1]["to"], layer["own"])
        else:
            runs.append({"text": text, "from": layer["from"], "to": layer["own"]})
    return runs


def reveal_masks(text: str) -> list[str]:
    """Mask bawaan judul: satu huruf bertambah setiap langkah, spasi dilewati."""
    letters = [i for i, char in enumerate(text) if not char.isspace()]
    return [
        "".join("1" if i in letters[: k + 1] else "0" for i in range(len(text)))
        for k in range(len(letters))
    ]


def timeline(plan: dict, beats: Beats) -> tuple[list[dict], int]:
    """Frame masuk dan keluar setiap slot, urut menurut frame masuk."""
    end = beats.frame(plan["end"])
    layers = []
    for slot in sorted(plan["slots"], key=lambda item: (item["at"], item["index"])):
        start = beats.frame(slot["at"])
        own = max(beats.frame(slot["at"] + slot["beats"]), start + 1)
        layers.append({"slot": slot, "from": start, "own": own, "to": own})
    if plan["theme"] == "story":
        pile(layers, [beats.frame(reset) for reset in plan["resets"]], end)
    else:
        for rank, layer in enumerate(layers):
            layer["to"], layer["z"] = min(layer["own"], end), rank + 1
    return layers, end


def beats_cover(times: list[float], end: float) -> str | None:
    """Peringatan bila `end` lewat ketukan terakhir di beats.json, atau None.

    analyze_audio.py skill clip hanya membaca 35 detik lagu bila --length tidak
    diisi. Ketukan sesudahnya ditebak dari jarak rata-rata dan bisa meleset.
    """
    last = len(times) - 1
    if end <= last:
        return None
    return (
        f"beats hanya sampai ketukan {last} (detik {times[-1]:.1f}), sedangkan end "
        f"{end:g}; ketukan sesudahnya ditebak dari jarak rata-rata dan bisa meleset. "
        "Jalankan analyze_audio.py lagi dengan --length sepanjang video"
    )


def title_frames(title: dict, beats: Beats, theme: str) -> dict:
    """Judul dengan frame setiap langkah mask dan warna yang cocok dengan latarnya."""
    steps = [
        {"frame": beats.frame(title["at"] + k * title["every"]), "mask": mask}
        for k, mask in enumerate(title["masks"])
    ]
    return {
        "text": title["text"],
        "font": title["style"],
        "size": title["size"],
        "color": COLORS[title["color"]][1 if theme == "story" else 0],
        "y": round(title["y"] * H),
        "steps": steps,
        "end": beats.frame(title["end"]),
    }


# --------------------------------------------------------------------------
# Membaca dan memeriksa dump.json
# --------------------------------------------------------------------------


def positive(entry: dict, key: str, default, where: str, high: float | None = None):
    """Angka lebih dari 0. Tanpa `default`, kunci ini wajib diisi."""
    if default is None and key not in entry:
        raise PlanError(f"{where}: {key} wajib diisi")
    value = pf.number(entry, key, default, where, high)
    if value <= 0:
        raise PlanError(f"{where}: {key} harus lebih dari 0, bukan {entry.get(key)!r}")
    return value


def _flag(entry: dict, key: str, where: str) -> bool:
    value = entry.get(key, False)
    if not isinstance(value, bool):
        raise PlanError(f"{where}: {key} harus true atau false, bukan {value!r}")
    return value


def _text(entry: dict, key: str, where: str) -> str | None:
    value = entry.get(key)
    if value is not None and (not isinstance(value, str) or not value.strip()):
        raise PlanError(f"{where}: {key} harus teks yang tidak kosong, bukan {value!r}")
    return value


def _only(theme: str, allowed: tuple[str, ...], used: bool, what: str, where: str):
    if used and theme not in allowed:
        raise PlanError(f"{where}: {what} hanya dipakai tema {' dan '.join(allowed)}")


def _resolve(value, base: Path, where: str) -> Path:
    if not isinstance(value, str) or not value:
        raise PlanError(f"{where}: harus path file, bukan {value!r}")
    path = Path(value)
    path = path if path.is_absolute() else base / path
    if not path.is_file():
        raise PlanError(f"{where}: file tidak ada: {path}")
    return path


def check_slot(slot, index: int, plan: dict, base: Path) -> dict:
    where = f"slots[{index}]"
    if not isinstance(slot, dict):
        raise PlanError(f'{where}: harus objek seperti {{"src": ..., "at": 0}}')
    src = _resolve(slot.get("src"), base, f"{where}.src")
    if src.suffix.lower() not in MEDIA_EXT:
        raise PlanError(f"{where}: {src.name} bukan foto atau video yang dikenal")
    video = src.suffix.lower() in pf.VIDEO_EXT
    if not video and ("in" in slot or "speed" in slot):
        raise PlanError(f"{where}: in dan speed hanya untuk video, {src.name} foto")
    if "at" not in slot:
        raise PlanError(f"{where}: at wajib diisi (beat saat momen ini muncul)")
    at = pf.number(slot, "at", 0.0, where)
    length = positive(slot, "beats", 1.0, where)
    if at + length > plan["end"]:
        raise PlanError(
            f"{where}: selesai di beat {at + length:g}, lewat end {plan['end']:g}"
        )
    focus = slot.get("focus")
    if focus is not None:
        shape = f"{where}: focus harus [x0, y0, x1, y1] 0 sampai 1, x0 < x1, y0 < y1"
        if not isinstance(focus, list) or len(focus) != 4:
            raise PlanError(shape)
        focus = [pf.number({"focus": v}, "focus", 0.0, where, high=1.0) for v in focus]
        if focus[0] >= focus[2] or focus[1] >= focus[3]:
            raise PlanError(shape)
    date = _text(slot, "date", where)
    if date is not None and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise PlanError(f"{where}: date harus YYYY-MM-DD, bukan {date!r}")
    if date is not None and not plan["date_stamp"]:
        raise PlanError(f"{where}: date hanya tampil bila date_stamp true")
    shrink = slot.get("shrink_at")
    if shrink is not None:
        shrink = pf.number(slot, "shrink_at", 0.0, where)
        if not at < shrink < plan["end"]:
            raise PlanError(f"{where}: shrink_at harus di antara at dan end")
    theme = plan["theme"]
    label = _text(slot, "label", where)
    _only(theme, ("story",), label is not None, "label", where)
    _only(theme, ("story", "credits"), shrink is not None, "shrink_at", where)
    _only(theme, ("story", "credits"), date is not None, "date", where)
    center = _flag(slot, "center", where)
    _only(theme, ("credits",), center, "center", where)
    return {
        "index": index,
        "src": src,
        "video": video,
        "at": at,
        "beats": length,
        "in": pf.number(slot, "in", 0.0, where),
        "speed": positive(slot, "speed", 1.0, where, high=4.0),
        "focus": focus,
        "label": label,
        "date": date,
        "flash": _flag(slot, "flash", where),
        "shrink_at": shrink,
        "center": center,
    }


def check_title(title, index: int, plan: dict) -> dict:
    where = f"titles[{index}]"
    if not isinstance(title, dict):
        raise PlanError(
            f'{where}: harus objek seperti {{"text": "2026", "at": 0, "end": 4}}'
        )
    text = _text(title, "text", where)
    if text is None:
        raise PlanError(f"{where}: text wajib diisi")
    style = title.get("style", "big")
    if style not in TITLE_SIZES:
        raise PlanError(f"{where}: style harus big atau wide, bukan {style!r}")
    color = title.get("color", "plain")
    if color not in COLORS:
        raise PlanError(
            f"{where}: color tidak dikenal: {color!r} (pilihan: {', '.join(COLORS)})"
        )
    at = pf.number(title, "at", 0.0, where)
    every = positive(title, "every", 0.5, where)
    end = positive(title, "end", None, where)
    size = positive(title, "size", TITLE_SIZES[style], where, high=600)
    y = pf.number(title, "y", 0.5, where, high=1.0)
    masks = title.get("steps") or reveal_masks(text)
    if not isinstance(masks, list) or not all(isinstance(mask, str) for mask in masks):
        raise PlanError(
            f'{where}: steps harus daftar mask seperti ["1000", "1001", "all"]'
        )
    masks = ["1" * len(text) if mask == "all" else mask for mask in masks]
    for mask in masks:
        if len(mask) != len(text) or set(mask) - {"0", "1"}:
            raise PlanError(
                f'{where}: mask {mask!r} harus {len(text)} angka 0 atau 1, atau "all"'
            )
    if not at + (len(masks) - 1) * every < end <= plan["end"]:
        raise PlanError(
            f"{where}: end harus setelah langkah terakhir dan paling lambat end video"
        )
    half = size * 0.5
    if y * H - half < SAFE_TOP or y * H + half > H - SAFE_BOTTOM:
        raise PlanError(
            f"{where}: y {y:g} menaruh judul di area nama akun atau kotak balasan Instagram Story "
            f"({SAFE_TOP} px atas, {SAFE_BOTTOM} px bawah). Geser y ke tengah atau kecilkan size."
        )
    return {
        "text": text,
        "style": style,
        "color": color,
        "at": at,
        "every": every,
        "end": end,
        "size": size,
        "y": y,
        "masks": masks,
    }


def check_credits(credits, plan: dict) -> dict | None:
    if credits is None:
        return None
    _only(plan["theme"], ("credits",), True, "credits", "dump")
    lines = credits.get("lines") if isinstance(credits, dict) else None
    if not isinstance(lines, list) or not all(isinstance(line, str) for line in lines):
        raise PlanError(
            'credits: harus {"lines": [teks, ...], "from": beat, "to": beat}'
        )
    start = pf.number(credits, "from", 0.0, "credits")
    stop = positive(credits, "to", None, "credits")
    if not start < stop <= plan["end"]:
        raise PlanError("credits: to harus setelah from dan paling lambat end video")
    return {"lines": credits["lines"], "from": start, "to": stop}


def every_file_once(plan: dict, base: Path) -> None:
    """Setiap foto dan video di folder dump.json dipakai tepat satu kali."""
    used: dict[Path, list[int]] = {}
    for slot in plan["slots"]:
        used.setdefault(slot["src"].resolve(), []).append(slot["index"])
    repeated = [
        f"{path.name} (slots {', '.join(map(str, idx))})"
        for path, idx in used.items()
        if len(idx) > 1
    ]
    skip = {plan["music"].resolve()} if plan["music"] else set()
    prefixes = tuple(plan["ignore"])
    files = [
        item
        for item in sorted(base.iterdir())
        if item.is_file()
        and item.resolve() not in skip
        and not (prefixes and item.name.startswith(prefixes))
    ]
    unused = [
        item.name
        for item in files
        if item.suffix.lower() in MEDIA_EXT and item.resolve() not in used
    ]
    heic = [item.name for item in files if item.suffix.lower() in HEIC_EXT]
    problems = []
    if unused:
        problems.append(f"belum dipakai: {', '.join(unused)}")
    if heic:
        problems.append(
            f"foto HEIC belum diubah ke JPG: {', '.join(heic)} (ubah dengan utility "
            "heic_ke_jpg, lalu pindahkan file HEIC-nya keluar folder)"
        )
    if repeated:
        problems.append(f"dipakai lebih dari sekali: {'; '.join(repeated)}")
    if problems:
        raise PlanError(
            "setiap foto dan video di folder footage dipakai tepat satu kali; "
            + ". ".join(problems)
            + ". Tambahkan slot, hapus slot ganda, atau isi ignore."
        )


def load_dump(path: Path) -> dict:
    """Baca dan periksa dump.json. Kesalahan pertama dilaporkan sebagai PlanError."""
    path = Path(path)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise PlanError(f"dump.json tidak bisa dibaca: {error}") from error
    if not isinstance(raw, dict):
        raise PlanError("dump.json harus berisi satu objek JSON")
    base = path.parent
    theme = raw.get("theme", "story")
    if theme not in THEMES:
        raise PlanError(
            f"theme tidak dikenal: {theme!r} (pilihan: {', '.join(THEMES)})"
        )
    grade = raw.get("grade", "none")
    if grade not in pf.GRADES:
        raise PlanError(
            f"grade tidak dikenal: {grade!r} (pilihan: {', '.join(pf.GRADES)})"
        )
    pf.check_music(raw.get("music"), "dump: music")
    plan = {
        "theme": theme,
        "grade": grade,
        "end": positive(raw, "end", None, "dump"),
        "music": _resolve(raw["music"], base, "music") if raw.get("music") else None,
        "music_start": pf.number(raw, "music_start", 0.0, "dump"),
        "date_stamp": _flag(raw, "date_stamp", "dump"),
    }
    _only(theme, ("story", "credits"), plan["date_stamp"], "date_stamp", "dump")
    resets = raw.get("resets", [])
    if not isinstance(resets, list):
        raise PlanError("resets harus daftar beat, misalnya [32, 48]")
    plan["resets"] = sorted(
        pf.number({"reset": r}, "reset", 0.0, "resets") for r in resets
    )
    ignore = raw.get("ignore", [])
    if not isinstance(ignore, list) or not all(
        isinstance(item, str) and item for item in ignore
    ):
        raise PlanError('ignore harus daftar awalan nama file, misalnya ["cadangan-"]')
    plan["ignore"] = ignore
    plan["beats"] = _beat_times(raw, base, plan["end"])
    plan["people"] = _people(raw, base)
    slots = raw.get("slots")
    if not isinstance(slots, list) or not slots:
        raise PlanError("dump.json butuh slots: daftar momen, minimal satu")
    plan["slots"] = [check_slot(slot, i, plan, base) for i, slot in enumerate(slots)]
    titles = raw.get("titles", [])
    if not isinstance(titles, list):
        raise PlanError("titles harus daftar judul")
    plan["titles"] = [check_title(title, i, plan) for i, title in enumerate(titles)]
    plan["credits"] = check_credits(raw.get("credits"), plan)
    every_file_once(plan, base)
    return plan


def _beat_times(raw: dict, base: Path, end: float) -> list[float]:
    if "beats" in raw:
        path = _resolve(raw["beats"], base, "beats")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise PlanError(f"beats: {path.name} tidak bisa dibaca: {error}") from error
        times = data.get("beats") if isinstance(data, dict) else data
        if not isinstance(times, list) or len(times) < 2:
            raise PlanError(
                f"beats: {path.name} butuh daftar 'beats' berisi minimal dua detik"
            )
        times = [
            pf.number({"beat": t}, "beat", 0.0, f"beats {path.name}") for t in times
        ]
        if any(b <= a for a, b in pairwise(times)):
            raise PlanError(f"beats: detik di {path.name} harus terus naik")
        return times
    if "bpm" in raw:
        bpm = positive(raw, "bpm", None, "dump", high=400)
        return [k * 60 / bpm for k in range(math.ceil(end) + 2)]
    raise PlanError(
        "dump.json butuh beats (hasil analyze_audio.py skill clip) atau bpm"
    )


def _people(raw: dict, base: Path) -> dict:
    if not raw.get("people"):
        return {}
    path = _resolve(raw["people"], base, "people")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise PlanError(f"people: {path.name} tidak bisa dibaca: {error}") from error
    if not isinstance(data, dict):
        raise PlanError(f"people: {path.name} harus objek hasil detect_people.py")
    return data


# --------------------------------------------------------------------------
# ffmpeg: proxy, latar blur, tanggal, dan lembar pratinjau
# --------------------------------------------------------------------------


def _ffmpeg(args: list[str]) -> None:
    done = subprocess.run(
        [pf.program("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        raise RuntimeError(f"ffmpeg gagal:\n{done.stderr[-800:]}")


def probe_size(path: Path) -> tuple[int, int]:
    """Lebar dan tinggi frame pertama yang sudah tegak, misalnya proxy atau PNG."""
    out = subprocess.run(
        [
            pf.program("ffprobe"),
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height",
            "-of",
            "csv=p=0:s=x",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    width, height = out.split("x")[:2]
    return int(width), int(height)


def grade_filter(grade: str, src: Path, start: float, length: float, flip: bool) -> str:
    """Filter grade dari skill clip. Unified diukur dari bagian yang dipakai saja."""
    parts = []
    if grade == "unified":
        view = "hflip" if flip else "null"
        parts.append(pf.match_filter(pf.sample(src, start, length, view)))
    if pf.GRADES.get(grade):
        parts.append(pf.GRADES[grade])
    return ",".join(parts)


SCALE = (
    f"scale='min({PROXY_LONG},iw)':'min({PROXY_LONG},ih)'"
    ":force_original_aspect_ratio=decrease:force_divisible_by=2:flags=lanczos"
)


def photo_proxy(src: Path, dst: Path, grade: str) -> None:
    """Foto tegak (orientasi EXIF dijalankan ffmpeg), sisi panjang paling besar 1920."""
    _ffmpeg(
        [
            "-i",
            str(src),
            "-vf",
            ",".join(filter(None, [SCALE, grade])),
            "-frames:v",
            "1",
            "-q:v",
            "2",
            str(dst),
        ]
    )


def video_proxy(
    src: Path,
    dst: Path,
    start: float,
    seconds: float,
    speed: float,
    flip: bool,
    grade: str,
    hold: float,
    sharpen: bool,
) -> None:
    """Potongan video selama `seconds` setelah dipercepat, lalu frame terakhir ditahan
    selama `hold` detik, untuk kartu yang masih terlihat di bawah kartu berikutnya."""
    parts = ["hflip"] if flip else []
    parts += [f"setpts=(PTS-STARTPTS)/{speed:g}", f"fps={FPS}", SCALE]
    parts += ["unsharp=5:5:0.6"] if sharpen else []
    parts += [grade] if grade else []
    parts += ["format=yuv420p", f"tpad=stop_mode=clone:stop_duration={hold:.3f}"]
    _ffmpeg(
        [
            "-ss",
            f"{start:.3f}",
            "-t",
            f"{seconds * speed:.3f}",
            "-i",
            str(src),
            "-vf",
            ",".join(parts),
            "-an",
            "-c:v",
            "libx264",
            "-crf",
            "17",
            "-preset",
            "fast",
            str(dst),
        ]
    )


def background(proxy: Path, dst: Path) -> None:
    """Latar blur untuk tema full: gambar yang sama, seperempat ukuran, digelapkan."""
    small = f"{W // 4}:{H // 4}"
    blur = (
        f"scale={small}:force_original_aspect_ratio=increase,crop={small},"
        "gblur=sigma=9,colorchannelmixer=rr=0.55:gg=0.55:bb=0.55"
    )
    _ffmpeg(["-i", str(proxy), "-frames:v", "1", "-vf", blur, "-q:v", "3", str(dst)])


def read_date(src: Path) -> str | None:
    """Tanggal pengambilan sebagai YYYY-MM-DD: EXIF foto, atau creation time video."""
    if src.suffix.lower() in pf.IMAGE_EXT:
        args = [
            "-select_streams",
            "v:0",
            "-read_intervals",
            "%+#1",
            "-show_entries",
            "frame_tags",
        ]
        keys = ("DateTimeOriginal", "DateTimeDigitized", "DateTime")
    else:
        args = ["-show_entries", "format_tags"]
        keys = ("com.apple.quicktime.creationdate", "creation_time")
    out = subprocess.run(
        [pf.program("ffprobe"), "-v", "error", *args, "-of", "json", str(src)],
        capture_output=True,
        text=True,
        check=False,
    ).stdout
    data = json.loads(out or "{}")
    tags: dict[str, str] = {}
    for item in [*data.get("frames", []), data.get("format", {})]:
        tags.update(
            {key.split("/")[-1]: value for key, value in item.get("tags", {}).items()}
        )
    for key in keys:
        found = re.match(r"(\d{4})[:-](\d{2})[:-](\d{2})", tags.get(key, ""))
        if found:
            return "-".join(found.groups())
    return None


def stamp(date: str | None) -> str | None:
    """Tanggal ala kamera film: 2026-06-15 menjadi '26 06 15."""
    return f"'{date[2:4]} {date[5:7]} {date[8:10]}" if date else None


def _cache_name(slot: dict, grade: str, flip: bool, seconds: float, hold: float) -> str:
    """Nama proxy dari isi pengaturannya, jadi build ulang melewati proxy yang sama.

    Panjang slot hanya mengubah proxy video. Proxy foto tetap sama walaupun
    ketukannya digeser.
    """
    if not slot["video"]:
        seconds = hold = 0.0
    info = slot["src"].stat()
    key = json.dumps(
        [
            str(slot["src"].resolve()),
            info.st_mtime_ns,
            info.st_size,
            grade,
            flip,
            slot["in"],
            slot["speed"],
            round(seconds, 3),
            round(hold, 3),
        ]
    )
    digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:10]
    stem = re.sub(r"[^\w.-]", "_", slot["src"].stem)[:40]
    return f"{stem}-{digest}{'.mp4' if slot['video'] else '.jpg'}"


def _label(text: str) -> str:
    """Teks aman untuk drawtext: hanya huruf, angka, spasi, dan . + ( ) -."""
    return re.sub(r"[^\w .+()-]", "_", text)


def preview(plan_path: Path, sheet: Path, emit=print) -> int:
    """Satu lembar berisi frame setiap slot dengan kotak fokus, tanpa encoding.

    Hijau: orang yang dijaga tetap terlihat. Putih (full): bagian yang terlihat di
    layar. Merah (credits): bagian kartu yang tertutup kolom kredit. Mengembalikan
    jumlah slot.
    """
    plan_path, sheet = Path(plan_path), Path(sheet)
    plan = load_dump(plan_path)
    if sheet.resolve().parent == plan_path.parent.resolve():
        raise PlanError(
            "simpan lembar pratinjau di luar folder footage, supaya tidak "
            "dihitung sebagai footage yang belum dipakai"
        )
    beats = Beats(plan["beats"])
    with tempfile.TemporaryDirectory() as tmp:
        for k, slot in enumerate(plan["slots"]):
            seconds = (
                beats.sec(slot["at"] + slot["beats"]) - beats.sec(slot["at"])
            ) * slot["speed"]
            flip = pf.mirrored(slot["src"])
            look = grade_filter(plan["grade"], slot["src"], slot["in"], seconds, flip)
            still = Path(tmp) / f"s{k:03d}.png"
            pf.grab(
                slot["src"],
                still,
                slot["in"],
                ",".join(filter(None, ["hflip" if flip else "", look])) or "null",
            )
            iw, ih = probe_size(still)
            focus = slot["focus"] or focus_box(
                plan["people"].get(slot["src"].name), slot["in"], slot["in"] + seconds
            )
            boxes = [(focus, "lime")] if focus else []
            if plan["theme"] == "full":
                boxes.append(
                    (visible_part(cover_layout(iw, ih, focus)["box"]), "white")
                )
            if plan["theme"] == "credits" and not slot["center"]:
                x, _, w, _ = credits_card(iw, ih, focus, k)["box"]
                left = (CREDITS_LEFT - x - BIG_BORDER) / (w - 2 * BIG_BORDER)
                if left < 1:
                    boxes.append(([max(0.0, left), 0.0, 1.0, 1.0], "red"))
            draw = [
                f"drawbox=x=iw*{x0:.4f}:y=ih*{y0:.4f}:w=iw*{x1 - x0:.4f}:h=ih*{y1 - y0:.4f}"
                f":color={color}:t='max(3,iw/150)'"
                for (x0, y0, x1, y1), color in boxes
            ]
            name = f"{k + 1:02d} {slot['src'].name} beat {slot['at']:g}"
            name += f" in {slot['in']:g}s" if slot["video"] else ""
            caption = (
                f"drawtext=text='{_label(name)}':expansion=none:x=4:y=4:fontsize=13"
                ":fontcolor=yellow:box=1:boxcolor=black@0.7"
            )
            tile = [
                *draw,
                "scale=360:360:force_original_aspect_ratio=decrease",
                "pad=360:360:(ow-iw)/2:(oh-ih)/2:black",
                caption,
            ]
            pf.grab(still, Path(tmp) / f"{k:03d}.jpg", 0.0, ",".join(tile))
        cols = 6
        rows = -(-len(plan["slots"]) // cols)
        _ffmpeg(
            [
                "-framerate",
                "1",
                "-i",
                str(Path(tmp) / "%03d.jpg"),
                "-vf",
                f"tile={cols}x{rows}:color=black",
                "-frames:v",
                "1",
                str(sheet),
            ]
        )
    emit(f"Pratinjau: {sheet} ({len(plan['slots'])} slot)")
    return len(plan["slots"])


# --------------------------------------------------------------------------
# Build: proxy dan plan.json untuk template
# --------------------------------------------------------------------------


def build(plan_path: Path, project: Path, emit=print) -> dict:
    """Buat proxy di <project>/public/footage dan tulis <project>/src/dump/plan.json.

    Mengembalikan ringkasan: jumlah slot, durasi dalam detik, dan peringatan.
    """
    plan_path, project = Path(plan_path), Path(project)
    plan = load_dump(plan_path)
    beats = Beats(plan["beats"])
    layers, end = timeline(plan, beats)
    out = project / "public" / "footage"
    out.mkdir(parents=True, exist_ok=True)
    warnings = [note for note in [beats_cover(plan["beats"], plan["end"])] if note]
    for order, layer in enumerate(layers):
        slot = layer["slot"]
        seconds = (layer["own"] - layer["from"]) / FPS
        hold = (layer["to"] - layer["own"]) / FPS + 0.5
        flip = pf.mirrored(slot["src"])
        proxy = out / _cache_name(slot, plan["grade"], flip, seconds, hold)
        if slot["video"]:
            length = pf.duration(slot["src"])
            if slot["in"] >= length - 0.05:
                raise PlanError(
                    f"slots[{slot['index']}]: in {slot['in']:g} melewati panjang "
                    f"{slot['src'].name} ({length:.1f} dtk)"
                )
            if slot["in"] + seconds * slot["speed"] > length:
                warnings.append(
                    f"{slot['src'].name} lebih pendek dari slotnya; frame terakhir ditahan"
                )
        if not proxy.exists():
            look = grade_filter(
                plan["grade"], slot["src"], slot["in"], seconds * slot["speed"], flip
            )
            if slot["video"]:
                sharpen = max(probe_size(slot["src"])) < LOW_RES
                video_proxy(
                    slot["src"],
                    proxy,
                    slot["in"],
                    seconds,
                    slot["speed"],
                    flip,
                    look,
                    hold,
                    sharpen,
                )
            else:
                photo_proxy(slot["src"], proxy, look)
        iw, ih = probe_size(proxy)
        focus = slot["focus"] or focus_box(
            plan["people"].get(slot["src"].name),
            slot["in"],
            slot["in"] + seconds * slot["speed"],
        )
        if plan["theme"] == "story":
            place = story_card(iw, ih, order)
        elif plan["theme"] == "credits":
            place = credits_card(iw, ih, focus, order, slot["center"])
        else:
            place = cover_layout(iw, ih, focus)
        bg = None
        if plan["theme"] == "full" and not place["full"]:
            bg = proxy.with_name(f"{proxy.stem}-bg.jpg")
            if not bg.exists():
                background(proxy, bg)
        date = (
            stamp(slot["date"] or read_date(slot["src"]))
            if plan["date_stamp"]
            else None
        )
        layer["json"] = {
            "src": f"footage/{proxy.name}",
            "kind": "video" if slot["video"] else "photo",
            "from": layer["from"],
            "to": layer["to"],
            "z": layer["z"],
            "box": place["box"],
            "rot": place["rot"],
            "border": place["border"],
            "bg": f"footage/{bg.name}" if bg else None,
            "origin": place.get("origin"),
            "zoom": plan["theme"] == "full"
            and not slot["video"]
            and layer["to"] - layer["from"] >= 14,
            "flash": slot["flash"],
            "shrinkAt": (
                beats.frame(slot["shrink_at"])
                if slot["shrink_at"] is not None
                else None
            ),
            "date": date,
        }
        mark = "  (cermin dibalik)" if flip else ""
        emit(
            f"{order + 1:02d} {slot['src'].name} -> {proxy.name}  beat {slot['at']:g}"
            f"+{slot['beats']:g}{mark}"
        )
    titles = [title_frames(title, beats, plan["theme"]) for title in plan["titles"]]
    for title in titles:
        if len(title["text"]) * title["size"] * TITLE_WIDTH[title["font"]] > W - 80:
            warnings.append(
                f"judul {title['text']!r} mungkin lebih lebar dari layar; kecilkan size"
            )
    credits = None
    if plan["credits"]:
        credits = {
            "lines": plan["credits"]["lines"],
            "from": beats.frame(plan["credits"]["from"]),
            "to": beats.frame(plan["credits"]["to"]),
            "lineHeight": CREDIT_LINE_H,
            "left": CREDITS_LEFT,
        }
        travel = (H + len(credits["lines"]) * CREDIT_LINE_H) / H
        if travel / ((credits["to"] - credits["from"]) / FPS) > 0.45:
            warnings.append(
                "kredit bergulir lebih cepat dari 0,45 tinggi layar per detik dan sulit "
                "dibaca; panjangkan from-to atau kurangi baris"
            )
    music = pf.copy_music(project, str(plan["music"])) if plan["music"] else None
    result = {
        "theme": plan["theme"],
        "width": W,
        "height": H,
        "fps": FPS,
        "durationInFrames": end,
        "music": music,
        "musicStartFrame": round(plan["music_start"] * FPS),
        "layers": [layer["json"] for layer in layers],
        "labels": label_runs(layers) if plan["theme"] == "story" else [],
        "titles": titles,
        "credits": credits,
    }
    target = project / "src" / "dump" / "plan.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    for warning in warnings:
        emit(f"PERINGATAN {warning}")
    emit(
        f"Selesai: {len(layers)} slot, tema {plan['theme']}, {end / FPS:.1f} dtk, {target}"
    )
    return {"slots": len(layers), "seconds": end / FPS, "warnings": warnings}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Siapkan footage dan plan.json untuk Photo Dump."
    )
    parser.add_argument("--plan", required=True, help="dump.json di folder footage")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preview", help="lembar pratinjau .jpg saja, tanpa encoding")
    mode.add_argument(
        "--project", help="folder proyek Remotion (salinan assets/template)"
    )
    args = parser.parse_args(argv)
    try:
        if args.preview:
            preview(Path(args.plan), Path(args.preview))
        else:
            build(Path(args.plan), Path(args.project))
    except (PlanError, RuntimeError, subprocess.CalledProcessError, OSError) as error:
        raise SystemExit(f"dump.json: {error}") from error


if __name__ == "__main__":
    main()
