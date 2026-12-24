"""
Adapter ACP: agent Zul untuk editor, dan perantara ke agent ACP lain.

Gunanya:
    Satu-satunya file Zul yang mengimpor SDK Agent Client Protocol (paket
    `agent-client-protocol`, Apache-2.0). ACP adalah protokol antara editor,
    misalnya Zed, dan agent yang berjalan sebagai proses terpisah lewat
    stdin dan stdout. Ada dua cara menjalankan agent di sini:

    - `serve` menjalankan agent yang dikerjakan Zul sendiri. Prompt dari
      editor diubah menjadi teks biasa untuk `handler.prompt`, dan handler
      membalas lewat `Editor`: teks jawaban, status tool, dan izin.
    - `serve_relay` meneruskan percakapan ke agent ACP lain, misalnya code
      assistant, setelah memberinya MCP server dan instruksi dari Zul.

    Butuh extra acp: `pip install "zul[acp]"`.

Cara pakai:
    from zul.adapters import acp as acp_adapter

    class Gema:
        async def new_session(self, cwd: str) -> str:
            return "sesi-1"

        async def prompt(self, session_id: str, text: str, editor) -> str:
            await editor.say(f"Kamu menulis: {text}")
            return "end_turn"          # atau "cancelled", "max_turn_requests"

        async def cancel(self, session_id: str) -> None:
            pass

    acp_adapter.serve(Gema(), name="gema", title="Gema", version="0.1.0")
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import sys
import threading
from contextlib import AsyncExitStack
from typing import Any, BinaryIO

from acp import PROTOCOL_VERSION, run_agent, spawn_agent_process
from acp.schema import (
    AgentCapabilities,
    AgentMessageChunk,
    ClientCapabilities,
    ContentToolCallContent,
    Implementation,
    InitializeResponse,
    McpServerStdio,
    NewSessionResponse,
    PermissionOption,
    PromptCapabilities,
    PromptResponse,
    TextContentBlock,
    ToolCallProgress,
    ToolCallStart,
    ToolCallUpdate,
)

# --------------------------------------------------------------------------
# Kemampuan Dan Pilihan Izin
# --------------------------------------------------------------------------
#
# Prompt boleh membawa isi file yang disebut pengguna di editor. Gambar dan
# audio tidak diterima, karena tool Zul hanya membaca teks. Pilihan izin
# sama untuk setiap tool, dan izin "selalu" berlaku selama satu sesi.
#

_CAPABILITIES = AgentCapabilities(
    prompt_capabilities=PromptCapabilities(embedded_context=True)
)

_OPTIONS = [
    PermissionOption(option_id="allow_once", name="Izinkan sekali", kind="allow_once"),
    PermissionOption(
        option_id="allow_always", name="Izinkan selama sesi ini", kind="allow_always"
    ),
    PermissionOption(option_id="reject_once", name="Tolak", kind="reject_once"),
]

# Satu pesan JSON dari code assistant bisa jauh lebih besar dari batas
# baris bawaan asyncio (64 KiB), misalnya saat ia mengirim isi file.
# Batas ini sama dengan batas yang dipakai SDK untuk stdin agent.
_LINE_LIMIT = 50 * 1024 * 1024


def _response(info: Implementation) -> InitializeResponse:
    return InitializeResponse(
        protocol_version=PROTOCOL_VERSION,
        agent_capabilities=_CAPABILITIES,
        agent_info=info,
    )


# --------------------------------------------------------------------------
# Jalur Protokol Di Stdin Dan Stdout
# --------------------------------------------------------------------------
#
# Editor dan agent bertukar pesan JSON lewat stdin dan stdout, satu pesan
# per baris. Tool yang memanggil print(), atau program anak yang menulis
# ke stdout, merusak pesan itu. Karena itu protokol memakai salinan
# pribadi kedua descriptor, lalu fd 0 diarahkan ke null device dan
# fd 1 ke stderr. Program anak di Windows mewarisi handle standar
# Win32, bukan fd, jadi kedua handle itu ikut diarahkan ulang.
#
# _Wire memenuhi protokol Transport milik SDK: send, receive, dan close.
#


class _Wire:
    """Pesan protokol lewat salinan pribadi stdin dan stdout."""

    def __init__(self, reading: BinaryIO, writing: BinaryIO) -> None:
        self._writing = writing
        self._lines: asyncio.Queue[bytes] = asyncio.Queue()
        loop = asyncio.get_running_loop()

        def feed() -> None:
            for line in iter(reading.readline, b""):
                loop.call_soon_threadsafe(self._lines.put_nowait, line)
            loop.call_soon_threadsafe(self._lines.put_nowait, b"")

        # Thread daemon, supaya proses tetap
        # bisa selesai saat masih membaca.
        threading.Thread(target=feed, daemon=True).start()

    async def send(self, message: dict[str, Any]) -> None:
        line = json.dumps(message, separators=(",", ":")) + "\n"
        self._writing.write(line.encode("utf-8"))
        self._writing.flush()

    async def receive(self) -> dict[str, Any] | None:
        while line := await self._lines.get():
            try:
                message = json.loads(line)
            except ValueError:
                continue
            if isinstance(message, dict):
                return message
        return None

    async def close(self) -> None:
        return None


def _claim_stdio() -> _Wire:
    reading = os.fdopen(os.dup(0), "rb")
    writing = os.fdopen(os.dup(1), "wb")
    null = os.open(os.devnull, os.O_RDONLY)
    os.dup2(null, 0)
    os.close(null)
    os.dup2(2, 1)
    if sys.platform == "win32":
        import ctypes
        import msvcrt

        for fd, slot in ((0, -10), (1, -11)):
            ctypes.windll.kernel32.SetStdHandle(slot, msvcrt.get_osfhandle(fd))
    return _Wire(reading, writing)


async def _run(agent: Any) -> None:
    await run_agent(agent, input_stream=_claim_stdio())


# --------------------------------------------------------------------------
# Agent Yang Dikerjakan Zul
# --------------------------------------------------------------------------
#
# Handler adalah objek biasa dengan tiga method async: new_session, prompt,
# dan cancel. Ia tidak pernah melihat objek SDK. Semua balasan handler ke
# editor lewat Editor, yang mengubah tipe Python menjadi pesan ACP.
#


class Editor:
    """Jalur balasan handler ke editor untuk satu sesi.

    Adapter membuat objek ini untuk setiap prompt. Handler hanya memanggil
    method-nya dengan teks, id tool call, dan dict argumen tool.
    """

    def __init__(self, conn: Any, session_id: str) -> None:
        self._conn = conn
        self._session_id = session_id

    async def say(self, text: str) -> None:
        """Tambahkan potongan teks ke jawaban agent yang sedang tampil."""
        await self._send(AgentMessageChunk(content=TextContentBlock(text=text)))

    async def tool_started(
        self, call_id: str, title: str, kind: str, arguments: dict[str, Any]
    ) -> None:
        """Tampilkan tool yang akan dijalankan. `kind` adalah jenis tool ACP."""
        await self._send(
            ToolCallStart(
                tool_call_id=call_id,
                title=title,
                kind=kind,
                status="pending",
                raw_input=arguments,
            )
        )

    async def ask(
        self, call_id: str, title: str, kind: str, arguments: dict[str, Any]
    ) -> str:
        """Minta izin menjalankan tool: "allow_once", "allow_always", atau "reject"."""
        response = await self._conn.request_permission(
            session_id=self._session_id,
            tool_call=ToolCallUpdate(
                tool_call_id=call_id,
                title=title,
                kind=kind,
                status="pending",
                raw_input=arguments,
            ),
            options=_OPTIONS,
        )
        choice = getattr(response.outcome, "option_id", "")
        return choice if choice in ("allow_once", "allow_always") else "reject"

    async def tool_finished(self, call_id: str, output: str, failed: bool) -> None:
        """Tutup tool di editor dengan hasilnya, berhasil atau gagal."""
        content = ContentToolCallContent(content=TextContentBlock(text=output))
        await self._send(
            ToolCallProgress(
                tool_call_id=call_id,
                status="failed" if failed else "completed",
                content=[content],
            )
        )

    async def _send(self, update: Any) -> None:
        await self._conn.session_update(session_id=self._session_id, update=update)


class _ZulAgent:
    """Sisi agent ACP yang meneruskan setiap request ke handler Zul."""

    def __init__(self, handler: Any, info: Implementation) -> None:
        self._handler = handler
        self._info = info
        self._conn: Any = None

    def on_connect(self, conn: Any) -> None:
        self._conn = conn

    async def initialize(self, protocol_version: int, **_: Any) -> InitializeResponse:
        return _response(self._info)

    async def new_session(self, cwd: str, **_: Any) -> NewSessionResponse:
        return NewSessionResponse(session_id=await self._handler.new_session(cwd))

    async def prompt(
        self, session_id: str, prompt: list[Any], **_: Any
    ) -> PromptResponse:
        editor = Editor(self._conn, session_id)
        stop = await self._handler.prompt(session_id, _as_text(prompt), editor)
        return PromptResponse(stop_reason=stop)

    async def cancel(self, session_id: str, **_: Any) -> None:
        await self._handler.cancel(session_id)


def serve(handler: Any, name: str, title: str, version: str) -> None:
    """Jalankan handler sebagai agent ACP lewat stdin dan stdout sampai editor selesai.

    Selama agent berjalan, print() dan output program anak masuk ke stderr,
    dan stdin terbaca kosong, supaya pesan protokol tidak rusak.
    """
    info = Implementation(name=name, title=title, version=version)
    asyncio.run(_run(_ZulAgent(handler, info)))


def _as_text(blocks: list[Any]) -> str:
    """Isi prompt sebagai teks: teks biasa, tautan file, dan isi file yang ikut."""
    parts = []
    for block in blocks:
        if block.type == "text":
            parts.append(block.text)
        elif block.type == "resource_link":
            parts.append(f"[{block.name}]({block.uri})")
        elif block.type == "resource" and hasattr(block.resource, "text"):
            parts.append(f"Isi {block.resource.uri}:\n{block.resource.text}")
    return "\n\n".join(parts)


# --------------------------------------------------------------------------
# Perantara Ke Agent ACP Lain
# --------------------------------------------------------------------------
#
# Setiap sesi dari editor menjalankan satu proses agent tujuan di folder
# kerja sesi itu. Id sesinya dipakai apa adanya, sehingga update dan
# izin dari agent tujuan bisa diteruskan ke editor tanpa diubah.
#
# Environment proses diwariskan lengkap, karena code assistant butuh API key
# miliknya sendiri, sedangkan SDK hanya mewariskan PATH dan sejenisnya.
#


class _Relay:
    """Agent ACP yang meneruskan setiap sesi ke proses agent ACP lain."""

    def __init__(
        self,
        command: list[str],
        instructions: str,
        mcp_servers: list[dict[str, Any]],
        info: Implementation,
    ) -> None:
        self._command = command
        self._instructions = instructions
        self._mcp_servers = [
            McpServerStdio(
                name=server["name"],
                command=server["command"],
                args=server["args"],
                env=[],
            )
            for server in mcp_servers
        ]
        self._info = info
        self._agents: dict[str, Any] = {}
        self._waiting: set[str] = set()
        self.editor: Any = None
        self.processes = AsyncExitStack()

    def on_connect(self, conn: Any) -> None:
        self.editor = conn

    async def initialize(self, protocol_version: int, **_: Any) -> InitializeResponse:
        return _response(self._info)

    async def new_session(self, cwd: str, **_: Any) -> NewSessionResponse:
        program = shutil.which(self._command[0])
        if program is None:
            raise FileNotFoundError(f"Perintah {self._command[0]!r} tidak ada di PATH.")
        agent, _ = await self.processes.enter_async_context(
            spawn_agent_process(
                _Forward(self),
                program,
                *self._command[1:],
                env=dict(os.environ),
                cwd=cwd,
                transport_kwargs={"stderr": None, "limit": _LINE_LIMIT},
            )
        )
        await agent.initialize(
            protocol_version=PROTOCOL_VERSION,
            client_capabilities=ClientCapabilities(),
            client_info=self._info,
        )
        session = await agent.new_session(cwd=cwd, mcp_servers=self._mcp_servers)
        self._agents[session.session_id] = agent
        self._waiting.add(session.session_id)
        return NewSessionResponse(session_id=session.session_id)

    async def prompt(self, session_id: str, prompt: list[Any], **_: Any) -> Any:
        blocks = list(prompt)
        if session_id in self._waiting:
            self._waiting.discard(session_id)
            blocks.insert(0, TextContentBlock(text=self._instructions))
        return await self._agents[session_id].prompt(
            session_id=session_id, prompt=blocks
        )

    async def cancel(self, session_id: str, **_: Any) -> None:
        await self._agents[session_id].cancel(session_id=session_id)


class _Forward:
    """Sisi client perantara: update dan permintaan izin diteruskan ke editor."""

    def __init__(self, relay: _Relay) -> None:
        self._relay = relay

    async def session_update(self, session_id: str, update: Any, **_: Any) -> None:
        await self._relay.editor.session_update(session_id=session_id, update=update)

    async def request_permission(
        self, session_id: str, tool_call: Any, options: list[Any], **_: Any
    ) -> Any:
        return await self._relay.editor.request_permission(
            session_id=session_id, tool_call=tool_call, options=options
        )


def serve_relay(
    command: list[str],
    instructions: str,
    mcp_servers: list[dict[str, Any]],
    name: str,
    title: str,
    version: str,
) -> None:
    """Jalankan perantara ACP: setiap sesi dari editor diteruskan ke `command`.

    `command` adalah perintah agent ACP tujuan, misalnya
    ["gemini", "--acp"]. Proses itu dijalankan sekali per sesi
    di folder kerja sesi, dengan seluruh environment proses ini.
    `instructions` dikirim sebagai blok teks pertama di prompt pertama
    setiap sesi, dan `mcp_servers` (dict berisi name, command, dan args)
    diberikan ke agent tujuan saat sesi dibuat.
    """
    info = Implementation(name=name, title=title, version=version)
    relay = _Relay(command, instructions, mcp_servers, info)
    asyncio.run(_run_relay(relay))


async def _run_relay(relay: _Relay) -> None:
    try:
        await _run(relay)
    finally:
        await relay.processes.aclose()
