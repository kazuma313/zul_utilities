"""
MCP server Zul: kode, dokumentasi, dan aturan gaya Zul untuk code assistant.

Gunanya:
    Code assistant seperti Claude Code, Cursor, atau VS Code tersambung ke
    server ini lewat MCP, lalu bisa membaca daftar modul, cara pakai setiap
    fungsi, source code, contoh dari dokumentasi, dan aturan gaya Zul. Hasilnya,
    assistant memakai fungsi Zul yang sudah ada dan menulis kode baru dengan
    cara yang sama. Server dibangun lewat zul.adapters.mcp. Butuh extra mcp:
    `pip install "zul[mcp]"`.

Cara pakai:
    zul mcp serve          # dijalankan oleh code assistant, lewat stdin/stdout
    zul mcp check          # periksa server tanpa code assistant

    from zul.assistant.server import build_server
    server = build_server()

Isinya: 13 tool baca-saja (lihat TOOLS), 5 resource Markdown, dan 7 prompt.
Permintaan yang tidak bisa dijawab (knowledge.RequestError) sampai ke client
sebagai jawaban galat, bukan sebagai hasil biasa: tool menjawab `isError`,
dan resource yang tidak ada menjawab galat -32602.
"""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

from zul.adapters import mcp as mcp_adapter

from . import knowledge, layout, prompts

INSTRUCTIONS = """\
Server ini menjelaskan paket Python Zul: wrapper berbagai library (OpenCV,
RF-DETR, LangChain, Docling, pymilvus, redisvl, ragas, dan lainnya) menjadi
fungsi kecil yang bisa dirangkai, dengan dokumentasi berbahasa Indonesia.

Untuk memakai Zul di proyek: search_docs, lalu find_examples, lalu
module_guide untuk setiap modul yang dipakai.
Untuk menulis kode di dalam Zul: conventions, list_modules, read_source
modul yang mirip, lalu check_code untuk setiap file baru.
Untuk evaluasi retrieval dan RAG dengan ragas: prompt evaluasi_retrieval, atau
read_doc panduan/mengevaluasi-retrieval lalu module_guide zul.evaluation.
Untuk aplikasi lengkap, misalnya analitik CCTV: list_projects, lalu
read_project untuk boilerplate yang paling mirip, dan tiru strukturnya.
Untuk merapikan proyek menjadi induk backend, frontend, mobile, dan assets:
prompt rapikan_arsitektur, atau layout_rules lalu check_layout. Tool ini hanya
menyusun rencana; pindahkan file setelah pemilik proyek setuju.
Untuk memasang Zul: prompt pasang_zul. Tanyakan dulu apa yang pengguna
butuhkan, lalu pasang hanya extra untuk jawabannya.
Untuk menulis laporan atau report hasil kerja: prompt buat_laporan. Hasilnya
satu file report.html dengan jawaban di atas dan detail di bawah.
Untuk dokumen induk atau handbook yang menjelaskan cara sebuah sistem bekerja:
prompt buat_dokumen_induk. Hasilnya halaman HTML bernomor dengan index.html
yang bisa dicari."""

TOOLS = [
    knowledge.list_modules,
    knowledge.module_guide,
    knowledge.read_source,
    knowledge.list_docs,
    knowledge.read_doc,
    knowledge.search_docs,
    knowledge.find_examples,
    knowledge.list_projects,
    knowledge.read_project,
    knowledge.conventions,
    knowledge.check_code,
    layout.layout_rules,
    layout.check_layout,
]

# --------------------------------------------------------------------------
# Resource
# --------------------------------------------------------------------------
#
# Resource berisi teks yang sama dengan tool di atas, untuk client
# yang lebih suka melampirkan konteks lewat resource, misalnya
# menyebut @zul:zul://conventions di prompt Claude Code.
#


def _doc_resource(section: str, page: str) -> str:
    return knowledge.read_doc(f"{section}/{page}")


def _source_resource(module: str) -> str:
    return knowledge.read_source(module)


def _modules_resource() -> str:
    return knowledge.list_modules()


RESOURCES = [
    ("zul://conventions", knowledge.conventions, "conventions", "Aturan gaya Zul."),
    ("zul://modules", _modules_resource, "modules", "Daftar semua modul Zul."),
    ("zul://layout", layout.layout_rules, "layout", "Aturan struktur proyek berinduk."),
    (
        "zul://docs/{section}/{page}",
        _doc_resource,
        "docs",
        "Satu halaman dokumentasi, misalnya zul://docs/panduan/mengukur-durasi.",
    ),
    (
        "zul://source/{module}",
        _source_resource,
        "source",
        "Source code satu modul, misalnya zul://source/zul.computer_vision.zones.",
    ),
]

PROMPTS = [
    prompts.tulis_modul_zul,
    prompts.pakai_zul,
    prompts.evaluasi_retrieval,
    prompts.rapikan_arsitektur,
    prompts.pasang_zul,
    prompts.buat_laporan,
    prompts.buat_dokumen_induk,
]


def _version() -> str:
    try:
        return version("zul")
    except PackageNotFoundError:
        return ""


FAILURES = (knowledge.RequestError,)


def build_server():
    """MCP server Zul dengan semua tool, resource, dan prompt sudah terdaftar."""
    server = mcp_adapter.create_server("zul", INSTRUCTIONS, _version())
    for tool in TOOLS:
        mcp_adapter.add_tool(server, tool, failures=FAILURES)
    for uri, fn, name, description in RESOURCES:
        mcp_adapter.add_resource(server, uri, fn, name, description, FAILURES)
    for prompt in PROMPTS:
        mcp_adapter.add_prompt(server, prompt, prompt.__name__)
    return server


def serve() -> None:
    """Jalankan MCP server Zul lewat stdin dan stdout."""
    mcp_adapter.run_stdio(build_server())


def check() -> dict:
    """Uji server dengan client MCP di proses yang sama; kembalikan ringkasannya."""
    return mcp_adapter.self_check(
        build_server(), "search_docs", {"query": "garis penghitung", "limit": 1}
    )
