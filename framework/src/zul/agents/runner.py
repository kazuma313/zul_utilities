"""
Engine API: model yang kompatibel dengan OpenAI memanggil tool sebuah agent.

Gunanya:
    Handler untuk adapter ACP. Setiap sesi menyimpan percakapan sebagai
    pesan dict OpenAI. Satu prompt berjalan sebagai rangkaian giliran:
    model menjawab atau meminta tool, tool dijalankan di folder kerja
    sesi, hasilnya dikirim balik, dan seterusnya sampai model selesai.
    Tool yang mengubah file menunggu izin pengguna di editor.

    Model dipanggil lewat `turn(messages, targets, on_text)`, misalnya
    stream_turn dari adapter langchain_openai. Modul ini tidak mengimpor
    library model apa pun, jadi bisa diuji dengan model palsu.

    Engine ini menambahkan tiga tool file ke setiap agent: list_files,
    read_file, dan write_file. Ketiganya hanya bekerja di dalam folder
    kerja sesi.

Cara pakai:
    from functools import partial
    from zul.adapters import acp as acp_adapter
    from zul.adapters import langchain_openai as openai_adapter
    from zul.agents import catalog, tools
    from zul.agents.runner import ApiAgent

    agent = catalog.get("data")
    loaded, problems = tools.load(agent)
    model = openai_adapter.create_chat_model(BASE_URL, API_KEY, MODEL, None)
    turn = partial(openai_adapter.stream_turn, model)
    acp_adapter.serve(ApiAgent(agent, loaded, turn), "zul-data", agent.title, "0.1.0")
"""

from __future__ import annotations

import asyncio
import os
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from zul.agents import catalog, tools
from zul.agents.catalog import Agent

# Giliran model paling banyak dalam satu prompt, supaya model
# yang terus memanggil tool tidak berjalan tanpa akhir.
MAX_STEPS = 20

READ_LIMIT = 100_000

SYSTEM = """{instructions}

Folder kerja sesi ini: {cwd}
Path relatif di tool dihitung dari folder kerja. list_files, read_file, dan \
write_file hanya bekerja di dalam folder kerja. Tool yang mengubah file \
menunggu izin pengguna; jika pengguna menolak, jangan ulangi panggilan yang \
sama. Jawab dalam bahasa yang dipakai pengguna."""

REFUSED = (
    "Pengguna menolak menjalankan tool ini. Jangan memanggilnya lagi dengan "
    "argumen yang sama; tanyakan apa yang pengguna inginkan."
)

Turn = Callable[..., Awaitable[dict[str, Any]]]


# --------------------------------------------------------------------------
# Tool File
# --------------------------------------------------------------------------
#
# Tanpa tool file, model API tidak bisa menulis JSON yang dibaca tool
# lain, misalnya handbook.json untuk dokumen induk. Path dihitung
# dari folder kerja. Path yang keluar dari folder itu ditolak,
# juga lewat symlink, karena path dicek setelah di-resolve.
#


def _inside(path: str) -> Path:
    root = Path.cwd().resolve()
    target = (root / path).resolve()
    if not target.is_relative_to(root):
        raise ValueError(f"{path} berada di luar folder kerja {root}.")
    return target


def list_files(folder: str = ".") -> str:
    """Daftar isi satu folder di dalam folder kerja. Nama folder diakhiri /."""
    entries = sorted(_inside(folder).iterdir(), key=lambda p: (p.is_file(), p.name))
    names = [f"{entry.name}/" if entry.is_dir() else entry.name for entry in entries]
    return "\n".join(names) or "(folder kosong)"


def read_file(path: str) -> str:
    """Isi file teks UTF-8 di dalam folder kerja.

    Isi yang lebih panjang dari 100.000 karakter dipotong.
    """
    text = _inside(path).read_text(encoding="utf-8")
    if len(text) > READ_LIMIT:
        return f"{text[:READ_LIMIT]}\n\n[dipotong: file ini {len(text)} karakter]"
    return text


def write_file(path: str, content: str) -> str:
    """Tulis file teks UTF-8 di dalam folder kerja.

    Folder induknya dibuat jika belum ada, dan file yang sudah ada ditimpa.
    """
    target = _inside(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return f"Tertulis {len(content)} karakter ke {target}."


FILE_TOOLS = [
    tools.Tool("list_files", "read", list_files.__doc__, list_files),
    tools.Tool("read_file", "read", read_file.__doc__, read_file),
    tools.Tool("write_file", "edit", write_file.__doc__, write_file),
]


# --------------------------------------------------------------------------
# Sesi Dan Giliran Model
# --------------------------------------------------------------------------


@dataclass
class _Session:
    cwd: Path
    messages: list[dict[str, Any]]
    allowed: set[str] = field(default_factory=set)
    task: asyncio.Future | None = None


class ApiAgent:
    """Handler ACP: satu model, tool satu agent, dan percakapan per sesi."""

    def __init__(self, agent: Agent, loaded: list[tools.Tool], turn: Turn) -> None:
        self._agent = agent
        self._tools = {tool.name: tool for tool in [*loaded, *FILE_TOOLS]}
        self._turn = turn
        self._sessions: dict[str, _Session] = {}
        # os.chdir berlaku untuk seluruh proses, jadi tool berjalan satu
        # per satu, walaupun editor membuka beberapa sesi sekaligus.
        self._folder = asyncio.Lock()

    async def new_session(self, cwd: str) -> str:
        system = SYSTEM.format(instructions=self._agent.instructions, cwd=cwd)
        session_id = uuid.uuid4().hex
        messages = [{"role": "system", "content": system}]
        self._sessions[session_id] = _Session(Path(cwd), messages)
        return session_id

    async def prompt(self, session_id: str, text: str, editor: Any) -> str:
        """Jalankan prompt sampai model selesai, dibatalkan, atau langkahnya habis."""
        session = self._sessions[session_id]
        session.messages.append({"role": "user", "content": text})
        task = session.task = asyncio.ensure_future(self._work(session, editor))
        try:
            await asyncio.wait({task})
        except asyncio.CancelledError:
            task.cancel()
            raise
        if task.cancelled() or task.exception() is not None:
            _close_open_calls(session.messages)
        if task.cancelled():
            return "cancelled"
        # Galat dari model, misalnya server yang tidak bisa dihubungi,
        # sampai ke editor sebagai galat request beserta pesannya.
        return task.result()

    async def cancel(self, session_id: str) -> None:
        session = self._sessions.get(session_id)
        if session is not None and session.task is not None:
            session.task.cancel()

    async def _work(self, session: _Session, editor: Any) -> str:
        targets = [tool.target for tool in self._tools.values()]
        for _ in range(MAX_STEPS):
            reply = await self._turn(session.messages, targets, editor.say)
            message: dict[str, Any] = {"role": "assistant", "content": reply["content"]}
            calls = reply["tool_calls"]
            if calls:
                message["tool_calls"] = [
                    {"id": call["id"], "name": call["name"], "args": call["args"]}
                    for call in calls
                ]
            session.messages.append(message)
            if not calls:
                return "end_turn"
            for call in calls:
                output = await self._run(session, call, editor)
                session.messages.append(
                    {"role": "tool", "tool_call_id": call["id"], "content": output}
                )
        return "max_turn_requests"

    # ----------------------------------------------------------------------
    # Satu Tool Call
    # ----------------------------------------------------------------------
    #
    # Setiap tool call tampil di editor dengan id baru, karena
    # id dari model bisa terulang di giliran berikutnya.
    #
    # Kesalahan apa pun dari tool dikirim ke model sebagai teks GAGAL, jadi
    # model bisa memperbaiki argumennya atau menjelaskannya ke pengguna.
    #

    async def _run(self, session: _Session, call: dict[str, Any], editor: Any) -> str:
        tool = self._tools.get(call["name"])
        call_id = uuid.uuid4().hex
        kind = tool.kind if tool else "other"
        await editor.tool_started(call_id, call["name"], kind, call["args"])
        failed = True
        if "error" in call:
            output = f"GAGAL: {call['error']}"
        elif tool is None:
            output = f"GAGAL: tool {call['name']!r} tidak ada. Tool yang ada: " + (
                ", ".join(self._tools)
            )
        elif not await self._allowed(session, tool, call_id, call["args"], editor):
            output = REFUSED
        else:
            try:
                output = await self._in_folder(session.cwd, tool, call["args"])
                failed = False
            except Exception as error:
                output = f"GAGAL: {type(error).__name__}: {error}"
        await editor.tool_finished(call_id, output, failed)
        return output

    async def _allowed(
        self,
        session: _Session,
        tool: tools.Tool,
        call_id: str,
        arguments: dict[str, Any],
        editor: Any,
    ) -> bool:
        if not catalog.asks_permission(tool.kind) or tool.name in session.allowed:
            return True
        choice = await editor.ask(call_id, tool.name, tool.kind, arguments)
        if choice == "allow_always":
            session.allowed.add(tool.name)
        return choice != "reject"

    async def _in_folder(
        self, cwd: Path, tool: tools.Tool, arguments: dict[str, Any]
    ) -> str:
        async with self._folder:
            previous = os.getcwd()
            os.chdir(cwd)
            work = asyncio.ensure_future(tools.call(tool, arguments))
            try:
                return await asyncio.shield(work)
            except asyncio.CancelledError:
                # Thread tool tidak bisa dihentikan. Folder kerja baru
                # dikembalikan setelah tool itu benar-benar selesai.
                await asyncio.wait({work})
                raise
            finally:
                os.chdir(previous)


def _close_open_calls(messages: list[dict[str, Any]]) -> None:
    """Jawab tool call yang tertinggal saat prompt dibatalkan.

    Model menolak riwayat yang berisi tool call tanpa jawaban, jadi tanpa
    ini prompt berikutnya di sesi yang sama ikut gagal.
    """
    answered = {m.get("tool_call_id") for m in messages if m["role"] == "tool"}
    last = next((m for m in reversed(messages) if m["role"] == "assistant"), {})
    for call in last.get("tool_calls", []):
        if call["id"] not in answered:
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call["id"],
                    "content": "Dibatalkan pengguna sebelum selesai.",
                }
            )
