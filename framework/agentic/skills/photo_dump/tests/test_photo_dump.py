"""Tests without a model or network for the Photo Dump scripts, the template and the wrapper.

The ffmpeg tests make their own footage with ffmpeg's testsrc2 and color sources (a vertical
phone-like clip, a short landscape clip, a still photo and a clip stored as a mirror), so no
real recording is needed; they are skipped without ffmpeg.

    uv run pytest framework/agentic/skills/photo_dump -q -p no:cacheprovider
"""

import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
from itertools import pairwise
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parent.parent
TEMPLATE = SKILL / "assets" / "template"


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


skill = load("_test_photo_dump_skill", SKILL / "photo_dump_skill.py")
dp = load("_test_detect_people", SKILL / "scripts" / "detect_people.py")
bd = skill._dump

HAS_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None
needs_ffmpeg = pytest.mark.skipif(not HAS_FFMPEG, reason="ffmpeg/ffprobe not on PATH")
PLAN_KEYS = {
    "theme",
    "width",
    "height",
    "fps",
    "durationInFrames",
    "music",
    "musicStartFrame",
    "layers",
    "labels",
    "titles",
    "credits",
}


def rotated_bounds(box: list[float], rot: float) -> tuple[float, float, float, float]:
    x, y, w, h = box
    turn = math.radians(abs(rot))
    bw = w * math.cos(turn) + h * math.sin(turn)
    bh = w * math.sin(turn) + h * math.cos(turn)
    cx, cy = x + w / 2, y + h / 2
    return cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2


# --------------------------------------------------------------------------
# Beats, focus and placement
# --------------------------------------------------------------------------


def test_beats_interpolate_half_beats_and_continue_after_the_last_beat():
    beats = bd.Beats([0.1, 0.6, 1.1, 1.7])
    assert beats.sec(0) == pytest.approx(0.1)
    assert beats.sec(1.5) == pytest.approx(0.85)
    assert beats.sec(2.5) == pytest.approx(1.4)
    # past the last beat: the mean gap (1.6 s / 3 beats)
    assert beats.sec(5) == pytest.approx(1.7 + 2 * 0.5333, abs=1e-3)
    assert beats.frame(1) == 18
    assert bd._beat_times({"bpm": 120}, Path("."), 8) == [k * 0.5 for k in range(10)]


def test_beats_that_end_before_the_video_get_a_warning():
    assert bd.beats_cover([0.1, 0.6, 1.1], 2) is None
    assert bd.beats_cover(bd._beat_times({"bpm": 100}, Path("."), 7.5), 7.5) is None
    note = bd.beats_cover([0.1, 0.6, 1.1], 3)
    assert "ketukan 2 (detik 1.1)" in note and "--length" in note


def test_photo_proxies_keep_their_name_when_the_slot_moves(tmp_path):
    photo, clip = tmp_path / "taman.jpg", tmp_path / "pantai.mp4"
    photo.write_bytes(b"jpg")
    clip.write_bytes(b"mp4")
    slot = {"src": photo, "video": False, "in": 0.0, "speed": 1.0}
    assert bd._cache_name(slot, "none", False, 0.5, 1.0) == bd._cache_name(
        slot, "none", False, 2.0, 0.5
    )
    assert bd._cache_name(slot, "none", False, 0.5, 1.0) != bd._cache_name(
        slot, "unified", False, 0.5, 1.0
    )
    video = {**slot, "src": clip, "video": True}
    name = bd._cache_name(video, "none", False, 0.5, 1.0)
    assert name.endswith(".mp4")
    assert name != bd._cache_name(video, "none", False, 2.0, 1.0)


def test_focus_box_keeps_the_main_people_inside_the_used_seconds():
    entry = {
        "kind": "video",
        "frames": [
            {"t": 0.0, "people": [[0.6, 0.2, 0.9, 0.9, 0.9]]},
            {
                "t": 2.0,
                "people": [
                    [0.1, 0.3, 0.4, 0.95, 0.8],
                    [0.45, 0.5, 0.5, 0.6, 0.9],  # far behind: 0.1 high
                    [0.7, 0.1, 0.8, 0.9, 0.3],
                ],
            },  # low score
            {"t": 5.0, "people": [[0.0, 0.0, 1.0, 1.0, 0.9]]},
        ],
    }
    assert bd.focus_box(entry, 1.9, 2.5) == [0.1, 0.3, 0.4, 0.95]
    assert bd.focus_box(entry, 0.0, 2.0) == [0.1, 0.2, 0.9, 0.95]
    assert bd.focus_box(entry, 3.0, 4.0) is None
    photo = {
        "kind": "photo",
        "frames": [{"t": 0.0, "people": [[0.2, 0.2, 0.5, 0.9, 0.7]]}],
    }
    assert bd.focus_box(photo, 10.0, 11.0) == [0.2, 0.2, 0.5, 0.9]
    assert bd.focus_box(None) is None


def test_cover_layout_fills_the_screen_when_the_people_fit():
    place = bd.cover_layout(1080, 1920, [0.3, 0.3, 0.7, 0.7])
    assert place["box"] == [0.0, 0.0, 1080.0, 1920.0] and place["full"]
    # a tall picture with the people near the top keeps the top on screen
    place = bd.cover_layout(1080, 3840, [0.3, 0.05, 0.7, 0.25])
    assert place["full"] and place["box"][1] == 0.0


def test_cover_layout_shrinks_for_a_wide_group_and_asks_for_a_background():
    focus = [0.1, 0.3, 0.9, 0.9]
    place = bd.cover_layout(4000, 3000, focus)
    assert not place["full"]
    x0, y0, x1, y1 = bd.visible_part(place["box"])
    assert x0 <= focus[0] and y0 <= focus[1] and x1 >= focus[2] and y1 >= focus[3]
    # the people sit in the middle of the Story safe zone
    assert place["origin"] == [540.0, bd.SAFE_MID]


@pytest.mark.parametrize(
    "aspect", [(9, 16), (3, 4), (4, 5), (1, 1), (4, 3), (16, 9), (3, 1), (1, 3)]
)
def test_story_cards_stay_inside_the_story_safe_zone(aspect):
    for order in range(40):
        card = bd.story_card(aspect[0] * 400, aspect[1] * 400, order)
        left, top, right, bottom = rotated_bounds(card["box"], card["rot"])
        assert left >= 0 and right <= bd.W
        assert top >= bd.SAFE_TOP and bottom <= bd.H - bd.SAFE_BOTTOM
        assert bottom < bd.LABEL_Y - 24
        inner_w = card["box"][2] - 2 * bd.CARD_BORDER
        inner_h = card["box"][3] - 2 * bd.CARD_BORDER
        assert inner_w / inner_h == pytest.approx(aspect[0] / aspect[1], rel=1e-3)
    assert bd.LABEL_Y + 40 <= bd.H - bd.SAFE_BOTTOM


def test_story_cards_tilt_to_alternating_sides():
    turns = [bd.tilt(order)[0] for order in range(12)]
    assert all(a * b < 0 for a, b in pairwise(turns))
    assert (
        max(abs(turn) for turn in turns) <= 2.9
        and min(abs(turn) for turn in turns) >= 0.8
    )


@pytest.mark.parametrize("right", [0.3, 0.75, 0.9, 1.0])
@pytest.mark.parametrize("size", [(1080, 1920), (1920, 1080), (900, 1200), (2000, 500)])
def test_credits_card_shrinks_until_people_clear_the_credit_column(right, size):
    iw, ih = size
    card = bd.credits_card(iw, ih, [0.1, 0.1, right, 0.9], 3)
    x, y, w, h = card["box"]
    image_w = w - 2 * bd.BIG_BORDER
    assert x == bd.BIG_MARGIN
    assert x + bd.BIG_BORDER + right * image_w <= bd.FOCUS_RIGHT + 0.5
    assert y >= bd.SAFE_TOP - 1 and y + h <= bd.H - bd.SAFE_BOTTOM + 1
    fit = min(
        (bd.BIG_BOX[0] - 2 * bd.BIG_BORDER) / iw,
        (bd.BIG_BOX[1] - 2 * bd.BIG_BORDER) / ih,
    )
    assert image_w / iw >= 0.73 * fit
    centered = bd.credits_card(iw, ih, [0.1, 0.1, right, 0.9], 3, center=True)
    assert centered["box"][0] == pytest.approx((bd.W - centered["box"][2]) / 2, abs=0.1)


# --------------------------------------------------------------------------
# Timing: the pile, labels and titles
# --------------------------------------------------------------------------


def layers_at(starts: list[int], length: int = 15) -> list[dict]:
    return [
        {"slot": {"label": None}, "from": s, "own": s + length, "to": s + length}
        for s in starts
    ]


def test_pile_keeps_cards_until_two_later_cards_land_and_clears_at_resets():
    layers = layers_at([0, 15, 30, 45, 60])
    bd.pile(layers, [40], 100)
    assert [layer["to"] for layer in layers] == [30, 40, 40, 100, 100]
    assert [layer["z"] for layer in layers] == [1, 2, 3, 4, 5]
    # a long wait for the next cards: at most 54 extra frames
    layers = layers_at([0, 100, 200])
    bd.pile(layers, [], 300)
    assert layers[0]["to"] == 15 + bd.MAX_EXTRA


def test_labels_of_cards_in_a_row_become_one_label():
    layers = layers_at([0, 15, 30, 45])
    for layer, text in zip(layers, ["Juni", "Juni", None, "Juni"]):
        layer["slot"]["label"] = text
    assert bd.label_runs(layers) == [
        {"text": "Juni", "from": 0, "to": 30},
        {"text": "Juni", "from": 45, "to": 60},
    ]


def test_titles_reveal_letter_by_letter_and_accept_their_own_masks():
    assert bd.reveal_masks("2026") == ["1000", "1100", "1110", "1111"]
    assert bd.reveal_masks("A B") == ["100", "101"]
    plan = {"end": 16, "theme": "story"}
    title = bd.check_title(
        {"text": "2026", "at": 1, "end": 6, "steps": ["1001", "all"]}, 0, plan
    )
    assert title["masks"] == ["1001", "1111"]
    shown = bd.title_frames(title, bd.Beats([0.0, 0.6, 1.2]), "story")
    assert [step["frame"] for step in shown["steps"]] == [18, 27]
    assert shown["color"] == bd.COLORS["plain"][1] and shown["y"] == 960
    with pytest.raises(bd.PlanError, match="harus 4 angka 0 atau 1"):
        bd.check_title({"text": "2026", "end": 4, "steps": ["10"]}, 0, plan)
    with pytest.raises(bd.PlanError, match="kotak balasan Instagram Story"):
        bd.check_title({"text": "2026", "end": 4, "y": 0.9}, 0, plan)


# --------------------------------------------------------------------------
# dump.json checks
# --------------------------------------------------------------------------


def write_dump(folder: Path, **fields) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    for name in ("taman.jpg", "pantai.mp4"):
        (folder / name).touch()
    data = {
        "theme": "story",
        "bpm": 120,
        "end": 8,
        "slots": [
            {"src": "taman.jpg", "at": 0},
            {"src": "pantai.mp4", "at": 1, "beats": 2},
        ],
    }
    data.update(fields)
    path = folder / "dump.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_a_complete_dump_reads_without_ffmpeg(tmp_path):
    plan = bd.load_dump(write_dump(tmp_path / "f"))
    assert [slot["src"].name for slot in plan["slots"]] == ["taman.jpg", "pantai.mp4"]
    assert plan["slots"][1]["video"] and plan["slots"][1]["beats"] == 2.0
    layers, end = bd.timeline(plan, bd.Beats(plan["beats"]))
    assert end == 120 and [(layer["from"], layer["own"]) for layer in layers] == [
        (0, 15),
        (15, 45),
    ]


@pytest.mark.parametrize(
    "fields, message",
    [
        ({"theme": "polaroid"}, "theme tidak dikenal"),
        ({"music": "catatan.txt"}, "dump: music harus file audio atau video"),
        ({"slots": []}, "butuh slots"),
        (
            {
                "slots": [
                    {"src": "taman.jpg", "at": 0, "beats": 0},
                    {"src": "pantai.mp4", "at": 1},
                ]
            },
            "beats harus lebih dari 0",
        ),
        (
            {
                "slots": [
                    {"src": "taman.jpg", "at": 0, "in": 2},
                    {"src": "pantai.mp4", "at": 1},
                ]
            },
            "in dan speed hanya untuk video",
        ),
        (
            {
                "slots": [
                    {"src": "taman.jpg", "at": 0, "focus": [0.5, 0, 0.4, 1]},
                    {"src": "pantai.mp4", "at": 1},
                ]
            },
            r"focus harus \[x0, y0, x1, y1\]",
        ),
        (
            {
                "slots": [
                    {"src": "taman.jpg", "at": 7.5},
                    {"src": "pantai.mp4", "at": 1},
                ]
            },
            "lewat end 8",
        ),
        (
            {
                "theme": "full",
                "slots": [
                    {"src": "taman.jpg", "at": 0, "label": "Juni"},
                    {"src": "pantai.mp4", "at": 1},
                ],
            },
            "label hanya dipakai tema story",
        ),
        (
            {"credits": {"lines": ["Sari"], "from": 0, "to": 4}},
            "credits hanya dipakai tema credits",
        ),
        (
            {
                "slots": [
                    {"src": "taman.jpg", "at": 0, "date": "2026-06-01"},
                    {"src": "pantai.mp4", "at": 1},
                ]
            },
            "date hanya tampil bila date_stamp true",
        ),
        (
            {
                "slots": [
                    {"src": "taman.jpg", "at": 0},
                    {"src": "pantai.mp4", "at": 1, "speed": "2,hflip"},
                ]
            },
            "speed harus angka",
        ),
    ],
)
def test_dump_errors_are_plain_sentences(tmp_path, fields, message):
    with pytest.raises(bd.PlanError, match=message):
        bd.load_dump(write_dump(tmp_path / "f", **fields))


def test_a_dump_needs_beats_or_bpm(tmp_path):
    path = write_dump(tmp_path / "f")
    data = json.loads(path.read_text(encoding="utf-8"))
    data.pop("bpm")
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(bd.PlanError, match="beats .* atau bpm"):
        bd.load_dump(path)


def test_unreadable_files_are_named(tmp_path):
    path = tmp_path / "dump.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(bd.PlanError, match="dump.json tidak bisa dibaca"):
        bd.load_dump(path)
    folder = tmp_path / "f"
    write_dump(folder)
    (folder / "beats.json").write_text(
        json.dumps({"beats": [0.5, 0.4]}), encoding="utf-8"
    )
    with pytest.raises(bd.PlanError, match="harus terus naik"):
        bd.load_dump(write_dump(folder, beats="beats.json"))


def test_every_file_in_the_footage_folder_is_used_exactly_once(tmp_path):
    folder = tmp_path / "f"
    (folder / "kebun.mov").parent.mkdir(parents=True)
    (folder / "kebun.mov").touch()
    with pytest.raises(bd.PlanError, match="belum dipakai: kebun.mov"):
        bd.load_dump(write_dump(folder))
    twice = [
        {"src": "taman.jpg", "at": 0},
        {"src": "pantai.mp4", "at": 1},
        {"src": "taman.jpg", "at": 2},
        {"src": "kebun.mov", "at": 3},
    ]
    with pytest.raises(
        bd.PlanError, match=r"lebih dari sekali: taman.jpg \(slots 0, 2\)"
    ):
        bd.load_dump(write_dump(folder, slots=twice))
    assert bd.load_dump(write_dump(folder, ignore=["kebun"]))["ignore"] == ["kebun"]
    (folder / "IMG_0001.HEIC").touch()
    with pytest.raises(bd.PlanError, match="HEIC belum diubah ke JPG: IMG_0001.HEIC"):
        bd.load_dump(write_dump(folder, ignore=["kebun"]))
    plan = bd.load_dump(write_dump(folder, ignore=["kebun", "IMG_"]))
    assert len(plan["slots"]) == 2


# --------------------------------------------------------------------------
# Template and wrapper
# --------------------------------------------------------------------------


def test_template_has_no_dependencies_or_media_and_an_empty_plan():
    files = [p for p in TEMPLATE.rglob("*") if p.is_file()]
    assert not [p for p in files if "node_modules" in p.parts]
    assert not [
        p
        for p in files
        if p.suffix.lower() in {".mp4", ".mov", ".mp3", ".m4a", ".wav", ".jpg", ".png"}
    ]
    package = json.loads((TEMPLATE / "package.json").read_text(encoding="utf-8"))
    assert "--concurrency=6" in package["scripts"]["render"]
    assert package["dependencies"]["remotion"] == "4.0.550"
    plan = json.loads(
        (TEMPLATE / "src" / "dump" / "plan.json").read_text(encoding="utf-8")
    )
    assert set(plan) == PLAN_KEYS and plan["layers"] == []
    theme = (TEMPLATE / "src" / "dump" / "theme.ts").read_text(encoding="utf-8")
    assert re.search(rf"\bLABEL_Y = {bd.LABEL_Y};", theme)


def test_salin_template_refuses_a_folder_with_files(tmp_path, monkeypatch):
    monkeypatch.setenv("PHOTO_DUMP_ROOT", str(tmp_path))
    target = tmp_path / "recap-foto"
    assert skill.salin_template(str(target)).startswith("OK")
    assert (target / "src" / "dump" / "plan.json").is_file()
    assert skill.salin_template(str(target)).startswith("GAGAL")


def test_wrappers_write_only_inside_the_root(tmp_path, monkeypatch):
    root = tmp_path / "root"
    root.mkdir()
    monkeypatch.setenv("PHOTO_DUMP_ROOT", str(root))
    outside = str(tmp_path / "di-luar")
    for answer in (
        skill.salin_template(outside),
        skill.pratinjau_dump("dump.json", outside + ".jpg"),
        skill.siapkan_dump("dump.json", outside),
    ):
        assert answer.startswith("GAGAL") and "PHOTO_DUMP_ROOT" in answer
    assert skill.pratinjau_dump("dump.json", str(root / "lembar.png")).startswith(
        "GAGAL"
    )
    answer = skill.siapkan_dump("dump.json", str(root))
    assert answer.startswith("GAGAL")
    assert "bukan proyek Photo Dump" in answer or not HAS_FFMPEG


# --------------------------------------------------------------------------
# ffmpeg on synthetic footage
# --------------------------------------------------------------------------


def run_ffmpeg(*args) -> None:
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *map(str, args)],
        check=True,
    )


def left_and_right(path: Path) -> list[tuple[int, int, int]]:
    """RGB of one pixel near the left edge and one near the right edge, half way down."""
    width, height = bd.probe_size(path)
    raw = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(path),
            "-frames:v",
            "1",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-",
        ],
        capture_output=True,
        check=True,
    ).stdout
    row = height // 2 * width * 3
    return [tuple(raw[row + x * 3 : row + x * 3 + 3]) for x in (10, width - 10)]


@pytest.fixture(scope="module")
def footage(tmp_path_factory):
    if not HAS_FFMPEG:
        pytest.skip("ffmpeg/ffprobe not on PATH")
    root = tmp_path_factory.mktemp("dump")
    folder = root / "footage"
    folder.mkdir()
    run_ffmpeg(
        "-f",
        "lavfi",
        "-i",
        "testsrc2=size=360x640:rate=30",
        "-t",
        3,
        "-pix_fmt",
        "yuv420p",
        "-metadata",
        "creation_time=2026-06-15T10:20:30Z",
        folder / "vertikal.mp4",
    )
    run_ffmpeg(
        "-f",
        "lavfi",
        "-i",
        "testsrc2=size=640x360:rate=25",
        "-t",
        1.5,
        "-pix_fmt",
        "yuv420p",
        folder / "lanskap.mp4",
    )
    run_ffmpeg(
        "-f",
        "lavfi",
        "-i",
        "testsrc2=size=400x300",
        "-frames:v",
        1,
        folder / "foto.jpg",
    )
    # red left, blue right, stored with a mirror in the display matrix
    run_ffmpeg(
        "-f",
        "lavfi",
        "-i",
        "color=red:size=160x90:rate=30",
        "-f",
        "lavfi",
        "-i",
        "color=blue:size=160x90:rate=30",
        "-filter_complex",
        "[0][1]hstack",
        "-t",
        1,
        "-pix_fmt",
        "yuv420p",
        root / "polos.mp4",
    )
    run_ffmpeg(
        "-display_hflip", "-i", root / "polos.mp4", "-c", "copy", folder / "cermin.mp4"
    )
    (folder / "beats.json").write_text(
        json.dumps({"beats": [round(0.1 + 0.5 * k, 2) for k in range(10)]}),
        encoding="utf-8",
    )
    slots = [
        {"src": "foto.jpg", "at": 0, "beats": 1, "label": "Juni"},
        {"src": "vertikal.mp4", "at": 1, "beats": 1, "in": 0.5, "label": "Juni"},
        {"src": "lanskap.mp4", "at": 2, "beats": 2, "speed": 1.5},
        {"src": "cermin.mp4", "at": 4, "beats": 2, "flash": True},
    ]
    story = {
        "theme": "story",
        "beats": "beats.json",
        "end": 8,
        "resets": [4],
        "date_stamp": True,
        "slots": slots,
        "titles": [{"text": "2026", "at": 0, "end": 4, "color": "rose"}],
    }
    (folder / "dump.json").write_text(json.dumps(story), encoding="utf-8")
    plain = [
        {key: value for key, value in slot.items() if key != "label"} for slot in slots
    ]
    full = {"theme": "full", "beats": "beats.json", "end": 8, "slots": plain}
    (folder / "dump-full.json").write_text(json.dumps(full), encoding="utf-8")
    credits = {
        "theme": "credits",
        "beats": "beats.json",
        "end": 8,
        "slots": plain,
        "credits": {
            "lines": ["TAHUN INI", "", "Sari", "*bersama", "---", "Budi"],
            "from": 1,
            "to": 8,
        },
    }
    (folder / "dump-credits.json").write_text(json.dumps(credits), encoding="utf-8")
    return folder


def test_preview_sheet_shows_every_slot(footage, tmp_path):
    sheet = tmp_path / "lembar.jpg"
    assert bd.preview(footage / "dump-full.json", sheet, emit=lambda line: None) == 4
    assert bd.probe_size(sheet) == (2160, 360)
    with pytest.raises(bd.PlanError, match="di luar folder footage"):
        bd.preview(
            footage / "dump.json", footage / "lembar.jpg", emit=lambda line: None
        )


def test_build_story_writes_proxies_and_the_plan(footage, tmp_path):
    project = tmp_path / "proyek"
    lines: list[str] = []
    summary = bd.build(footage / "dump.json", project, emit=lines.append)
    assert summary["slots"] == 4 and summary["seconds"] == pytest.approx(
        round(4.1 * 30) / 30
    )
    plan = json.loads(
        (project / "src" / "dump" / "plan.json").read_text(encoding="utf-8")
    )
    assert set(plan) == PLAN_KEYS and plan["theme"] == "story"
    layers = plan["layers"]
    assert [layer["from"] for layer in layers] == [3, 18, 33, 63]
    # card 1 stays until card 3 lands; the reset at
    # beat 4 clears the table for the last card
    assert [layer["to"] for layer in layers] == [33, 63, 63, 123]
    assert plan["labels"] == [{"text": "Juni", "from": 3, "to": 33}]
    assert [layer["date"] for layer in layers] == [None, "'26 06 15", None, None]
    assert layers[3]["flash"] and plan["titles"][0]["color"] == bd.COLORS["rose"][1]
    for layer in layers:
        size = bd.probe_size(project / "public" / layer["src"])
        assert max(size) <= bd.PROXY_LONG
    mirrored = project / "public" / layers[3]["src"]
    (r_left, _, b_left), (r_right, _, b_right) = left_and_right(mirrored)
    assert r_left > b_left and b_right > r_right
    assert any("(cermin dibalik)" in line for line in lines)
    types = (TEMPLATE / "src" / "dump" / "types.ts").read_text(encoding="utf-8")
    assert all(re.search(rf"\b{key}\??:", types) for key in layers[0])
    # a second build reuses every proxy
    before = {
        path.name: path.stat().st_mtime_ns
        for path in (project / "public" / "footage").iterdir()
    }
    bd.build(footage / "dump.json", project, emit=lambda line: None)
    after = {
        path.name: path.stat().st_mtime_ns
        for path in (project / "public" / "footage").iterdir()
    }
    assert after == before


def test_build_full_and_credits_themes(footage, tmp_path):
    project = tmp_path / "proyek"
    bd.build(footage / "dump-full.json", project, emit=lambda line: None)
    plan = json.loads(
        (project / "src" / "dump" / "plan.json").read_text(encoding="utf-8")
    )
    photo, vertical = plan["layers"][0], plan["layers"][1]
    assert (
        photo["bg"] and (project / "public" / photo["bg"]).is_file() and photo["zoom"]
    )
    assert vertical["bg"] is None and vertical["box"] == [0.0, 0.0, 1080.0, 1920.0]
    assert plan["labels"] == [] and [layer["to"] for layer in plan["layers"]] == [
        18,
        33,
        63,
        93,
    ]
    bd.build(footage / "dump-credits.json", project, emit=lambda line: None)
    plan = json.loads(
        (project / "src" / "dump" / "plan.json").read_text(encoding="utf-8")
    )
    assert plan["credits"]["lines"][0] == "TAHUN INI" and plan["credits"]["from"] == 18
    assert all(layer["box"][0] == bd.BIG_MARGIN for layer in plan["layers"])


def test_read_date_from_video_metadata_and_photo_exif(footage, tmp_path):
    assert bd.read_date(footage / "vertikal.mp4") == "2026-06-15"
    assert bd.read_date(footage / "foto.jpg") is None
    image = pytest.importorskip("PIL.Image")
    picture = image.new("RGB", (64, 48), (200, 120, 40))
    exif = image.Exif()
    exif.get_ifd(0x8769)[36867] = "2026:07:01 08:00:00"
    picture.save(tmp_path / "exif.jpg", exif=exif.tobytes())
    assert bd.read_date(tmp_path / "exif.jpg") == "2026-07-01"
    assert bd.stamp("2026-07-01") == "'26 07 01"


def test_detect_people_reads_upright_frames_like_the_proxies(footage):
    np = pytest.importorskip("numpy")
    frames = list(dp.read_frames(footage / "cermin.mp4", fps=2))
    assert [second for second, _ in frames] == [0.0, 0.5]
    first = frames[0][1]
    assert first.shape == (90, 320, 3)
    assert (
        np.argmax(first[45, 10]) == 2 and np.argmax(first[45, 310]) == 0
    )  # BGR: red left, blue right

    def find(frame):
        height, width = frame.shape[:2]
        return [[width * 0.25, height * 0.1, width * 0.75, height * 0.9, 0.9]]

    found = dp.detect_folder(footage, find, fps=2, emit=lambda line: None)
    assert set(found) == {"foto.jpg", "vertikal.mp4", "lanskap.mp4", "cermin.mp4"}
    assert found["foto.jpg"] == {
        "kind": "photo",
        "frames": [{"t": 0.0, "people": [[0.25, 0.1, 0.75, 0.9, 0.9]]}],
    }
    assert (
        found["vertikal.mp4"]["kind"] == "video"
        and len(found["vertikal.mp4"]["frames"]) == 6
    )


# --------------------------------------------------------------------------
# Programs only from absolute PATH folders
# --------------------------------------------------------------------------

EXE = ".EXE" if os.name == "nt" else ""


def install(folder: Path, name: str) -> Path:
    """An empty program file that find_program accepts on this system."""
    folder.mkdir(parents=True, exist_ok=True)
    program = folder / f"{name}{EXE}"
    program.write_text("", encoding="utf-8")
    program.chmod(0o755)
    return program


@pytest.fixture
def bin_folder(tmp_path, monkeypatch):
    """The only absolute PATH folder, empty at first.

    ffmpeg and ffprobe are planted in the working folder and in a relative
    PATH folder. Neither may ever be run.
    """
    for name in ("ffmpeg", "ffprobe"):
        install(tmp_path / "work", name)
        install(tmp_path / "work" / "relative", name)
    (tmp_path / "bin").mkdir()
    monkeypatch.chdir(tmp_path / "work")
    monkeypatch.setenv("PATH", os.pathsep.join(["relative", str(tmp_path / "bin")]))
    monkeypatch.setenv("PATHEXT", ".EXE")
    return tmp_path / "bin"


def test_ffmpeg_in_the_working_folder_counts_as_missing(bin_folder):
    assert skill._ffmpeg_missing() == (
        "GAGAL ffmpeg dan ffprobe tidak ada di PATH. Install ffmpeg lebih dulu."
    )


def test_ffmpeg_and_ffprobe_run_by_their_full_paths(bin_folder, monkeypatch):
    ffmpeg, ffprobe = install(bin_folder, "ffmpeg"), install(bin_folder, "ffprobe")
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, stdout="4x3\n", stderr="")

    monkeypatch.setattr(bd.subprocess, "run", run)
    bd._ffmpeg(["-i", "foto.jpg", "proxy.jpg"])

    assert bd.probe_size(Path("proxy.jpg")) == (4, 3)
    assert [os.path.normcase(command[0]) for command in calls] == [
        os.path.normcase(str(ffmpeg)),
        os.path.normcase(str(ffprobe)),
    ]
