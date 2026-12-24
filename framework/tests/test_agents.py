import asyncio
import copy
import inspect
import json
import os
import shutil
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest
from typer.testing import CliRunner

from zul.agents import catalog, runner, tools
from zul.cli import app

ROOT = Path(__file__).resolve().parents[2]
ACP_KINDS = {
    "read",
    "edit",
    "delete",
    "move",
    "search",
    "execute",
    "think",
    "fetch",
    "switch_mode",
    "other",
}

cli = CliRunner()

# --------------------------------------------------------------------------
# Katalog
# --------------------------------------------------------------------------


def test_there_are_six_agents_with_their_own_tools():
    assert catalog.NAMES == ("kode", "dokumen", "data", "media", "belajar", "riset")
    for agent in catalog.AGENTS:
        names = [spec.split(":")[1] for spec, _ in agent.tools]
        assert len(names) == len(set(names)), agent.name
        assert agent.instructions and agent.description
        assert {kind for _, kind in agent.tools} <= ACP_KINDS


def test_every_pool_tool_points_at_a_file_in_the_skill_pool():
    for agent in catalog.AGENTS:
        for spec, _ in agent.tools:
            module = spec.split(":")[0]
            if not module.startswith("zul."):
                path = tools.POOL / Path(*module.split(".")).with_suffix(".py")
                assert path.is_file(), spec


def test_get_lists_the_agent_names_for_a_wrong_name():
    with pytest.raises(KeyError, match="kode, dokumen, data"):
        catalog.get("kamus")


def test_only_tools_that_change_something_ask_permission():
    assert catalog.asks_permission("edit")
    assert catalog.asks_permission("execute")
    assert not catalog.asks_permission("read")
    assert not catalog.asks_permission("fetch")


# --------------------------------------------------------------------------
# Memuat Tool
# --------------------------------------------------------------------------


def test_kode_loads_the_thirteen_tools_of_the_mcp_server():
    loaded, problems = tools.load(catalog.get("kode"))

    assert problems == []
    assert [tool.name for tool in loaded] == [
        "conventions",
        "list_modules",
        "module_guide",
        "read_source",
        "list_docs",
        "read_doc",
        "search_docs",
        "find_examples",
        "list_projects",
        "read_project",
        "check_code",
        "layout_rules",
        "check_layout",
    ]


def test_load_names_missing_libraries_and_tools_without_langchain(
    tmp_path, monkeypatch
):
    (tmp_path / "alat_kosong_uji.py").write_text("alat = None\n", encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    agent = catalog.Agent(
        "uji",
        "Uji",
        "",
        "",
        (
            ("pustaka_yang_tidak_ada:alat", "read"),
            ("alat_kosong_uji:alat", "read"),
            ("zul.assistant.knowledge:conventions", "read"),
        ),
    )

    loaded, problems = tools.load(agent)

    assert [tool.name for tool in loaded] == ["conventions"]
    assert problems == [
        "alat: library pustaka_yang_tidak_ada belum ter-install",
        "alat: butuh langchain-core (extra llm)",
    ]


def test_load_explains_a_missing_skill_pool(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "POOL", tmp_path / "tidak_ada")

    loaded, problems = tools.load(catalog.get("data"))

    assert loaded == []
    assert len(problems) == len(catalog.get("data").tools)
    assert all("skill pool tidak ada" in problem for problem in problems)


def test_skills_with_the_same_module_name_each_load_their_own(tmp_path, monkeypatch):
    # Dua skill dengan modul polos bersama.py di folder masing-masing,
    # seperti spec_normalizer di beberapa skill presentasi di pool.
    for skill, value in (("skill_satu_uji", 1), ("skill_dua_uji", 2)):
        folder = tmp_path / skill
        folder.mkdir()
        (folder / "__init__.py").write_text("", encoding="utf-8")
        (folder / "bersama.py").write_text(f"NILAI = {value}\n", encoding="utf-8")
        (folder / "alat.py").write_text(
            "import sys\nfrom pathlib import Path\n\n"
            "sys.path.insert(0, str(Path(__file__).parent))\n"
            "from bersama import NILAI\n\n\n"
            "def alat():\n    return NILAI\n",
            encoding="utf-8",
        )
    monkeypatch.setattr(tools, "POOL", tmp_path)
    monkeypatch.setattr(sys, "path", list(sys.path))
    agent = catalog.Agent(
        "uji",
        "Uji",
        "",
        "",
        (("skill_satu_uji.alat:alat", "read"), ("skill_dua_uji.alat:alat", "read")),
    )

    loaded, problems = tools.load(agent)

    assert problems == []
    assert [tool.target() for tool in loaded] == [1, 2]


def test_call_runs_plain_functions_and_returns_text():
    def tambah(a: int, b: int) -> int:
        return a + b

    tool = tools.Tool("tambah", "other", "", tambah)

    assert asyncio.run(tools.call(tool, {"a": 2, "b": 3})) == "5"


def test_as_function_drops_arguments_that_langchain_fills_in():
    pytest.importorskip("langchain_core")
    from langchain_core.runnables import RunnableConfig
    from langchain_core.tools import tool as langchain_tool

    def sapa(nama: str, config: RunnableConfig = None) -> str:
        """Sapa seseorang dengan namanya."""
        return f"halo {nama}"

    sapa_tool = langchain_tool(sapa)
    loaded = tools.Tool(sapa_tool.name, "read", sapa_tool.description, sapa_tool)

    fn = tools.as_function(loaded)

    assert list(inspect.signature(fn).parameters) == ["nama"]
    assert fn.__name__ == "sapa"
    assert fn.__doc__.startswith("Sapa seseorang")
    assert asyncio.run(fn(nama="Sari")) == "halo Sari"


# --------------------------------------------------------------------------
# MCP Server Tool Agent
# --------------------------------------------------------------------------


@pytest.fixture
def mcp_adapter():
    pytest.importorskip("mcp")
    from zul.adapters import mcp

    return mcp


def test_tools_server_serves_the_agent_tools(mcp_adapter):
    from zul.commands import acp as acp_commands

    server = acp_commands.tools_server(catalog.get("kode"))
    result = mcp_adapter.self_check(server, "list_docs", {})

    assert len(result["tools"]) == 13
    assert "conventions" in result["tools"]
    assert result["sample_failed"] is False


def test_tools_server_runs_langchain_tools_and_reports_their_errors(
    mcp_adapter, tmp_path, monkeypatch
):
    pytest.importorskip("langchain_core")
    (tmp_path / "alat_langchain_uji.py").write_text(
        "from langchain_core.runnables import RunnableConfig\n"
        "from langchain_core.tools import tool\n\n\n"
        "@tool\n"
        "def bagi(a: int, b: int, config: RunnableConfig = None) -> str:\n"
        '    """Bagi a dengan b."""\n'
        "    return str(a / b)\n",
        encoding="utf-8",
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    agent = catalog.Agent("uji", "Uji", "", "", (("alat_langchain_uji:bagi", "read"),))
    from zul.commands import acp as acp_commands

    server = acp_commands.tools_server(agent)
    good = mcp_adapter.self_check(server, "bagi", {"a": 6, "b": 3})
    bad = mcp_adapter.self_check(server, "bagi", {"a": 1, "b": 0})

    assert good["tools"] == ["bagi"]
    assert (good["sample"], good["sample_failed"]) == ("2.0", False)
    assert bad["sample_failed"] is True
    assert "division by zero" in bad["sample"]


# --------------------------------------------------------------------------
# Program Dari Folder Proyek
# --------------------------------------------------------------------------


@pytest.fixture
def planted(tmp_path, monkeypatch):
    """Program alat di folder proyek, di folder PATH relatif, dan di folder bin."""
    project, bin_folder = tmp_path / "proyek", tmp_path / "bin"
    name = "alat.exe" if os.name == "nt" else "alat"
    for folder in (project, project / "relatif", bin_folder):
        folder.mkdir(parents=True)
        (folder / name).write_text("", encoding="utf-8")
        (folder / name).chmod(0o755)
    monkeypatch.chdir(project)
    monkeypatch.setenv("PATH", os.pathsep.join(["relatif", str(bin_folder)]))
    monkeypatch.setenv("PATHEXT", ".EXE")
    return bin_folder / name


def test_find_program_skips_the_working_folder_and_relative_path_folders(planted):
    found = tools.find_program("alat")

    assert os.path.normcase(found) == os.path.normcase(str(planted))
    assert tools.find_program(str(planted)) == str(planted)
    assert tools.find_program("tidak_ada") is None


def test_limit_programs_to_path_covers_which_and_bare_names(planted, monkeypatch):
    monkeypatch.setattr(shutil, "which", shutil.which)
    monkeypatch.setenv("NoDefaultCurrentDirectoryInExePath", "0")

    tools.limit_programs_to_path()

    assert os.environ["NoDefaultCurrentDirectoryInExePath"] == "1"  # noqa: SIM112
    assert os.path.normcase(shutil.which("alat")) == os.path.normcase(str(planted))


def test_serve_and_tools_limit_programs_and_start_python_with_dash_p(monkeypatch):
    from zul.commands import acp as acp_commands

    events = []
    adapter = SimpleNamespace(
        serve_relay=lambda command, notes, servers, *rest: events.append(
            ("relay", command, servers[0]["args"])
        ),
        create_server=lambda *args: "server",
        add_tool=lambda *args, **kwargs: None,
        run_stdio=lambda server: events.append(("stdio", server)),
    )
    monkeypatch.setattr(acp_commands, "_adapter", lambda name: adapter)
    monkeypatch.setattr(tools, "limit_programs_to_path", lambda: events.append("limit"))

    relay = cli.invoke(app, ["acp", "serve", "kode", "--", "gemini", "--acp"])
    served = cli.invoke(app, ["acp", "tools", "kode"])

    assert (relay.exit_code, served.exit_code) == (0, 0)
    assert events == [
        "limit",
        ("relay", ["gemini", "--acp"], ["-P", "-m", "zul", "acp", "tools", "kode"]),
        "limit",
        ("stdio", "server"),
    ]


# --------------------------------------------------------------------------
# Engine API
# --------------------------------------------------------------------------
#
# Model palsu mengembalikan balasan bernaskah satu
# per giliran dan mencatat pesan yang ia terima.
#
# Editor palsu mencatat apa yang tampil di editor dan
# menjawab permintaan izin sesuai daftar jawabannya.
#

AGENT = catalog.Agent("uji", "Uji", "", "Kamu agent uji.", ())


class Editor:
    def __init__(self, answers=()):
        self.events = []
        self.answers = list(answers)

    async def say(self, text):
        self.events.append(("teks", text))

    async def tool_started(self, call_id, title, kind, arguments):
        self.events.append(("mulai", title))

    async def ask(self, call_id, title, kind, arguments):
        self.events.append(("izin", title))
        return self.answers.pop(0)

    async def tool_finished(self, call_id, output, failed):
        self.events.append(("selesai", output, failed))


def model(*replies):
    seen = []

    async def turn(messages, targets, on_text):
        seen.append(copy.deepcopy(messages))
        reply = replies[len(seen) - 1]
        if reply.get("content"):
            await on_text(reply["content"])
        return {
            "content": reply.get("content", ""),
            "tool_calls": reply.get("tool_calls", []),
        }

    return turn, seen


def call(name, **arguments):
    return {"id": f"c-{name}", "name": name, "args": arguments}


def talk(agent, cwd, prompts, editor):
    async def conversation():
        session = await agent.new_session(str(cwd))
        return [await agent.prompt(session, text, editor) for text in prompts]

    return asyncio.run(conversation())


def tool_answers(messages):
    return [message["content"] for message in messages if message["role"] == "tool"]


def test_a_plain_answer_ends_the_turn_and_the_prompt_names_the_folder(tmp_path):
    turn, seen = model({"content": "Halo."})
    editor = Editor()

    stops = talk(runner.ApiAgent(AGENT, [], turn), tmp_path, ["hai"], editor)

    assert stops == ["end_turn"]
    assert editor.events == [("teks", "Halo.")]
    system = seen[0][0]["content"]
    assert system.startswith("Kamu agent uji.")
    assert str(tmp_path) in system
    assert seen[0][1] == {"role": "user", "content": "hai"}


def test_reading_tools_run_without_asking_inside_the_session_folder(tmp_path):
    def where() -> str:
        return os.getcwd()

    tool = tools.Tool("where", "read", "", where)
    turn, seen = model({"tool_calls": [call("where")]}, {"content": "Selesai."})
    editor = Editor()
    before = os.getcwd()

    stops = talk(runner.ApiAgent(AGENT, [tool], turn), tmp_path, ["di mana?"], editor)

    assert stops == ["end_turn"]
    assert os.getcwd() == before
    (answer,) = tool_answers(seen[1])
    assert Path(answer).resolve() == tmp_path.resolve()
    assert editor.events[0] == ("mulai", "where")
    assert editor.events[1][2] is False
    assert seen[1][2]["tool_calls"] == [{"id": "c-where", "name": "where", "args": {}}]


def test_changing_tools_ask_first_and_allow_always_lasts_the_session(tmp_path):
    saved = []
    tool = tools.Tool("simpan", "edit", "", lambda teks: saved.append(teks) or "ok")
    turn, _ = model(
        {"tool_calls": [call("simpan", teks="a")]},
        {"tool_calls": [call("simpan", teks="b")]},
        {"content": "Tersimpan."},
    )
    editor = Editor(answers=["allow_always"])

    talk(runner.ApiAgent(AGENT, [tool], turn), tmp_path, ["simpan"], editor)

    assert saved == ["a", "b"]
    assert [event for event in editor.events if event[0] == "izin"] == [
        ("izin", "simpan")
    ]


def test_a_refused_tool_does_not_run_and_the_model_is_told(tmp_path):
    ran = []
    tool = tools.Tool("hapus", "delete", "", lambda: ran.append(1))
    turn, seen = model({"tool_calls": [call("hapus")]}, {"content": "Baik."})
    editor = Editor(answers=["reject"])

    talk(runner.ApiAgent(AGENT, [tool], turn), tmp_path, ["hapus"], editor)

    assert ran == []
    assert tool_answers(seen[1]) == [runner.REFUSED]
    assert ("selesai", runner.REFUSED, True) in editor.events


def test_errors_unknown_tools_and_broken_arguments_reach_the_model(tmp_path):
    def rusak() -> str:
        raise ValueError("berkas tidak ada")

    tool = tools.Tool("rusak", "read", "", rusak)
    broken = {"id": "c-x", "name": "rusak", "args": {}, "error": "bukan JSON"}
    turn, seen = model(
        {"tool_calls": [call("rusak"), call("tidak_ada"), broken]},
        {"content": "Maaf."},
    )

    talk(runner.ApiAgent(AGENT, [tool], turn), tmp_path, ["coba"], Editor())

    first, unknown, bad = tool_answers(seen[1])
    assert first == "GAGAL: ValueError: berkas tidak ada"
    assert unknown.startswith("GAGAL: tool 'tidak_ada' tidak ada. Tool yang ada: rusak")
    assert bad == "GAGAL: bukan JSON"


def test_a_model_that_keeps_calling_tools_stops_at_max_steps(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "MAX_STEPS", 3)
    tool = tools.Tool("ping", "read", "", lambda: "pong")
    turn, seen = model(*[{"tool_calls": [call("ping")]}] * 3)

    stops = talk(runner.ApiAgent(AGENT, [tool], turn), tmp_path, ["ulang"], Editor())

    assert stops == ["max_turn_requests"]
    assert len(seen) == 3


def test_cancel_ends_the_prompt_and_answers_the_open_tool_call(tmp_path):
    started, release = threading.Event(), threading.Event()

    def slow() -> str:
        started.set()
        release.wait(10)
        return "selesai"

    tool = tools.Tool("lambat", "read", "", slow)
    turn, _ = model({"tool_calls": [call("lambat")]}, {"content": "Lanjut."})
    agent = runner.ApiAgent(AGENT, [tool], turn)

    async def scenario():
        session = await agent.new_session(str(tmp_path))
        prompt = asyncio.ensure_future(agent.prompt(session, "mulai", Editor()))
        await asyncio.to_thread(started.wait, 10)
        await agent.cancel(session)
        release.set()
        stop = await prompt
        again = await agent.prompt(session, "lagi", Editor())
        return stop, again, agent._sessions[session].messages

    stop, again, messages = asyncio.run(scenario())

    assert (stop, again) == ("cancelled", "end_turn")
    closed = {
        "role": "tool",
        "tool_call_id": "c-lambat",
        "content": "Dibatalkan pengguna sebelum selesai.",
    }
    assert closed in messages


def test_a_model_error_reaches_the_editor_and_the_session_continues(tmp_path):
    turns = []

    async def turn(messages, targets, on_text):
        turns.append(len(messages))
        if len(turns) == 1:
            raise ConnectionError("server model mati")
        return {"content": "ok", "tool_calls": []}

    agent = runner.ApiAgent(AGENT, [], turn)

    async def scenario():
        session = await agent.new_session(str(tmp_path))
        with pytest.raises(ConnectionError, match="server model mati"):
            await agent.prompt(session, "satu", Editor())
        return await agent.prompt(session, "dua", Editor())

    assert asyncio.run(scenario()) == "end_turn"


def test_file_tools_stay_inside_the_working_folder(tmp_path, monkeypatch):
    work = tmp_path / "kerja"
    work.mkdir()
    monkeypatch.chdir(work)

    assert runner.write_file("laporan/isi.json", "{}").startswith("Tertulis 2")
    assert runner.read_file("laporan/isi.json") == "{}"
    assert runner.list_files() == "laporan/"
    for outside in ("../luar.txt", str(tmp_path / "luar.txt")):
        with pytest.raises(ValueError, match="di luar folder kerja"):
            runner.write_file(outside, "x")
    assert not (tmp_path / "luar.txt").exists()


def test_read_file_cuts_long_files(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    size = runner.READ_LIMIT + 5
    (tmp_path / "besar.txt").write_text("a" * size, encoding="utf-8")

    text = runner.read_file("besar.txt")

    assert text.startswith("a" * runner.READ_LIMIT)
    assert text.endswith(f"[dipotong: file ini {size} karakter]")


# --------------------------------------------------------------------------
# Perintah zul acp
# --------------------------------------------------------------------------


def test_acp_list_shows_every_agent():
    result = cli.invoke(app, ["acp", "list"])

    assert result.exit_code == 0
    for agent in catalog.AGENTS:
        assert f"{agent.name}: {agent.description}" in result.output


def test_acp_check_reports_the_ready_tools():
    result = cli.invoke(app, ["acp", "check", "kode"])

    assert result.exit_code == 0
    assert "Agent kode: 13 dari 13 tool siap." in result.output
    assert "ok     check_layout (read, langsung)" in result.output


def test_acp_check_and_serve_refuse_a_wrong_agent_name():
    for command in (["check"], ["serve"], ["tools"], ["config"]):
        result = cli.invoke(app, ["acp", *command, "kamus"])

        assert result.exit_code == 2


def test_acp_serve_without_a_model_explains_both_engines(monkeypatch):
    monkeypatch.delenv("LLM_MODEL", raising=False)
    monkeypatch.delenv("LLM_BASE_URL", raising=False)

    result = cli.invoke(app, ["acp", "serve", "data"])

    assert result.exit_code == 2
    assert "LLM_MODEL dan LLM_BASE_URL" in result.output
    assert "zul acp serve NAMA -- PERINTAH" in result.output


def test_acp_config_prints_zed_agent_servers(tmp_path):
    api = cli.invoke(app, ["acp", "config", "data"])
    relay = cli.invoke(
        app, ["acp", "config", "kode", "--repo", str(tmp_path), "--", "gemini", "--acp"]
    )

    entry = json.loads(api.output)["agent_servers"]["Zul Data"]
    assert entry["command"] == "zul"
    assert entry["args"] == ["acp", "serve", "data"]
    assert set(entry["env"]) == {"LLM_BASE_URL", "LLM_MODEL", "LLM_API_KEY"}
    repo_entry = json.loads(relay.output)["agent_servers"]["Zul Kode"]
    assert repo_entry["command"] == "uv"
    assert repo_entry["args"] == [
        "--directory",
        str(tmp_path.resolve()),
        "run",
        "--no-dev",
        "--extra",
        "acp",
        "--extra",
        "llm",
        "--extra",
        "mcp",
        "zul",
        "acp",
        "serve",
        "kode",
        "--",
        "gemini",
        "--acp",
    ]
    assert "env" not in repo_entry


# --------------------------------------------------------------------------
# Dokumentasi
# --------------------------------------------------------------------------


def test_reference_page_lists_every_agent_and_tool():
    page = (ROOT / "docs" / "referensi" / "acp.md").read_text(encoding="utf-8")

    for agent in catalog.AGENTS:
        assert f"`{agent.name}`" in page
        for spec, _ in agent.tools:
            assert f"`{spec.split(':')[1]}`" in page, spec
