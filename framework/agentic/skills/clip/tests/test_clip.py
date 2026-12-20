"""Tests without a model or network for the Clip scripts, the template and clip_skill.py.

The ffmpeg tests make their own footage with ffmpeg's testsrc (a vertical phone-like clip, a
landscape clip and a still image), so no real recording is needed; they are skipped without ffmpeg.

    uv run pytest framework/agentic/skills/clip -q -p no:cacheprovider
"""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parent.parent
TEMPLATE = SKILL / "assets" / "template"
sys.path.insert(0, str(SKILL / "scripts"))
sys.path.insert(0, str(SKILL.parent.parent))
import analyze_audio as aa  # noqa: E402
import prepare_footage as pf  # noqa: E402
from skills.clip import clip_skill as skill  # noqa: E402

HAS_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None
needs_ffmpeg = pytest.mark.skipif(not HAS_FFMPEG, reason="ffmpeg/ffprobe not on PATH")


# --------------------------------------------------------------------------
# Pure logic
# --------------------------------------------------------------------------


def test_crop_filter_keeps_a_16_9_band_and_clamps_it():
    vf = pf.crop_filter(0.5, 0.68)
    assert vf.startswith("crop=w='min(iw,ih*16/9)':h='min(ih,iw*9/16)'")
    assert "y='max(0,min(ih-oh,ih*0.68-oh/2))'" in vf
    assert vf.endswith("scale=1920:1080:flags=lanczos,setsar=1,fps=30,format=yuv420p")
    assert "colorbalance" not in vf
    assert "eq=contrast=1.07" in pf.crop_filter(grade="cinematic")


def test_drop_prefers_a_phrase_start_after_the_roll():
    # Reference song: beats every 0.6 s; phrases start at
    # 3.61 and 5.20 s; the reference drop is 5.11 s.
    beats = [0.09, 0.81, 1.35, 1.93, 2.53, 3.20, 3.88, 4.48, 5.11, 5.76, 6.36, 6.97, 7.57]
    phrases = [{"sec": 0.0, "text": "a"}, {"sec": 3.61, "text": "b"}, {"sec": 5.2, "text": "c"}]
    strong_early = {3.88: 9.0}
    found = aa.drop_candidates(beats, phrases, lambda t: strong_early.get(t, 1.0))
    assert found[0] == {"sec": 5.11, "frame": 153, "onset": 1.0, "phrase": "c"}
    assert all(3.5 <= c["sec"] <= 7.5 for c in found) and len(found) == 4
    # without lyrics: the strongest beat that leaves time for the roll
    found = aa.drop_candidates(beats, [], lambda t: {5.76: 5.0, 3.88: 9.0}.get(t, 1.0))
    assert found[0]["sec"] == 5.76 and found[0]["phrase"] is None


def test_clip_frame_options_and_duration():
    assert aa.clip_frame_options(0.6) == {"reference_fixed_12f": 12, "two_thirds_beat": 12, "half_beat": 9,
                                          "one_beat": 18}
    # the reference: 154 intro frames + 50 clips
    # x 12 frames + 131 = 885 frames = 29.5 s
    assert skill.durasi_video(50) == pytest.approx(885 / 30)


def test_plan_errors_are_plain_sentences(tmp_path):
    plan = tmp_path / "plan.json"
    plan.write_text("{not json", encoding="utf-8")
    with pytest.raises(pf.PlanError, match="tidak bisa dibaca"):
        pf.load_plan(plan)
    plan.write_text(json.dumps({"hero": {"src": "a.mp4"}, "outro": {"src": "b.mp4"}}), encoding="utf-8")
    with pytest.raises(pf.PlanError, match="'clips'"):
        pf.load_plan(plan)
    plan.write_text(json.dumps({"hero": {}, "outro": {}, "clips": [{}], "grade": "vintage"}), encoding="utf-8")
    with pytest.raises(pf.PlanError, match="grade tidak dikenal"):
        pf.load_plan(plan)
    loaded = {"hero": {"src": "hero.mp4"}, "outro": {"src": "x.mp4"}, "clips": [{"src": "x.mp4"}]}
    (tmp_path / "x.mp4").write_bytes(b"")
    with pytest.raises(pf.PlanError, match="hero.mp4: file sumber tidak ada"):
        pf.plan_jobs(loaded, tmp_path)


def test_plan_jobs_resolve_paths_lengths_and_crops(tmp_path):
    for name in ("a.mov", "b.jpg"):
        (tmp_path / name).write_bytes(b"")
    plan = {"grade": "cinematic", "hero": {"src": "a.mov", "crop_y": 0.68},
            "outro": {"src": str(tmp_path / "a.mov"), "start": 2},
            "clips": [{"src": "b.jpg", "crop_y": 0.3, "note": "foto"}, {"src": "a.mov", "start": 8.6}]}
    jobs = pf.plan_jobs(plan, tmp_path)
    assert [j["name"] for j in jobs] == ["hero.mp4", "clip-01.mp4", "clip-02.mp4", "outro.mp4"]
    assert jobs[0]["src"] == tmp_path / "a.mov" and jobs[0]["length"] == pytest.approx(5.63)
    assert jobs[1]["length"] == pytest.approx(0.6) and jobs[1]["note"] == "foto"
    assert jobs[2]["start"] == 8.6 and jobs[3]["length"] == 4.6
    assert "ih*0.3-oh/2" in jobs[1]["vf"] and "colorbalance" in jobs[1]["vf"]


def test_plan_numbers_are_checked_before_they_reach_ffmpeg(tmp_path):
    (tmp_path / "a.mov").write_bytes(b"")
    base = {"hero": {"src": "a.mov"}, "outro": {"src": "a.mov"}}
    cases = [
        ({"crop_x": "0.5-ow/2)',movie=lain.png,overlay"}, "clip-01.mp4: crop_x harus angka 0 sampai 1"),
        ({"crop_y": 1.4}, "clip-01.mp4: crop_y harus angka 0 sampai 1"),
        ({"crop_y": True}, "clip-01.mp4: crop_y harus angka 0 sampai 1"),
        ({"start": -2}, "clip-01.mp4: start harus angka 0 atau lebih"),
        ({"start": "nan"}, "clip-01.mp4: start harus angka 0 atau lebih"),
    ]
    for values, message in cases:
        with pytest.raises(pf.PlanError, match=re.escape(message)):
            pf.plan_jobs({**base, "clips": [{"src": "a.mov", **values}]}, tmp_path)
    jobs = pf.plan_jobs({**base, "clips": [{"src": "a.mov", "crop_x": "0.25", "start": 3}]}, tmp_path)
    assert "iw*0.25-ow/2" in jobs[1]["vf"] and jobs[1]["start"] == 3.0
    with pytest.raises(ValueError):
        pf.crop_filter("0.5',movie=lain.png")
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({**base, "clips": [{}], "music_start": "12;x"}), encoding="utf-8")
    with pytest.raises(pf.PlanError, match="plan: music_start harus angka 0 atau lebih"):
        pf.load_plan(plan)


# --------------------------------------------------------------------------
# Template
# --------------------------------------------------------------------------


def test_template_timing_matches_the_measured_reference():
    config = (TEMPLATE / "src" / "clip" / "config.ts").read_text(encoding="utf-8")
    for key, value in {"rollFrames": 125, "labelSwap": 89, "blurInFrames": 2, "creditsDelay": 7,
                       "outroHold": 64, "fadeFrames": 39, "blackTail": 28}.items():
        assert re.search(rf"\b{key}: {value}\b", config), key
    assert 64 + 39 + 28 == skill.TAIL_FRAMES


def test_template_credits_are_long_enough_for_the_reference_speed():
    credits = (TEMPLATE / "src" / "clip" / "credits.ts").read_text(encoding="utf-8")
    lines = re.findall(r"^  [`'\"].*[`'\"],$", credits, flags=re.M)
    # 0.31 H/s over 50 clips needs about 150 to 160 lines of 0.0377 H
    assert 150 <= len(lines) <= 165
    assert "'---'," in credits and "'THE END'," in credits


def test_template_has_no_dependencies_or_media(tmp_path):
    files = [p for p in TEMPLATE.rglob("*") if p.is_file()]
    assert not [p for p in files if "node_modules" in p.parts]
    assert not [p for p in files if p.suffix.lower() in {".mp4", ".mov", ".mp3", ".m4a", ".wav", ".jpg", ".png"}]
    package = json.loads((TEMPLATE / "package.json").read_text(encoding="utf-8"))
    assert "--concurrency=6" in package["scripts"]["render"]


def test_salin_template_refuses_a_folder_with_files(tmp_path):
    target = tmp_path / "recap"
    assert skill.salin_template(str(target)).startswith("OK")
    assert (target / "src" / "clip" / "config.ts").is_file()
    assert skill.salin_template(str(target)).startswith("GAGAL")


def test_wrappers_write_only_inside_clip_root(tmp_path, monkeypatch):
    inside, outside = tmp_path / "kerja", tmp_path / "lain"
    inside.mkdir()
    monkeypatch.setenv("CLIP_ROOT", str(inside))
    plan = str(inside / "plan.json")
    sheet = outside / "crops.jpg"
    assert skill.pratinjau_rencana(plan, str(sheet)).startswith(f"GAGAL {sheet} berada di luar")
    assert skill.pratinjau_rencana(plan, str(inside / "crops.py")).endswith("harus berakhiran .jpg.")
    assert skill.siapkan_footage(plan, str(outside)).startswith(f"GAGAL {outside} berada di luar")
    assert not outside.exists()


# --------------------------------------------------------------------------
# ffmpeg
# --------------------------------------------------------------------------


def make_footage(folder: Path) -> None:
    def lavfi(source: str, out: str, seconds: float) -> None:
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", source,
                        "-t", str(seconds), "-pix_fmt", "yuv420p", str(folder / out)], check=True)

    lavfi("testsrc2=size=360x640:rate=30", "vertical.mp4", 3)    # a phone held upright
    lavfi("testsrc=size=640x360:rate=25", "landscape.mp4", 1.5)  # shorter than the outro needs
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    "testsrc2=size=400x300", "-frames:v", "1", str(folder / "still.jpg")], check=True)


def probe(path: Path) -> tuple[int, int, float]:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height:format=duration", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True).stdout
    data = json.loads(out)
    return data["streams"][0]["width"], data["streams"][0]["height"], float(data["format"]["duration"])


@pytest.fixture
def plan(tmp_path, monkeypatch):
    monkeypatch.setenv("CLIP_ROOT", str(tmp_path))  # the wrappers write only inside CLIP_ROOT
    raw = tmp_path / "raw"
    raw.mkdir()
    make_footage(raw)
    path = tmp_path / "plan.json"
    path.write_text(json.dumps({
        "grade": "cinematic",
        "hero": {"src": "raw/vertical.mp4", "start": 0, "crop_y": 0.7},
        "outro": {"src": "raw/landscape.mp4", "start": 0.5},
        "clips": [{"src": "raw/vertical.mp4", "start": 1.2, "crop_y": 0.3},
                  {"src": "raw/still.jpg", "crop_y": 0.6},
                  {"src": "raw/landscape.mp4", "start": 0.2}],
    }), encoding="utf-8")
    return path


@needs_ffmpeg
def test_preview_sheet(plan, tmp_path):
    sheet = tmp_path / "crops.jpg"
    text = skill.pratinjau_rencana(str(plan), str(sheet))
    assert text.startswith(f"OK {sheet} (5 momen: hero, 3 klip montase, outro)")
    width, height, _ = probe(sheet)
    assert (width, height) == (6 * 480, 270)


@needs_ffmpeg
def test_preview_never_writes_over_footage(plan, tmp_path):
    still = tmp_path / "raw" / "still.jpg"
    before = still.read_bytes()
    text = skill.pratinjau_rencana(str(plan), str(still))
    assert text.startswith(f"GAGAL {still} adalah footage di plan")
    assert still.read_bytes() == before


@needs_ffmpeg
def test_siapkan_footage_normalises_every_moment(plan, tmp_path):
    project = tmp_path / "recap"
    assert skill.siapkan_footage(str(plan), str(project)).startswith("GAGAL")
    skill.salin_template(str(project))
    text = skill.siapkan_footage(str(plan), str(project))
    assert text.splitlines()[-1] == f"OK 3 klip montase, video sekitar {skill.durasi_video(3):.1f} dtk."
    footage = project / "public" / "footage"
    for name, seconds in {"hero.mp4": 5.63, "clip-01.mp4": 0.6, "clip-02.mp4": 0.6, "clip-03.mp4": 0.6,
                          "outro.mp4": 4.6}.items():
        width, height, length = probe(footage / name)
        assert (width, height) == (1920, 1080), name
        assert length == pytest.approx(seconds, abs=0.07), name  # the outro source is padded with its last frame
    manifest = json.loads((project / "src" / "clip" / "footage.json").read_text(encoding="utf-8"))
    assert manifest["clips"] == ["footage/clip-01.mp4", "footage/clip-02.mp4", "footage/clip-03.mp4"]
    assert manifest["hero"] == "footage/hero.mp4" and manifest["music"] is None


@needs_ffmpeg
def test_wrapper_reports_plan_problems(tmp_path, monkeypatch):
    monkeypatch.setenv("CLIP_ROOT", str(tmp_path))
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({"hero": {"src": "missing.mov"}, "outro": {"src": "missing.mov"},
                                "clips": [{"src": "missing.mov"}]}), encoding="utf-8")
    text = skill.pratinjau_rencana(str(plan), str(tmp_path / "x.jpg"))
    assert text.startswith("GAGAL hero.mp4: file sumber tidak ada")
