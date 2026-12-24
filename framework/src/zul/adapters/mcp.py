"""
Adapter MCP: server, tool, resource, dan prompt, lalu menjalankannya.

Gunanya:
    Satu-satunya file Zul yang mengimpor SDK MCP resmi (paket `mcp`, MIT).
    Fungsi Python biasa didaftarkan apa adanya: nama fungsi menjadi nama
    tool, docstring menjadi deskripsi, dan type hint menjadi skema argumen.
    Exception yang disebut di `failures` sampai ke client sebagai jawaban
    galat: tool menjawab `isError`, resource menjawab galat -32602. Prompt
    yang tidak ada atau kurang argumen wajib juga dijawab -32602.
    Butuh extra mcp: `pip install "zul[mcp]"`.

Cara pakai:
    from zul.adapters import mcp as mcp_adapter

    def sapa(nama: str) -> str:
        \"\"\"Menyapa seseorang.\"\"\"
        if not nama.strip():
            raise ValueError("Tulis nama yang disapa.")
        return f"halo {nama}"

    server = mcp_adapter.create_server("contoh", instructions="Server contoh.")
    mcp_adapter.add_tool(server, sapa, failures=(ValueError,))
    mcp_adapter.run_stdio(server)       # menunggu client lewat stdin/stdout

Di SDK MCP versi 2, kelas FastMCP berganti nama menjadi MCPServer. Versi
SDK dikunci ke `>=2.3,<3` di pyproject.toml.
"""

from __future__ import annotations

import asyncio
import functools
import inspect
from collections.abc import Callable
from typing import Any

from mcp.client import Client
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ResourceNotFoundError, ToolError
from mcp.shared.exceptions import MCPError
from mcp.types import INVALID_PARAMS, ToolAnnotations

# --------------------------------------------------------------------------
# Server
# --------------------------------------------------------------------------


class _CheckedPromptServer(MCPServer):
    """MCPServer yang menjawab prompt yang tidak ada atau kurang argumen dengan -32602.

    SDK mengubah semua kegagalan prompts/get menjadi ValueError, yang lewat
    stdio dikirim dengan kode galat 0 dan traceback di stderr. Spesifikasi MCP
    meminta -32602 (invalid params) untuk nama prompt yang tidak ada dan
    argumen wajib yang belum diisi, jadi keduanya diperiksa di sini sebelum
    SDK merender prompt-nya.
    """

    async def get_prompt(
        self, name: str, arguments: dict[str, Any] | None = None, context: Any = None
    ) -> Any:
        prompts = {prompt.name: prompt for prompt in await self.list_prompts()}
        if name not in prompts:
            known = ", ".join(prompts) or "tidak ada"
            raise MCPError(
                INVALID_PARAMS, f"Prompt '{name}' tidak ada. Pilih: {known}."
            )
        given = arguments or {}
        missing = [
            argument.name
            for argument in prompts[name].arguments or []
            if argument.required and argument.name not in given
        ]
        if missing:
            raise MCPError(
                INVALID_PARAMS,
                f"Argumen wajib prompt '{name}' belum diisi: {', '.join(missing)}.",
            )
        return await super().get_prompt(name, arguments, context)


def create_server(name: str, instructions: str, version: str = "") -> Any:
    """MCP server kosong. Objek yang dikembalikan hanya untuk fungsi di file ini."""
    return _CheckedPromptServer(name, instructions=instructions, version=version)


def add_tool(
    server: Any,
    fn: Callable[..., Any],
    read_only: bool = True,
    failures: tuple[type[Exception], ...] = (),
    name: str | None = None,
) -> None:
    """Daftarkan fungsi sebagai tool; nama, deskripsi, dan argumennya dari fungsinya.

    `name` mengganti nama fungsi sebagai nama tool, misalnya untuk fungsi
    yang namanya diawali garis bawah. Exception yang termasuk `failures`
    dijawab sebagai galat tool (`isError`) dengan pesannya. Exception
    lain tetap dianggap crash oleh SDK, dan pesannya tidak dikirim
    ke client.
    """
    annotations = ToolAnnotations(readOnlyHint=read_only)
    server.add_tool(
        _failing_as(fn, failures, ToolError),
        name=name or fn.__name__,
        description=_summary(fn),
        annotations=annotations,
    )


def add_resource(
    server: Any,
    uri: str,
    fn: Callable[..., str],
    name: str,
    description: str,
    failures: tuple[type[Exception], ...] = (),
) -> None:
    """Daftarkan resource Markdown. URI boleh bertemplate, misalnya zul://docs/{page}.

    Exception yang termasuk `failures` dijawab sebagai resource yang tidak
    ada (galat -32602) dengan pesannya, bukan sebagai isi resource.
    """
    register = server.resource(
        uri, name=name, description=description, mime_type="text/markdown"
    )
    register(_failing_as(fn, failures, ResourceNotFoundError))


def add_prompt(server: Any, fn: Callable[..., str], name: str) -> None:
    """Daftarkan fungsi yang mengembalikan teks sebagai prompt."""
    server.prompt(name=name, description=_summary(fn))(fn)


def run_stdio(server: Any) -> None:
    """Jalankan server lewat stdin dan stdout sampai client menutup koneksi."""
    server.run("stdio")


def _summary(fn: Callable[..., Any]) -> str:
    return (fn.__doc__ or "").strip()


def _failing_as(
    fn: Callable[..., Any],
    failures: tuple[type[Exception], ...],
    error: type[Exception],
) -> Callable[..., Any]:
    """`fn` yang melempar `error` dengan pesan yang sama untuk exception `failures`.

    Signature dan docstring `fn` dipertahankan lewat functools.wraps, jadi
    skema argumen yang dibuat SDK tidak berubah. Fungsi async tetap async,
    supaya SDK menunggu hasilnya.
    """
    if not failures:
        return fn

    if inspect.iscoroutinefunction(fn):

        @functools.wraps(fn)
        async def call_async(*args: Any, **kwargs: Any) -> Any:
            try:
                return await fn(*args, **kwargs)
            except failures as failure:
                raise error(str(failure)) from failure

        return call_async

    @functools.wraps(fn)
    def call(*args: Any, **kwargs: Any) -> Any:
        try:
            return fn(*args, **kwargs)
        except failures as failure:
            raise error(str(failure)) from failure

    return call


# --------------------------------------------------------------------------
# Pemeriksaan Mandiri
# --------------------------------------------------------------------------
#
# Server diuji dengan client MCP asli yang tersambung di proses yang sama,
# tanpa stdin/stdout. Pemeriksaan ini membuktikan semua tool, resource,
# dan prompt terdaftar benar sebelum disambungkan ke code assistant.
#


def self_check(server: Any, tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Nama tool, resource, dan prompt server, ditambah hasil satu panggilan tool."""
    return asyncio.run(_self_check(server, tool, arguments))


async def _self_check(server: Any, tool: str, arguments: dict[str, Any]) -> dict:
    async with Client(server) as client:
        tools = await client.list_tools()
        resources = await client.list_resources()
        templates = await client.list_resource_templates()
        prompts = await client.list_prompts()
        result = await client.call_tool(tool, arguments)
    return {
        "tools": [item.name for item in tools.tools],
        "resources": [str(item.uri) for item in resources.resources]
        + [item.uri_template for item in templates.resource_templates],
        "prompts": [item.name for item in prompts.prompts],
        "sample": "".join(getattr(part, "text", "") for part in result.content),
        "sample_failed": bool(result.is_error),
    }
