"""
Enam agent Zul: nama, instruksi, dan tool masing-masing.

Gunanya:
    Setiap agent hanya mendapat tool untuk pekerjaannya, supaya model tidak
    memilih dari puluhan tool sekaligus. Tool ditulis sebagai pasangan
    "modul:atribut" dan jenis tool ACP. Tool `zul.assistant` ikut
    ter-install bersama Zul. Tool lain berasal dari skill pool di
    framework/agentic, yang hanya ada di checkout repository Zul.

    Jenis tool menentukan izin. Tool yang mengubah file atau menjalankan
    program baru berjalan setelah pengguna mengizinkannya di editor. Tool
    yang hanya membaca atau mengambil data langsung berjalan.

Cara pakai:
    from zul.agents import catalog

    agent = catalog.get("dokumen")          # KeyError untuk nama lain
    agent.instructions
    [spec for spec, kind in agent.tools]    # "modul:atribut"
    catalog.asks_permission("edit")         # True
    catalog.NAMES                           # ("kode", "dokumen", ...)
"""

from __future__ import annotations

from dataclasses import dataclass

# Jenis tool ACP yang mengubah sesuatu di komputer pengguna.
CHANGING_KINDS = frozenset({"edit", "delete", "move", "execute"})


@dataclass(frozen=True)
class Agent:
    """Satu agent: nama untuk perintah, judul untuk editor, dan tool-nya."""

    name: str
    title: str
    description: str
    instructions: str
    tools: tuple[tuple[str, str], ...]


def asks_permission(kind: str) -> bool:
    """Benar jika tool berjenis ini harus diizinkan pengguna sebelum berjalan."""
    return kind in CHANGING_KINDS


# --------------------------------------------------------------------------
# Enam Agent
# --------------------------------------------------------------------------
#
# Tool yang butuh aplikasi chat agentic (folder app/, upload, dan
# MinIO) tidak dimasukkan, karena tidak bisa dimuat di luar
# aplikasi itu: web_search, view_image, analyze_data,
# generate_chart, read_xlsx, create_xlsx, read_docx,
# create_docx, dan dispatch_research_subagents.
#

_KNOWLEDGE = "zul.assistant.knowledge"
_LAPORAN = "utilities.laporan_html.laporan_html_skill"
_INDUK = "utilities.dokumen_induk.dokumen_induk_skill"
_INFOGRAFIS = "skills.infografis_satu_lembar.infografis_satu_lembar_skill"
_HARGA = "utilities.market_price.market_price_skill"

AGENTS = (
    Agent(
        name="kode",
        title="Zul Kode",
        description="Membaca modul, dokumentasi, dan aturan gaya Zul, "
        "lalu memeriksa kode dan struktur proyek.",
        instructions=(
            "Kamu membantu menulis kode yang memakai Zul atau kode di dalam Zul. "
            "Sebelum menulis kode, panggil conventions dan list_modules, lalu "
            "baca modul yang mirip dengan read_source. Pakai fungsi Zul yang "
            "sudah ada sebelum menulis fungsi baru. Periksa setiap file Python "
            "baru dengan check_code. check_layout hanya menyusun rencana; jangan "
            "memindahkan file sebelum pemilik proyek setuju."
        ),
        tools=(
            (f"{_KNOWLEDGE}:conventions", "read"),
            (f"{_KNOWLEDGE}:list_modules", "read"),
            (f"{_KNOWLEDGE}:module_guide", "read"),
            (f"{_KNOWLEDGE}:read_source", "read"),
            (f"{_KNOWLEDGE}:list_docs", "read"),
            (f"{_KNOWLEDGE}:read_doc", "read"),
            (f"{_KNOWLEDGE}:search_docs", "search"),
            (f"{_KNOWLEDGE}:find_examples", "search"),
            (f"{_KNOWLEDGE}:list_projects", "read"),
            (f"{_KNOWLEDGE}:read_project", "read"),
            (f"{_KNOWLEDGE}:check_code", "read"),
            ("zul.assistant.layout:layout_rules", "read"),
            ("zul.assistant.layout:check_layout", "read"),
        ),
    ),
    Agent(
        name="dokumen",
        title="Zul Dokumen",
        description="Menyusun laporan HTML, dokumen induk, infografis satu "
        "lembar, dan presentasi PPTX.",
        instructions=(
            "Kamu menyusun dokumen hasil kerja. Untuk laporan, dokumen induk, "
            "dan infografis, tulis JSON-nya dulu, panggil tool periksa sampai "
            "tidak ada baris GAGAL, baru panggil tool buat. Tulis hanya fakta "
            "dari pengguna atau dari file yang kamu baca. Jangan mengarang angka."
        ),
        tools=(
            (f"{_LAPORAN}:periksa_laporan_tool", "read"),
            (f"{_LAPORAN}:buat_laporan_tool", "edit"),
            (f"{_INDUK}:periksa_dokumen_induk_tool", "read"),
            (f"{_INDUK}:buat_dokumen_induk_tool", "edit"),
            (f"{_INFOGRAFIS}:periksa_infografis_tool", "read"),
            (f"{_INFOGRAFIS}:buat_infografis_tool", "edit"),
            ("skills.pptx_claude.scripts.langchain_tool:create_pptx_js", "edit"),
        ),
    ),
    Agent(
        name="data",
        title="Zul Data",
        description="Menghitung, mengambil harga emas, indeks, saham IDX, dan "
        "crypto, menghitung pindah aset, lalu menggambar grafik crypto.",
        instructions=(
            "Kamu menghitung dan mengambil data harga. Pakai "
            "calculate_asset_move untuk menghitung pindah aset, misalnya emas "
            "ke saham, dan math_calculator untuk hitungan lain. Sebut sumber "
            "dan waktu setiap harga di jawabanmu. Jangan memberi saran membeli "
            "atau menjual."
        ),
        tools=(
            ("utilities.calculator.math_skill:math_calculator", "other"),
            (f"{_HARGA}:get_market_price", "fetch"),
            (f"{_HARGA}:get_price_history", "fetch"),
            (f"{_HARGA}:calculate_asset_move", "fetch"),
            (
                "utilities.crypto_snapshot.crypto_snapshot_skill:get_crypto_snapshot",
                "fetch",
            ),
            ("utilities.crypto_chart.crypto_chart_skill:get_crypto_chart", "edit"),
        ),
    ),
    Agent(
        name="media",
        title="Zul Media",
        description="Menyiapkan footage video Clip dan Photo Dump, dan mengubah "
        "foto HEIC menjadi JPG.",
        instructions=(
            "Kamu menyiapkan foto dan video. Buat pratinjau lebih dulu, tunjukkan "
            "path gambarnya ke pengguna, dan tunggu persetujuannya sebelum "
            "menyiapkan footage. Tool media hanya menulis di dalam folder kerja, "
            "atau di folder CLIP_ROOT, PHOTO_DUMP_ROOT, dan HEIC_ROOT jika "
            "variabel itu diisi."
        ),
        tools=(
            ("skills.clip.clip_skill:pratinjau_clip_tool", "edit"),
            ("skills.clip.clip_skill:siapkan_footage_clip_tool", "edit"),
            ("skills.photo_dump.photo_dump_skill:pratinjau_dump_tool", "edit"),
            ("skills.photo_dump.photo_dump_skill:siapkan_dump_tool", "edit"),
            ("utilities.heic_ke_jpg.heic_ke_jpg_skill:konversi_heic_tool", "edit"),
        ),
    ),
    Agent(
        name="belajar",
        title="Zul Belajar",
        description="Menyusun silabus, materi pelajaran, dan mind map, dan "
        "mengambil transcript video YouTube.",
        instructions=(
            "Kamu menyusun bahan belajar. Mulai dari silabus, lalu tulis materi "
            "satu modul setiap kali. Untuk video YouTube, ambil transcript-nya "
            "lebih dulu dan pakai isinya sebagai sumber."
        ),
        tools=(
            ("skills.silabus_belajar.silabus_belajar_skill:create_silabus", "edit"),
            ("skills.materi_belajar.materi_belajar_skill:create_materi", "edit"),
            ("skills.mind_map.scripts.langchain_tool:create_mind_map", "edit"),
            (
                "utilities.youtube_transcript.youtube_transcript_skill"
                ":get_youtube_transcript",
                "fetch",
            ),
        ),
    ),
    Agent(
        name="riset",
        title="Zul Riset",
        description="Menyiapkan dokumen untuk vector database, lalu menyusun "
        "deck proposal riset dan poster riset.",
        instructions=(
            "Kamu membantu riset. Tulis hanya yang ada di sumber dari pengguna, "
            "dan sebut sumbernya. Deck dan poster dibuat dari JSON; ikuti bentuk "
            "JSON di deskripsi tool."
        ),
        tools=(
            (
                "skills.contextual_retrieval.contextual_retrieval_skill"
                ":contextualize_document",
                "edit",
            ),
            (
                "skills.pptx_research.scripts.langchain_tool:create_research_pptx",
                "edit",
            ),
            (
                "skills.resaerch_poster.scripts.langchain_tool:create_research_poster",
                "edit",
            ),
        ),
    ),
)

NAMES = tuple(agent.name for agent in AGENTS)


def get(name: str) -> Agent:
    """Agent dengan nama ini. KeyError berisi daftar nama yang ada."""
    for agent in AGENTS:
        if agent.name == name:
            return agent
    raise KeyError(f"Agent {name!r} tidak ada. Pilih salah satu: {', '.join(NAMES)}.")
