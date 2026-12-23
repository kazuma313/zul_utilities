"""Tests for scripts/heic_ke_jpg.py and the konversi_heic wrapper, on six tiny synthetic HEIC files.

The files in tests/data are 64x48 color quadrants (red top left, green top right, blue bottom left,
white bottom right), made with pillow-heif once; the tests themselves only need pi-heif to read them.

    uv run --with pi-heif pytest framework/agentic/utilities/heic_ke_jpg/tests -q -p no:cacheprovider
"""

import os
import shutil
import sys
from pathlib import Path

import pytest

pytest.importorskip("pi_heif")
from PIL import Image  # noqa: E402

SKILL = Path(__file__).resolve().parent.parent
DATA = Path(__file__).resolve().parent / "data"
sys.path.insert(0, str(SKILL / "scripts"))
sys.path.insert(0, str(SKILL.parent.parent))
import heic_ke_jpg as hk  # noqa: E402
from utilities.heic_ke_jpg import heic_ke_jpg_skill as skill  # noqa: E402

RED, BLUE = (220, 30, 30), (30, 50, 220)


def near(pixel, color, tolerance=12):
    return all(abs(a - b) <= tolerance for a, b in zip(pixel, color))


@pytest.fixture
def photos(tmp_path):
    """A copy of the fixtures, with one in a subfolder whose name has a space."""
    folder = tmp_path / "foto"
    (folder / "sub folder").mkdir(parents=True)
    for name in ("plain", "orient6", "alpha", "multi"):
        shutil.copy2(DATA / f"{name}.heic", folder / f"{name}.heic")
    shutil.copy2(DATA / "tenbit.heic", folder / "sub folder" / "TENBIT.HEIC")
    os.utime(folder / "plain.heic", (1_700_000_000, 1_700_000_000))
    return folder


def convert(folder, out=None, **options):
    items, missing = hk.find_inputs([str(folder)], options.pop("recursive", True))
    assert not missing
    lines = []
    counts = hk.convert_all(items, out, emit=lines.append, **options)
    return counts, lines


def test_find_inputs_mirrors_folders_and_reports_missing(photos, tmp_path):
    items, missing = hk.find_inputs([str(photos), str(tmp_path / "tidak-ada")], recursive=True)
    names = sorted(path.name for path, _ in items)
    assert names == ["TENBIT.HEIC", "alpha.heic", "multi.heic", "orient6.heic", "plain.heic"]
    assert missing == [str(tmp_path / "tidak-ada")]
    flat, _ = hk.find_inputs([str(photos)], recursive=False)
    assert len(flat) == 4
    out = hk.target_path(photos / "sub folder" / "TENBIT.HEIC", photos, tmp_path / "jpg", None)
    assert out == tmp_path / "jpg" / "sub folder" / "TENBIT.jpg"
    assert hk.target_path(photos / "multi.heic", photos, None, 2) == photos / "multi_2.jpg"


def test_quality_settings_icc_exif_and_file_date(photos, tmp_path):
    counts, _ = convert(photos, str(tmp_path / "jpg"))
    assert counts == {"dibuat": 5, "dilewati": 0, "gagal": 0, "file_gagal": []}
    jpg = tmp_path / "jpg" / "plain.jpg"
    with Image.open(jpg) as im, Image.open(photos / "plain.heic") as heic:
        assert im.size == (64, 48)
        assert im.info["icc_profile"] == heic.info["icc_profile"]
        exif = im.getexif()
        assert exif[0x0110] == "ZulTestCam"
        assert exif[0x0132] == "2026:06:16 10:20:30"
        assert exif.get(0x0112) == 1
        assert im.layer[0][1:3] == im.layer[1][1:3] == (1, 1)  # 4:4:4, no chroma subsampling
        assert near(im.getpixel((4, 4)), RED)
    assert int(jpg.stat().st_mtime) == 1_700_000_000
    assert not list((tmp_path / "jpg").rglob("*.part"))


def test_rotation_applied_once(photos, tmp_path):
    convert(photos, str(tmp_path / "jpg"))
    with Image.open(tmp_path / "jpg" / "orient6.jpg") as im:
        assert im.size == (48, 64)
        assert im.getexif().get(0x0112) == 1
        assert near(im.getpixel((4, 4)), BLUE)  # orientation 6 turns the blue bottom left to the top left


def test_alpha_ten_bit_and_multi_image(photos, tmp_path):
    convert(photos, str(tmp_path / "jpg"), all_images=True)
    out = tmp_path / "jpg"
    with Image.open(out / "alpha.jpg") as im:
        assert im.mode == "RGB"
        assert near(im.getpixel((40, 0)), (255, 255, 255), 20)  # alpha 0 in the top row becomes white
    with Image.open(out / "sub folder" / "TENBIT.jpg") as im:
        assert im.mode == "RGB" and near(im.getpixel((4, 4)), RED)
    assert (out / "multi_1.jpg").exists() and (out / "multi_2.jpg").exists()
    with Image.open(out / "multi_2.jpg") as im:
        assert near(im.getpixel((4, 4)), (30, 200, 40))  # the second image is mirrored: green on the left


def test_skip_overwrite_and_broken_file(photos, tmp_path):
    out = str(tmp_path / "jpg")
    convert(photos, out)
    counts, lines = convert(photos, out)
    assert counts["dibuat"] == 0 and counts["dilewati"] == 5
    assert all(line.startswith("[ada]") for line in lines)
    counts, _ = convert(photos, out, overwrite=True)
    assert counts["dibuat"] == 5

    shutil.copy2(DATA / "rusak.heic", photos / "rusak.heic")
    counts, lines = convert(photos, str(tmp_path / "baru"))
    assert counts["dibuat"] == 5 and counts["gagal"] == 1
    assert counts["file_gagal"] == [str(photos / "rusak.heic")]
    assert hk.summary(counts) == "Selesai: 5 JPG dibuat, 0 dilewati (sudah ada), 1 gagal."


def test_beside_the_original_when_no_output_folder(photos):
    convert(photos / "plain.heic", recursive=False, verify=True)
    assert (photos / "plain.jpg").exists()
    assert (photos / "plain.heic").exists()


def test_wrapper(photos, tmp_path):
    text = skill.konversi_heic(str(photos), str(tmp_path / "jpg"), rekursif=True)
    assert text.splitlines()[-1] == "Selesai: 5 JPG dibuat, 0 dilewati (sudah ada), 0 gagal."
    assert skill.konversi_heic(str(tmp_path / "kosong"), "").startswith("GAGAL tidak ditemukan")
    (tmp_path / "kosong").mkdir()
    assert "Coba rekursif=True" in skill.konversi_heic(str(tmp_path / "kosong"), "")
    assert skill.konversi_heic(str(photos), "", kualitas=0).startswith("GAGAL kualitas")
    assert skill.konversi_heic(str(photos), "", kualitas="tinggi").startswith("GAGAL kualitas")


def test_wrapper_shortens_long_output(photos, tmp_path, monkeypatch):
    monkeypatch.setattr(skill, "MAX_BARIS", 2)
    text = skill.konversi_heic(str(photos), str(tmp_path / "jpg"), rekursif=True)
    lines = text.splitlines()
    assert lines[2] == "... 3 baris lain tidak ditampilkan"
    assert lines[-1].startswith("Selesai: 5 JPG dibuat")


def test_tool_writes_only_inside_heic_root(photos, tmp_path, monkeypatch):
    if skill.konversi_heic_tool is None:
        pytest.skip("langchain-core is not installed")
    root, outside = tmp_path / "kerja", tmp_path / "lain"
    root.mkdir()
    monkeypatch.setenv("HEIC_ROOT", str(root))
    tool = skill.konversi_heic_tool
    answer = tool.invoke({"path": str(photos), "folder_keluar": str(outside)})
    assert answer.startswith(f"GAGAL {outside} berada di luar")
    # Without folder_keluar the JPGs would land beside the originals, outside the root.
    assert tool.invoke({"path": str(photos)}).startswith(f"GAGAL {photos} berada di luar")
    assert not outside.exists() and not list(photos.rglob("*.jpg"))
    text = tool.invoke({"path": str(photos), "folder_keluar": str(root / "jpg"), "rekursif": True})
    assert text.splitlines()[-1].startswith("Selesai: 5 JPG dibuat")
