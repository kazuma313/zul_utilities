"""Tests without a model or network for the Clip scripts, the template and clip_skill.py.

The ffmpeg tests make their own footage with ffmpeg's testsrc (a vertical phone-like clip, a
landscape clip and a still image), so no real recording is needed; they are skipped without ffmpeg.

    uv run pytest framework/agentic/skills/clip -q -p no:cacheprovider
"""

import json
import os
import re
import shutil
import statistics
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


def test_music_must_be_an_audio_or_video_file(tmp_path, monkeypatch, capsys):
    # copy_music copies the file as it is, so a plan must not be able to name any other file.
    base = {"hero": {"src": "a.mov"}, "outro": {"src": "a.mov"}, "clips": [{}]}
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({**base, "music": "../.env"}), encoding="utf-8")
    with pytest.raises(pf.PlanError, match=re.escape("plan: music harus file audio atau video, bukan '../.env'")):
        pf.load_plan(plan)
    notes = tmp_path / "catatan.txt"
    notes.write_text("rahasia", encoding="utf-8")
    with pytest.raises(pf.PlanError, match="music harus file audio atau video"):
        pf.copy_music(tmp_path / "proyek", str(notes))
    assert not (tmp_path / "proyek").exists()
    song = tmp_path / "Lagu.MP3"
    song.write_bytes(b"")
    assert pf.copy_music(tmp_path / "proyek", str(song)) == "music/Lagu.MP3"
    plan.write_text(json.dumps({**base, "music": "lagu.m4a"}), encoding="utf-8")
    assert pf.load_plan(plan)["music"] == "lagu.m4a"
    quick = ["--project", str(tmp_path / "cepat"), "--hero", "a.mov", "--outro", "a.mov", "--clips", "a.mov"]
    monkeypatch.setattr(sys, "argv", ["prepare_footage.py", *quick, "--music", str(notes)])
    with pytest.raises(SystemExit):
        pf.main()
    assert "--music harus file audio atau video" in capsys.readouterr().err
    assert not (tmp_path / "cepat").exists()


def filter_numbers(vf: str) -> dict[str, float]:
    return {key: float(value) for key, value in re.findall(r"(rr|gg|bb|gamma)=([\d.]+)", vf)}


def test_match_filter_moves_each_moment_part_way_to_one_target():
    warm = pf.match_filter([(200, 150, 100)] * 2000 + [(120, 90, 60)] * 2000)
    assert warm.startswith("format=gbrp,")  # colorlevels turns 10-bit HLG black without it
    gains = filter_numbers(warm)
    assert gains["rr"] < gains["gg"] < gains["bb"] == 1.0  # red is pulled down, nothing is boosted
    assert filter_numbers(pf.match_filter([(128, 128, 128)] * 4000))["rr"] == 1.0  # no cast, no change
    night = filter_numbers(pf.match_filter([(62, 62, 62)] * 4000))  # median 0.18 after levels: night
    day = filter_numbers(pf.match_filter([(200, 200, 200)] * 4000))
    assert 1.0 < night["gamma"] < 1.25  # brighter; full strength would reach the 1.3 limit
    assert day["gamma"] < 1.0
    looks = pf.measure([(200, 100, 50)] * 500)
    assert looks["warm"] == pytest.approx(150 / 255) and looks["sat"] == pytest.approx(0.75, abs=1e-4)
    chain = pf.crop_filter(grade="unified", match="MATCH")
    assert chain.index("MATCH") < chain.index("selectivecolor")  # normalise first, then the shared look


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


def test_salin_template_refuses_a_folder_with_files(tmp_path, monkeypatch):
    monkeypatch.setenv("CLIP_ROOT", str(tmp_path))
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
    assert skill.salin_template(str(outside)).startswith(f"GAGAL {outside} berada di luar")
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
def test_a_mirrored_phone_video_is_turned_back(tmp_path):
    colours = [f"color={c}:size=160x90:rate=30" for c in ("red", "blue", "lime", "white")]
    inputs = [arg for source in colours for arg in ("-f", "lavfi", "-i", source)]
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *inputs, "-filter_complex",
                    "[0][1]hstack[t];[2][3]hstack[b];[t][b]vstack,format=yuv420p", "-t", "1",
                    str(tmp_path / "base.mp4")], check=True)

    def tag(name: str, *options: str) -> Path:
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *options, "-i",
                        str(tmp_path / "base.mp4"), "-c", "copy", str(tmp_path / name)], check=True)
        return tmp_path / name

    def corners(path: Path, flip: bool) -> list[str]:
        px = pf.sample(path, 0.0, 0.5, pf.framing(flip=flip), count=1)
        return ["".join(c for c, v in zip("RGB", px[y * 96 + x]) if v > 128) for x, y in ((3, 3), (92, 3), (3, 50), (92, 50))]

    plain = tag("plain.mp4", "-display_rotation", "270")  # what an ordinary player shows
    mirror = tag("mirror.mp4", "-display_rotation", "270", "-display_hflip")  # matrix 0 1 / 1 0
    assert not pf.mirrored(plain) and pf.mirrored(mirror) and not pf.mirrored(tmp_path / "base.mp4")
    assert corners(mirror, flip=False) != corners(plain, flip=False)  # ffmpeg applies the mirror too
    assert corners(mirror, flip=pf.mirrored(mirror)) == corners(plain, flip=False)


@needs_ffmpeg
def test_unified_grade_evens_out_colour_and_keeps_hlg_visible(tmp_path):
    def make(name: str, vf: str, *options: str) -> None:
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                        "testsrc2=size=360x640:rate=30", "-t", "2", "-vf", vf, *options, str(tmp_path / name)],
                       check=True)

    make("warm.mp4", "colorchannelmixer=rr=1:gg=0.82:bb=0.55,format=yuv420p")
    make("cool.mp4", "colorchannelmixer=rr=0.6:gg=0.85:bb=1,format=yuv420p")
    make("hlg.mov", "format=yuv420p10le", "-c:v", "libx264", "-color_primaries", "bt2020",
         "-color_trc", "arib-std-b67", "-colorspace", "bt2020nc")  # like 10-bit HLG iPhone video

    def graded(grade: str) -> list[dict[str, float]]:
        plan = {"grade": grade, "hero": {"src": "warm.mp4"}, "outro": {"src": "cool.mp4"},
                "clips": [{"src": "warm.mp4", "start": 1}, {"src": "cool.mp4", "start": 1}, {"src": "hlg.mov"}]}
        jobs = pf.plan_jobs(plan, tmp_path)
        return [pf.measure(pf.sample(j["src"], j["start"], 1.0, pf.final_filter(j, False))) for j in jobs]

    none, unified = graded("none"), graded("unified")
    for key in ("warm", "tint"):
        assert statistics.pstdev(r[key] for r in unified) < 0.5 * statistics.pstdev(r[key] for r in none)
    assert unified[3]["mid"] > 0.3  # the HLG clip; without format=gbrp first it measured 0.014


@needs_ffmpeg
def test_wrapper_reports_plan_problems(tmp_path, monkeypatch):
    monkeypatch.setenv("CLIP_ROOT", str(tmp_path))
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({"hero": {"src": "missing.mov"}, "outro": {"src": "missing.mov"},
                                "clips": [{"src": "missing.mov"}]}), encoding="utf-8")
    text = skill.pratinjau_rencana(str(plan), str(tmp_path / "x.jpg"))
    assert text.startswith("GAGAL hero.mp4: file sumber tidak ada")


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
    assert skill._ffmpeg_missing() == "GAGAL ffmpeg dan ffprobe tidak ada di PATH. Install ffmpeg lebih dulu."
    assert pf.find_program("ffmpeg") is None
    with pytest.raises(RuntimeError, match="ffmpeg tidak ada di PATH"):
        pf.program("ffmpeg")


def test_ffprobe_runs_by_its_full_path(bin_folder, monkeypatch):
    ffprobe = install(bin_folder, "ffprobe")
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, stdout="2.5\n", stderr="")

    monkeypatch.setattr(pf.subprocess, "run", run)

    assert pf.duration(Path("klip.mp4")) == 2.5
    assert os.path.normcase(calls[0][0]) == os.path.normcase(str(ffprobe))
