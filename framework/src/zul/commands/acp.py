"""
Perintah `zul acp`: enam agent Zul untuk editor lewat Agent Client Protocol.

Gunanya:
    Editor seperti Zed menjalankan `zul acp serve AGENT` sebagai agent.
    Engine-nya model API yang kompatibel dengan OpenAI, misalnya Ollama,
    atau code assistant yang bisa ACP. Untuk code assistant, Zul
    meneruskan percakapan dan memberi tool agent itu lewat MCP
    server `zul acp tools AGENT`.

    Butuh extra acp, ditambah llm untuk model API dan skill pool, dan mcp
    untuk code assistant: `pip install "zul[acp,llm,mcp]"`.

Cara pakai:
    zul acp list                              # enam agent dan tool-nya
    zul acp check dokumen                     # muat tool, laporkan yang gagal
    zul acp serve data                        # model dari LLM_BASE_URL, LLM_MODEL
    zul acp serve kode -- claude-agent-acp    # lewat code assistant
    zul acp config data --repo .              # config agent_servers untuk Zed
"""

import contextlib
import importlib
import json
import os
import sys
from functools import partial
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from types import ModuleType

import typer

from zul.agents import catalog, runner, tools

app = typer.Typer(no_args_is_help=True, help="Agent Zul untuk editor lewat ACP")

INSTALL_HINT = (
    "Agent ACP butuh extra acp, llm, dan mcp:\n"
    '  pip install "zul[acp,llm,mcp] @ '
    'git+https://github.com/kazuma313/zul_utilities.git"'
)
# Di checkout repository, skill pool ikut terbaca dari framework/agentic.
REPO_RUN = ["run", "--no-dev", "--extra", "acp", "--extra", "llm", "--extra", "mcp"]

RELAY_NOTE = (
    "{instructions}\n\nTool Zul untuk pekerjaan ini ada di MCP server zul-{name}. "
    "Untuk membaca dan menulis file, pakai tool milikmu sendiri."
)


def _agent(name: str) -> catalog.Agent:
    try:
        return catalog.get(name)
    except KeyError as error:
        typer.echo(error.args[0], err=True)
        raise typer.Exit(2) from error


def _adapter(name: str) -> ModuleType:
    try:
        return importlib.import_module(f"zul.adapters.{name}")
    except ModuleNotFoundError as error:
        typer.echo(f"{INSTALL_HINT}\n({error})", err=True)
        raise typer.Exit(1) from error


def _version() -> str:
    try:
        return version("zul")
    except PackageNotFoundError:
        return ""


def _load(agent: catalog.Agent) -> list[tools.Tool]:
    """Tool agent untuk serve dan tools; tool yang gagal dilaporkan ke stderr."""
    # Modul skill yang mencetak saat diimpor tidak boleh
    # mengotori stdout, karena stdout dipakai protokol.
    with contextlib.redirect_stdout(sys.stderr):
        loaded, problems = tools.load(agent)
    for problem in problems:
        typer.echo(f"Tool dilewati: {problem}", err=True)
    return loaded


# --------------------------------------------------------------------------
# Melihat Agent
# --------------------------------------------------------------------------


@app.command("list")
def list_agents():
    """Tampilkan enam agent, gunanya, dan nama tool-nya."""
    for agent in catalog.AGENTS:
        names = ", ".join(spec.split(":")[1] for spec, _ in agent.tools)
        typer.echo(f"{agent.name}: {agent.description}\n  Tool: {names}\n")


@app.command()
def check(name: str = typer.Argument(..., help="Nama agent, misalnya dokumen")):
    """Muat tool sebuah agent dan laporkan yang gagal, tanpa editor."""
    agent = _agent(name)
    loaded, problems = tools.load(agent)
    typer.echo(f"Agent {agent.name}: {len(loaded)} dari {len(agent.tools)} tool siap.")
    for tool in loaded:
        when = "minta izin" if catalog.asks_permission(tool.kind) else "langsung"
        typer.echo(f"  ok     {tool.name} ({tool.kind}, {when})")
    for problem in problems:
        typer.echo(f"  GAGAL  {problem}")
    if problems:
        raise typer.Exit(1)


# --------------------------------------------------------------------------
# Menjalankan Agent
# --------------------------------------------------------------------------
#
# serve dan tools dijalankan oleh editor atau code assistant, dan stdout
# keduanya dipakai protokol. Pesan untuk manusia ditulis ke stderr.
# Perintah code assistant ditulis setelah --, supaya opsinya,
# misalnya gemini --acp, tidak dibaca sebagai opsi zul.
#


@app.command()
def serve(
    name: str = typer.Argument(..., help="Nama agent, misalnya data"),
    assistant: list[str] = typer.Argument(
        None, help="Perintah code assistant ACP, ditulis setelah --"
    ),
    model: str = typer.Option(
        None, "--model", envvar="LLM_MODEL", help="Nama model untuk engine API"
    ),
    base_url: str = typer.Option(
        None,
        "--base-url",
        envvar="LLM_BASE_URL",
        help="Alamat API yang kompatibel dengan OpenAI, misalnya Ollama",
    ),
    temperature: float = typer.Option(
        None,
        "--temperature",
        envvar="LLM_TEMPERATURE",
        help="Kosong berarti nilai bawaan model",
    ),
):
    """Jalankan agent ACP lewat stdin/stdout (dipanggil oleh editor).

    API key engine API dibaca dari LLM_API_KEY.
    """
    agent = _agent(name)
    if not assistant and not (model and base_url):
        typer.echo(
            "Engine API butuh --model dan --base-url, atau LLM_MODEL dan "
            "LLM_BASE_URL.\nUntuk code assistant: zul acp serve NAMA -- PERINTAH",
            err=True,
        )
        raise typer.Exit(2)
    acp_adapter = _adapter("acp")
    tools.limit_programs_to_path()
    if assistant:
        # Code assistant menjalankan server tool di folder proyek. Opsi
        # -P membuat Python tidak mengimpor modul dari folder itu.
        tools_server = {
            "name": f"zul-{agent.name}",
            "command": sys.executable,
            "args": ["-P", "-m", "zul", "acp", "tools", agent.name],
        }
        instructions = RELAY_NOTE.format(
            instructions=agent.instructions, name=agent.name
        )
        acp_adapter.serve_relay(
            assistant,
            instructions,
            [tools_server],
            f"zul-{agent.name}",
            agent.title,
            _version(),
        )
        return
    openai_adapter = _adapter("langchain_openai")
    api_key = os.environ.get("LLM_API_KEY", "")
    chat = openai_adapter.create_chat_model(base_url, api_key, model, temperature)
    turn = partial(openai_adapter.stream_turn, chat)
    handler = runner.ApiAgent(agent, _load(agent), turn)
    acp_adapter.serve(handler, f"zul-{agent.name}", agent.title, _version())


def tools_server(agent: catalog.Agent) -> object:
    """MCP server berisi tool agent.

    Galat dari tool sampai ke code assistant beserta pesannya.
    """
    mcp_adapter = _adapter("mcp")
    server = mcp_adapter.create_server(
        f"zul-{agent.name}", agent.instructions, _version()
    )
    for tool in _load(agent):
        mcp_adapter.add_tool(
            server,
            tools.as_function(tool),
            read_only=not catalog.asks_permission(tool.kind),
            failures=(Exception,),
            name=tool.name,
        )
    return server


@app.command("tools")
def serve_tools(name: str = typer.Argument(..., help="Nama agent, misalnya riset")):
    """Jalankan MCP server berisi tool satu agent (dipanggil oleh code assistant)."""
    server = tools_server(_agent(name))
    tools.limit_programs_to_path()
    _adapter("mcp").run_stdio(server)


# --------------------------------------------------------------------------
# Config Zed
# --------------------------------------------------------------------------


@app.command()
def config(
    name: str = typer.Argument(..., help="Nama agent, misalnya dokumen"),
    assistant: list[str] = typer.Argument(
        None, help="Perintah code assistant ACP, ditulis setelah --"
    ),
    repo: Path = typer.Option(
        None, "--repo", help="Jalankan agent lewat uv dari checkout repo Zul ini"
    ),
):
    """Cetak config agent_servers untuk settings.json Zed."""
    agent = _agent(name)
    args = ["acp", "serve", agent.name, *(["--", *assistant] if assistant else [])]
    command = "zul"
    if repo is not None:
        command = "uv"
        args = [
            "--directory",
            str(repo.expanduser().resolve()),
            *REPO_RUN,
            "zul",
            *args,
        ]
    entry = {"type": "custom", "command": command, "args": args}
    if not assistant:
        entry["env"] = {
            "LLM_BASE_URL": "http://localhost:11434/v1",
            "LLM_MODEL": "NAMA_MODEL",
            "LLM_API_KEY": "",
        }
    typer.echo(json.dumps({"agent_servers": {agent.title: entry}}, indent=2))
