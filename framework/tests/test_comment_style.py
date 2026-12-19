"""Test perintah pemeriksa komentar anak tangga di zul.assistant.comment_style."""

from zul.assistant.comment_style import check_source, main

CLEAN = '"""Modul contoh."""\n\nVALUE = 1\n'
CLIMBING = (
    "# Baris pertama paragraf ini pendek.\n"
    "# Baris kedua paragraf ini jauh lebih panjang, jadi tepi kanannya naik.\n"
    "VALUE = 1\n"
)


def test_the_climbing_paragraph_is_a_real_finding():
    assert len(check_source(CLIMBING)) == 1


def test_a_missing_path_fails_and_is_named(tmp_path, capsys):
    missing = tmp_path / "tidak-ada"

    assert main([str(missing)]) == 2

    output = capsys.readouterr().out
    assert f"{missing}: path ini tidak ada" in output
    assert "Semua paragraf" not in output


def test_one_missing_path_fails_even_when_the_other_passes(tmp_path, capsys):
    clean = tmp_path / "bersih.py"
    clean.write_text(CLEAN, encoding="utf-8")

    assert main([str(clean), str(tmp_path / "salah-ketik")]) == 2
    assert "salah-ketik: path ini tidak ada" in capsys.readouterr().out


def test_a_folder_without_python_files_fails(tmp_path, capsys):
    (tmp_path / "catatan.txt").write_text("bukan kode", encoding="utf-8")

    assert main([str(tmp_path)]) == 2
    assert "tidak ada yang diperiksa" in capsys.readouterr().out


def test_a_clean_run_says_how_many_files_were_checked(tmp_path, capsys):
    for name in ("a.py", "b.py"):
        (tmp_path / name).write_text(CLEAN, encoding="utf-8")

    assert main([str(tmp_path)]) == 0
    assert "2 file diperiksa. Semua paragraf" in capsys.readouterr().out


def test_a_climbing_paragraph_fails(tmp_path, capsys):
    (tmp_path / "naik.py").write_text(CLIMBING, encoding="utf-8")

    assert main([str(tmp_path)]) == 1
    assert "1 paragraf komentar belum berbentuk anak tangga" in capsys.readouterr().out
