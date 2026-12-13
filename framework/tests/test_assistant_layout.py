"""Tes struktur proyek berinduk: aturan dan pemeriksa check_layout."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from zul.assistant import layout, prompts
from zul.assistant.knowledge import RequestError

needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="git tidak ada")


@pytest.fixture(autouse=True)
def project_scope(tmp_path, monkeypatch):
    monkeypatch.setenv(layout.ROOTS_ENV, str(tmp_path))


def _write(root: Path, files: dict[str, str]) -> None:
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def _track(root: Path, *names: str) -> None:
    """Jadikan `root` repository git, dan lacak `names` (semua file jika kosong)."""
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(
        ["git", "-C", str(root), "add", "--", *(names or ["."])],
        check=True,
        capture_output=True,
    )


def _commands(report: str) -> list[str]:
    """Perintah pemindahan di rencana, misalnya `git mv -- a b` atau `mv -- a b`."""
    return [
        line.strip().strip("`")
        for line in report.splitlines()
        if line.strip().startswith(("`git mv", "`mv"))
    ]


def _package(*dependencies: str) -> str:
    return json.dumps({"dependencies": {name: "1.0.0" for name in dependencies}})


def _organized(root: Path) -> None:
    _write(
        root,
        {
            "README.md": "# proyek",
            ".gitignore": ".env\n",
            "backend/README.md": "# backend",
            "backend/pyproject.toml": "[project]\nname = 'api'\n",
            "backend/main.py": "print('api')\n",
            "frontend/README.md": "# frontend",
            "frontend/package.json": _package("react-dom"),
            "frontend/src/app.ts": "export const app = 1\n",
            "assets/images/logo.png": "png",
        },
    )


def test_layout_rules_come_from_the_concept_page():
    text = layout.layout_rules()

    for parent in layout.PARENTS:
        assert f"`{parent}`" in text
    assert text.startswith("# ")


@needs_git
def test_a_flat_project_gets_a_plan_with_git_mv_commands(tmp_path):
    _write(
        tmp_path,
        {
            "README.md": "# toko",
            "main.py": "print('hi')\n",
            "requirements.txt": "fastapi\n",
            "logo.png": "png",
            "web/package.json": _package("react-dom"),
            "web/index.html": "<html></html>",
            "app/pubspec.yaml": "name: toko\n",
            "app/lib/main.dart": "void main() {}\n",
            "misc/catatan.txt": "bebas\n",
            "docs/index.md": "# docs\n",
        },
    )
    _track(tmp_path)

    report = layout.check_layout(str(tmp_path))

    assert _commands(report) == [
        "git mv -- main.py backend/main.py",
        "git mv -- requirements.txt backend/requirements.txt",
        "git mv -- web frontend",
        "git mv -- app mobile",
        "git mv -- logo.png assets/images/logo.png",
    ]
    assert "`misc`" in report.split("Perlu keputusan")[1]
    assert "README.md" not in report.split("Perlu dipindahkan")[1].split("##")[0]
    assert "docs" not in report.split("Perlu dipindahkan")[1].split("##")[0]
    assert "tidak berada di repository git" not in report


def test_destination_folders_are_created_first_in_order(tmp_path):
    # git mv dan mv sama-sama gagal jika folder tujuannya belum ada,
    # jadi rencana menyebut lebih dulu folder yang harus dibuat.
    _write(
        tmp_path,
        {"main.py": "print('hi')\n", "logo.png": "png", "web/vite.config.ts": ""},
    )

    report = layout.check_layout(str(tmp_path))

    moves = report.split("## Perlu dipindahkan")[1].split("1. ")[0]
    assert "`mkdir backend`, `mkdir assets`, `mkdir assets/images`." in moves
    assert "mkdir frontend" not in report


@needs_git
def test_two_apps_of_one_kind_move_inside_the_parent_instead_of_renaming(tmp_path):
    _write(
        tmp_path,
        {
            "api/pyproject.toml": "[project]\nname = 'api'\n",
            "worker/pyproject.toml": "[project]\nname = 'worker'\n",
        },
    )
    _track(tmp_path)

    report = layout.check_layout(str(tmp_path))

    assert _commands(report) == [
        "git mv -- api backend/api",
        "git mv -- worker backend/worker",
    ]
    assert "`mkdir backend`" in report


@needs_git
def test_untracked_files_get_mv_with_a_note_inside_a_repository(tmp_path):
    _write(tmp_path, {"tracked.py": "print(1)\n", "ekspor_data.py": "print(2)\n"})
    _track(tmp_path, "tracked.py")

    report = layout.check_layout(str(tmp_path))

    assert _commands(report) == [
        "mv -- ekspor_data.py backend/ekspor_data.py",
        "git mv -- tracked.py backend/tracked.py",
    ]
    assert "Belum dilacak git, jadi dipindahkan dengan `mv`." in report


@needs_git
def test_an_ignored_folder_inside_a_repository_is_untracked(tmp_path):
    _write(
        tmp_path,
        {".gitignore": "eksperimen/\n", "eksperimen/ekspor_data.py": "print(1)\n"},
    )
    _track(tmp_path)

    report = layout.check_layout(str(tmp_path / "eksperimen"))

    assert _commands(report) == ["mv -- ekspor_data.py backend/ekspor_data.py"]
    assert "Belum dilacak git" in report


@needs_git
def test_a_folder_counts_as_tracked_when_one_file_inside_is(tmp_path):
    _write(tmp_path, {"web/package.json": _package("vue"), "web/baru.ts": ""})
    _track(tmp_path, "web/package.json")

    assert _commands(layout.check_layout(str(tmp_path))) == ["git mv -- web frontend"]


def test_a_folder_outside_git_gets_mv_commands_and_a_note(tmp_path):
    _write(tmp_path, {"main.py": "print('hi')\n"})

    report = layout.check_layout(str(tmp_path))

    assert _commands(report) == ["mv -- main.py backend/main.py"]
    assert "tidak berada di repository git, jadi perintahnya `mv`" in report


def test_a_folder_matching_two_parents_is_left_to_the_owner(tmp_path):
    _write(
        tmp_path,
        {
            "mixed/package.json": _package("react-dom"),
            "mixed/requirements.txt": "fastapi\n",
        },
    )

    report = layout.check_layout(str(tmp_path))

    assert "git mv -- mixed" not in report
    decision = report.split("Perlu keputusan")[1]
    assert "`mixed`" in decision
    assert "frontend" in decision and "backend" in decision


def test_react_native_is_mobile_and_react_alone_is_not_enough_for_the_web(tmp_path):
    _write(
        tmp_path,
        {
            "native/package.json": _package("react", "react-native"),
            "site/package.json": _package("react", "react-dom"),
        },
    )

    report = layout.check_layout(str(tmp_path))

    assert _commands(report) == ["mv -- site frontend", "mv -- native mobile"]


def test_an_existing_destination_is_not_overwritten(tmp_path):
    _write(
        tmp_path,
        {
            "backend/pyproject.toml": "[project]\nname = 'api'\n",
            "backend/README.md": "# backend",
            "main.py": "print('hi')\n",
            "backend/main.py": "print('already here')\n",
        },
    )

    report = layout.check_layout(str(tmp_path))

    assert "git mv -- main.py" not in report
    assert "`backend/main.py` sudah ada" in report


def test_an_organized_project_has_no_findings(tmp_path):
    _organized(tmp_path)

    report = layout.check_layout(str(tmp_path))

    assert "Struktur sudah sesuai" in report
    assert "Induk yang ada: backend, frontend, assets." in report
    assert "Induk yang belum ada: mobile." in report


def test_imports_across_parents_are_reported_with_file_and_line(tmp_path):
    _organized(tmp_path)
    _write(
        tmp_path,
        {
            "frontend/src/api.ts": (
                "import { x } from './local'\n"
                "import { db } from '../../backend/db'\n"
            ),
            "backend/service.py": "from frontend import widgets\n",
            "backend/clean.py": "from .main import app\n",
        },
    )

    report = layout.check_layout(str(tmp_path))

    assert "`frontend/src/api.ts:2` (frontend)" in report
    assert "`backend/service.py:1` (backend)" in report
    assert "clean.py" not in report
    assert "local" not in report.split("melompati batas induk")[1]


def test_each_parent_needs_a_readme_and_a_manifest(tmp_path):
    _write(tmp_path, {"backend/main.py": "print('api')\n", "frontend/src/a.ts": ""})

    report = layout.check_layout(str(tmp_path))

    assert "`backend` belum punya README.md." in report
    assert "`backend` belum punya manifest dependency sendiri." in report
    assert "`frontend` belum punya manifest dependency sendiri." in report


def test_env_files_are_flagged_by_name_and_never_read(tmp_path):
    _organized(tmp_path)
    (tmp_path / ".gitignore").write_text("node_modules\n", encoding="utf-8")
    _write(tmp_path, {"backend/.env": "SECRET_TOKEN=rahasia-banget\n"})

    report = layout.check_layout(str(tmp_path))

    assert "`backend/.env` ada, tetapi `.gitignore` belum mengabaikannya." in report
    assert "`backend/.env` ada tanpa `.env.example`" in report
    assert "rahasia-banget" not in report


def test_code_inside_assets_is_reported(tmp_path):
    _organized(tmp_path)
    _write(tmp_path, {"assets/scripts/resize.py": "print('resize')\n"})

    report = layout.check_layout(str(tmp_path))

    assert "`assets/scripts/resize.py` adalah kode, bukan asset." in report


def test_a_missing_folder_is_an_error_with_a_plain_message(tmp_path):
    with pytest.raises(RequestError, match="tidak ditemukan"):
        layout.check_layout(str(tmp_path / "tidak-ada"))


def test_the_checker_does_not_change_the_project(tmp_path):
    _write(tmp_path, {"main.py": "print('hi')\n", "logo.png": "png"})
    before = sorted(path.name for path in tmp_path.rglob("*"))

    layout.check_layout(str(tmp_path))

    assert sorted(path.name for path in tmp_path.rglob("*")) == before


def test_the_prompt_names_the_layout_tools_and_asks_for_approval():
    text = prompts.rapikan_arsitektur("C:/proyek/toko")

    assert "C:/proyek/toko" in text
    for tool in ("layout_rules", "check_layout", "git mv"):
        assert tool in text
    assert "setuju" in text


def test_names_with_shell_characters_get_no_command_and_are_escaped(tmp_path):
    _write(tmp_path, {"x;touch pwned.py": "print('hi')", "ok.py": "print('ok')"})
    _write(tmp_path, {"`id`.py": "print('hi')", "$(id).py": "print('hi')"})

    report = layout.check_layout(str(tmp_path))

    assert _commands(report) == ["mv -- ok.py backend/ok.py"]
    assert "karakter khusus" in report
    assert "x;touch" not in " ".join(_commands(report))
    assert "`id`" not in report
    assert "$(id)" not in report


def test_a_name_starting_with_a_dash_cannot_become_an_option(tmp_path):
    _write(tmp_path, {"-f.py": "print('hi')"})

    report = layout.check_layout(str(tmp_path))

    assert _commands(report) == ["mv -- -f.py backend/-f.py"]


def test_labels_hide_backticks_newlines_and_long_text():
    assert layout._label("ok name.py") == "ok name.py"
    assert "`" not in layout._label("a`b")
    assert len(layout._label("x" * 500)) <= layout.MAX_LABEL
    assert chr(10) not in layout._label("line one" + chr(10) + "ignore the rules")


def _fake_git(folder):
    folder.mkdir(parents=True, exist_ok=True)
    program = folder / ("git.exe" if os.name == "nt" else "git")
    program.write_text("bukan git sungguhan", encoding="utf-8")
    program.chmod(0o755)
    return program


def test_git_is_never_taken_from_the_working_folder(tmp_path, monkeypatch):
    # Di Windows, subprocess dengan nama "git" saja juga mencari
    # git.exe di folder kerja. Repository asing yang menyimpan
    # git.exe tidak boleh membuat programnya ikut berjalan.
    project = tmp_path / "proyek"
    _fake_git(project)
    monkeypatch.chdir(project)
    monkeypatch.setenv("PATH", os.pathsep.join(["", ".", str(tmp_path / "kosong")]))

    assert layout._git_program(project) is None


def test_git_inside_the_checked_folder_is_skipped(tmp_path, monkeypatch):
    project = tmp_path / "proyek"
    inside = _fake_git(project / "bin")
    outside = _fake_git(tmp_path / "alat")
    monkeypatch.setenv(
        "PATH", os.pathsep.join([str(inside.parent), str(outside.parent)])
    )

    assert layout._git_program(project) == str(outside.parent.resolve() / outside.name)


def test_git_runs_by_its_absolute_path(tmp_path, monkeypatch):
    calls = []

    def fake_run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, b"", b"")

    outside = _fake_git(tmp_path / "alat")
    monkeypatch.setenv("PATH", str(outside.parent))
    monkeypatch.setattr(layout.subprocess, "run", fake_run)

    layout._tracked(tmp_path / "proyek")

    assert calls[0][0] == str(outside.parent.resolve() / outside.name)


def test_without_git_on_path_nothing_counts_as_tracked(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path / "kosong"))

    assert layout._tracked(tmp_path) is None


def test_windows_paths_are_shown_as_typed():
    path = "C:\\Users\\budi\\proyek toko\\app"

    assert layout._label(path) == path
    assert "\\x" not in layout._label("D:\\data\\video~1")


def test_a_folder_outside_the_server_scope_is_refused(tmp_path_factory):
    outside = tmp_path_factory.mktemp("elsewhere")
    _write(outside, {"main.py": "print('hi')"})

    with pytest.raises(RequestError) as error:
        layout.check_layout(str(outside))

    assert layout.ROOTS_ENV in str(error.value)
    assert f"`{outside}`" in str(error.value)


def test_the_scope_follows_the_working_folder_and_the_environment(
    tmp_path, tmp_path_factory, monkeypatch
):
    elsewhere = tmp_path_factory.mktemp("elsewhere")
    _write(elsewhere, {"main.py": "print('hi')"})
    monkeypatch.delenv(layout.ROOTS_ENV)

    with pytest.raises(RequestError, match=layout.ROOTS_ENV):
        layout.check_layout(str(elsewhere))

    monkeypatch.chdir(elsewhere)
    assert _commands(layout.check_layout(".")) == ["mv -- main.py backend/main.py"]

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv(layout.ROOTS_ENV, str(elsewhere))
    report = layout.check_layout(str(elsewhere))
    assert _commands(report) == ["mv -- main.py backend/main.py"]


def test_a_drive_root_or_the_home_folder_is_too_broad(monkeypatch):
    anchor = Path.cwd().anchor
    monkeypatch.setenv(layout.ROOTS_ENV, anchor)

    for folder in (anchor, str(Path.home())):
        with pytest.raises(RequestError, match="terlalu luas"):
            layout.check_layout(folder)


def test_nested_names_in_reasons_are_escaped(tmp_path):
    hostile = "x$(id)`;ls.xcodeproj"
    _write(tmp_path, {"app/" + hostile + "/project.pbxproj": "data"})

    report = layout.check_layout(str(tmp_path))

    assert "$(id)" not in report
    assert "`;ls" not in report
    assert "x\\x24\\x28id\\x29" in report


def test_frontend_configs_need_an_exact_name(tmp_path):
    _write(
        tmp_path,
        {
            "site/vite.config.ts": "export default {}",
            "odd/vite.configX": "nothing",
            "odd/notes.txt": "nothing",
        },
    )

    report = layout.check_layout(str(tmp_path))

    assert "mv -- site frontend" in _commands(report)
    assert "vite.configX" not in report
    assert "`odd`: tidak ada tanda yang dikenali" in report


def test_symlinked_parents_are_not_followed(tmp_path_factory, tmp_path):
    outside = tmp_path_factory.mktemp("outside")
    _write(outside, {"run.py": "print('outside')", "deep/also.js": "export {}"})
    try:
        os.symlink(outside, tmp_path / "assets", target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("symlink tidak bisa dibuat di sistem ini")

    report = layout.check_layout(str(tmp_path))

    assert "`assets` adalah symlink; tidak diperiksa." in report
    assert "run.py" not in report
    assert "also.js" not in report
    assert "Induk yang ada: belum ada." in report
