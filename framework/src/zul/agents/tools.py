"""
Memuat dan menjalankan tool sebuah agent.

Gunanya:
    Katalog hanya menyimpan nama tool. Modul ini mengimpornya: fungsi Zul
    biasa, atau tool LangChain dari skill pool. Tool yang gagal dimuat
    tidak menghentikan agent. Nama dan alasannya dilaporkan, supaya
    `zul acp check` bisa menunjukkan library yang belum ter-install.

Cara pakai:
    from zul.agents import catalog, tools

    loaded, problems = tools.load(catalog.get("data"))
    tool = loaded[0]
    tool.name, tool.kind, tool.description
    text = await tools.call(tool, {"expression": "2 + 2"})    # selalu teks
    fn = tools.as_function(tool)       # fungsi biasa untuk MCP server
    tools.limit_programs_to_path()     # sebelum tool berjalan di folder proyek
"""

from __future__ import annotations

import asyncio
import importlib
import inspect
import os
import shutil
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from zul.agents.catalog import Agent

# Skill pool hanya ada di checkout repository (framework/agentic),
# karena paket zul yang di-install dari wheel tidak membawanya.
POOL = Path(__file__).resolve().parents[3] / "agentic"


@dataclass(frozen=True)
class Tool:
    """Tool yang sudah dimuat. `target` adalah fungsi biasa atau tool LangChain."""

    name: str
    kind: str
    description: str
    target: Any


def load(agent: Agent) -> tuple[list[Tool], list[str]]:
    """Tool agent yang bisa dimuat, dan satu kalimat untuk setiap tool yang gagal."""
    loaded, problems = [], []
    for spec, kind in agent.tools:
        module_name, attribute = spec.split(":")
        if not module_name.startswith("zul.") and not POOL.is_dir():
            problems.append(
                f"{attribute}: skill pool tidak ada di instalasi ini; "
                "jalankan Zul dari checkout repository-nya"
            )
            continue
        try:
            target = _import(module_name, attribute)
        except ModuleNotFoundError as error:
            problems.append(f"{attribute}: library {error.name} belum ter-install")
            continue
        except Exception as error:
            problems.append(f"{attribute}: {type(error).__name__}: {error}")
            continue
        if target is None:
            problems.append(f"{attribute}: butuh langchain-core (extra llm)")
            continue
        if hasattr(target, "ainvoke"):
            loaded.append(Tool(target.name, kind, target.description, target))
        else:
            loaded.append(Tool(attribute, kind, inspect.getdoc(target) or "", target))
    return loaded, problems


# --------------------------------------------------------------------------
# Mengimpor Tool Dari Skill Pool
# --------------------------------------------------------------------------
#
# Skill di pool memasukkan folder scripts miliknya ke sys.path, lalu
# mengimpor modul dengan nama polos, misalnya spec_normalizer.
# Dua skill bisa punya modul polos dengan nama yang sama.
#
# Karena itu modul polos dari pool yang baru dimuat dilepas dari
# sys.modules setelah setiap tool dimuat, agar skill berikutnya
# memuat miliknya sendiri. Fungsi yang sudah dimuat tetap
# memegang modulnya, jadi tool sebelumnya tidak berubah.
#


def _import(module_name: str, attribute: str) -> Any:
    if not module_name.startswith("zul.") and str(POOL) not in sys.path:
        sys.path.insert(0, str(POOL))
    before = set(sys.modules)
    module = importlib.import_module(module_name)
    for name in set(sys.modules) - before:
        path = getattr(sys.modules[name], "__file__", None)
        if "." not in name and path and Path(path).resolve().is_relative_to(POOL):
            del sys.modules[name]
    return getattr(module, attribute)


# --------------------------------------------------------------------------
# Menjalankan Tool
# --------------------------------------------------------------------------


async def call(tool: Tool, arguments: dict[str, Any]) -> str:
    """Jalankan tool dengan argumen dari model; hasilnya selalu teks.

    Tool LangChain memvalidasi argumennya sendiri. Fungsi biasa dijalankan
    di thread lain, supaya tool yang lambat tidak menahan koneksi editor.
    """
    if hasattr(tool.target, "ainvoke"):
        result = await tool.target.ainvoke(arguments)
    else:
        result = await asyncio.to_thread(tool.target, **arguments)
    return result if isinstance(result, str) else str(result)


def as_function(tool: Tool) -> Callable[..., Any]:
    """Tool sebagai fungsi biasa, dengan nama, docstring, dan argumen tool-nya.

    MCP server membaca skema argumen dari signature fungsi. Untuk tool
    LangChain, argumen yang diisi LangChain sendiri, misalnya config,
    tidak ikut, karena model tidak mengisinya.
    """
    target = tool.target
    if not hasattr(target, "ainvoke"):
        return target
    fn = target.coroutine or target.func
    accepted = set(target.tool_call_schema.model_fields)
    signature = inspect.signature(fn, eval_str=True)
    parameters = [p for p in signature.parameters.values() if p.name in accepted]

    async def run(**arguments: Any) -> str:
        return await call(tool, arguments)

    run.__name__ = tool.name
    run.__doc__ = tool.description
    run.__signature__ = signature.replace(parameters=parameters, return_annotation=str)
    return run


# --------------------------------------------------------------------------
# Program Yang Dijalankan Tool
# --------------------------------------------------------------------------
#
# Tool berjalan di folder proyek yang dibuka di editor.
#
# Di Windows, nama program seperti node atau ffmpeg dicari di
# folder kerja lebih dulu, jadi proyek asing yang berisi
# node.exe bisa menjalankan program miliknya sendiri.
#
# Variabel NoDefaultCurrentDirectoryInExePath menutup pencarian itu untuk
# program yang dijalankan dengan nama saja. shutil.which di Python 3.11
# tetap mencari di folder kerja, sehingga fungsinya juga diganti.
#


def find_program(
    cmd: str, mode: int = os.F_OK | os.X_OK, path: str | None = None
) -> str | None:
    """Seperti shutil.which, tetapi hanya mencari di folder PATH yang absolut.

    Folder kerja dan folder PATH yang relatif dilewati. Nama yang sudah
    berisi folder, misalnya C:/Tools/node.exe, diperiksa apa adanya.
    """
    if os.path.dirname(cmd):
        return cmd if os.path.isfile(cmd) and os.access(cmd, mode) else None
    names = [cmd]
    if os.name == "nt":
        extensions = os.environ.get("PATHEXT", ".COM;.EXE;.BAT;.CMD").split(";")
        extensions = [ext for ext in extensions if ext]
        if not any(cmd.lower().endswith(ext.lower()) for ext in extensions):
            names = [cmd + ext for ext in extensions]
    folders = os.environ.get("PATH", "") if path is None else path
    for folder in folders.split(os.pathsep):
        if not os.path.isabs(folder):
            continue
        for name in names:
            program = os.path.join(folder, name)
            if os.path.isfile(program) and os.access(program, mode):
                return program
    return None


def limit_programs_to_path() -> None:
    """Program yang dijalankan tool di proses ini tidak diambil dari folder kerja."""
    os.environ["NoDefaultCurrentDirectoryInExePath"] = "1"  # noqa: SIM112
    shutil.which = find_program
