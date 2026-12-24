import asyncio
import os
import sys
from pathlib import Path

import pytest

pytest.importorskip("acp")

from acp import PROTOCOL_VERSION, spawn_agent_process  # noqa: E402
from acp.schema import (  # noqa: E402
    AllowedOutcome,
    ClientCapabilities,
    RequestPermissionResponse,
    TextContentBlock,
)

import zul  # noqa: E402

# --------------------------------------------------------------------------
# Agent Dan Editor Untuk Test
# --------------------------------------------------------------------------
#
# Agent gema berjalan sebagai proses sungguhan lewat adapter ACP.
# Ia menulis ke stdout seperti tool yang ceroboh, menampilkan
# satu tool, meminta izin, lalu membalas dengan pilihan
# izin dan teks prompt. Editor di test ini mencatat
# semua update yang masuk dan mengizinkan sekali.
#

GEMA = """
from zul.adapters import acp as acp_adapter

class Gema:
    async def new_session(self, cwd):
        return "sesi-gema"

    async def prompt(self, session_id, text, editor):
        print("tulisan tool yang salah alamat ke stdout")
        await editor.tool_started("t1", "tulis_file", "edit", {"path": "a.txt"})
        choice = await editor.ask("t1", "tulis_file", "edit", {"path": "a.txt"})
        await editor.tool_finished("t1", "selesai", failed=False)
        await editor.say(choice + "|" + text)
        return "end_turn"

    async def cancel(self, session_id):
        pass

acp_adapter.serve(Gema(), name="gema", title="Gema", version="0")
"""

RELAY = """
import sys
from zul.adapters import acp as acp_adapter

server = {"name": "zul-kode", "command": sys.executable, "args": ["-c", "pass"]}
acp_adapter.serve_relay(
    [sys.executable, sys.argv[1]], "INSTRUKSI", [server], "relay", "Relay", "0"
)
"""


class Editor:
    def __init__(self) -> None:
        self.updates: list = []
        self.options: list[list[str]] = []

    async def session_update(self, session_id, update, **_):
        self.updates.append(update)

    async def request_permission(self, session_id, tool_call, options, **_):
        self.options.append([option.option_id for option in options])
        outcome = AllowedOutcome(option_id="allow_once", outcome="selected")
        return RequestPermissionResponse(outcome=outcome)

    def text(self) -> str:
        return "".join(
            update.content.text
            for update in self.updates
            if update.session_update == "agent_message_chunk"
        )


def environment() -> dict[str, str]:
    """Environment proses agent: paket zul yang sedang diuji ada di depan."""
    source = str(Path(zul.__file__).resolve().parents[1])
    paths = [source, os.environ.get("PYTHONPATH", "")]
    return {**os.environ, "PYTHONPATH": os.pathsep.join(p for p in paths if p)}


async def talk(command: list[str], cwd: Path, prompts: list[str]) -> list:
    replies = []
    editor = Editor()
    async with spawn_agent_process(
        editor,
        *command,
        env=environment(),
        cwd=cwd,
        transport_kwargs={"stderr": None},
    ) as (conn, _):
        await conn.initialize(
            protocol_version=PROTOCOL_VERSION,
            client_capabilities=ClientCapabilities(),
        )
        session = await conn.new_session(cwd=str(cwd), mcp_servers=[])
        for text in prompts:
            block = TextContentBlock(text=text)
            reply = await conn.prompt(session_id=session.session_id, prompt=[block])
            replies.append((reply.stop_reason, editor.text()))
            editor.updates.clear()
    return replies, editor


def run(command: list[str], cwd: Path, prompts: list[str]):
    return asyncio.run(asyncio.wait_for(talk(command, cwd, prompts), timeout=60))


@pytest.fixture
def scripts(tmp_path):
    gema = tmp_path / "gema.py"
    gema.write_text(GEMA, encoding="utf-8")
    relay = tmp_path / "relay.py"
    relay.write_text(RELAY, encoding="utf-8")
    return gema, relay


# --------------------------------------------------------------------------
# Test
# --------------------------------------------------------------------------


def test_serve_answers_shows_the_tool_and_asks_permission(scripts, tmp_path):
    gema, _ = scripts

    replies, editor = run([sys.executable, str(gema)], tmp_path, ["halo"])

    assert replies == [("end_turn", "allow_once|halo")]
    assert editor.options == [["allow_once", "allow_always", "reject_once"]]


def test_serve_reports_the_tool_call_before_and_after_it_runs(scripts, tmp_path):
    gema, _ = scripts
    seen = []

    class Watching(Editor):
        async def session_update(self, session_id, update, **_):
            seen.append(update)
            await super().session_update(session_id, update)

    async def talk_watching():
        async with spawn_agent_process(
            Watching(),
            sys.executable,
            str(gema),
            env=environment(),
            cwd=tmp_path,
            transport_kwargs={"stderr": None},
        ) as (conn, _):
            await conn.initialize(protocol_version=PROTOCOL_VERSION)
            session = await conn.new_session(cwd=str(tmp_path), mcp_servers=[])
            block = TextContentBlock(text="x")
            await conn.prompt(session_id=session.session_id, prompt=[block])

    asyncio.run(asyncio.wait_for(talk_watching(), timeout=60))

    kinds = [
        (update.session_update, getattr(update, "status", None)) for update in seen
    ]
    assert kinds == [
        ("tool_call", "pending"),
        ("tool_call_update", "completed"),
        ("agent_message_chunk", None),
    ]
    assert seen[0].raw_input == {"path": "a.txt"}
    assert seen[1].content[0].content.text == "selesai"


def test_relay_adds_the_instructions_to_the_first_prompt_only(scripts, tmp_path):
    gema, relay = scripts
    command = [sys.executable, str(relay), str(gema)]

    replies, editor = run(command, tmp_path, ["halo", "lagi"])

    assert replies == [
        ("end_turn", "allow_once|INSTRUKSI\n\nhalo"),
        ("end_turn", "allow_once|lagi"),
    ]
    # Permintaan izin dari agent tujuan sampai ke editor lewat perantara.
    assert len(editor.options) == 2


def test_zul_acp_serve_relays_to_the_command_after_the_dashes(scripts, tmp_path):
    gema, _ = scripts
    command = [sys.executable, "-m", "zul", "acp", "serve", "kode", "--"]

    replies, _ = run([*command, sys.executable, str(gema)], tmp_path, ["halo"])

    ((stop, text),) = replies
    assert stop == "end_turn"
    assert text.startswith("allow_once|Kamu membantu menulis kode")
    assert "MCP server zul-kode" in text
    assert text.endswith("\n\nhalo")
