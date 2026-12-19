import asyncio
import json
import sys
from pathlib import Path

import pytest
from typer.testing import CliRunner

from zul.assistant import knowledge, prompts
from zul.assistant.knowledge import RequestError
from zul.cli import app
from zul.commands.mcp import client_config, server_command
from zul.evaluation.hits import retrieval_hit_stats

runner = CliRunner()

# --------------------------------------------------------------------------
# Modul Dan Source Code
# --------------------------------------------------------------------------


def test_list_modules_groups_modules_and_names_their_extra():
    text = knowledge.list_modules()

    assert "## computer_vision" in text
    assert "## adapters" in text
    assert "| `zul.computer_vision.zones` |" in text
    assert "| `zul.adapters.opencv` |" in text
    assert "templates" not in text


def test_module_guide_shows_signatures_and_properties():
    text = knowledge.module_guide("computer_vision.timers")

    assert text.startswith("# zul.computer_vision.timers")
    assert "Gunanya:" in text
    assert "`duration_s` (property)" in text
    assert "duration_s()" not in text


def test_list_modules_can_be_narrowed_by_package_or_extra():
    everything = knowledge.list_modules()
    vision = knowledge.list_modules(package="computer_vision")
    tracking = knowledge.list_modules(extra="tracking")

    assert "| `zul.computer_vision.zones` |" in vision
    assert "## adapters" not in vision
    assert len(vision) < len(everything) / 2
    assert "| `zul.adapters.lap` |" in tracking
    assert "| `zul.computer_vision.tracking` |" in tracking
    assert "zul.computer_vision.zones" not in tracking


def test_list_modules_names_the_choices_for_an_unknown_filter():
    with pytest.raises(RequestError, match="Pilih: .*computer_vision"):
        knowledge.list_modules(package="computer-vision")
    with pytest.raises(RequestError, match="Pilih: .*tracking"):
        knowledge.list_modules(extra="tidak-ada")


def test_unknown_module_suggests_close_names():
    with pytest.raises(RequestError) as error:
        knowledge.module_guide("computer_vision.zone")

    assert "tidak ada di Zul" in str(error.value)
    assert "zul.computer_vision.zones" in str(error.value)


def test_unrelated_names_get_no_suggestion():
    with pytest.raises(RequestError) as module:
        knowledge.module_guide("x")
    with pytest.raises(RequestError) as page:
        knowledge.read_doc("tidak/ada")

    assert "Mungkin maksudnya" not in str(module.value)
    assert "Mungkin maksudnya" not in str(page.value)


def test_evaluation_modules_and_guide_are_reachable():
    modules = knowledge.list_modules()
    hits = knowledge.search_docs("evaluasi retrieval", limit=3)

    assert "## evaluation" in modules
    assert "| `zul.evaluation.judge` |" in modules
    assert "### `evaluate_rag(" in knowledge.module_guide("evaluation.judge")
    assert "panduan/mengevaluasi-retrieval" in hits
    assert "zul.evaluation.retrievers" in prompts.tulis_modul_zul("retriever baru")


def test_projects_list_and_read_the_computer_vision_boilerplate():
    projects = knowledge.list_projects()
    overview = knowledge.read_project("computer_vision")
    pipeline = knowledge.read_project("computer_vision", "src/cctv/pipeline.py")

    assert "`computer_vision`" in projects
    assert overview.startswith("# Boilerplate computer vision CCTV")
    assert "- `src/cctv/analytics.py`" in overview
    assert "__pycache__" not in overview
    assert pipeline.startswith("# computer_vision/src/cctv/pipeline.py\n\n```python\n")
    assert "def run(" in pipeline


def test_read_project_stays_inside_the_boilerplate():
    with pytest.raises(RequestError, match="tidak ada"):
        knowledge.read_project("computer_vision", "../../src/zul/cli.py")
    with pytest.raises(RequestError, match="tidak ada"):
        knowledge.read_project("computer_vision", "README-hilang.md")
    with pytest.raises(RequestError, match="Yang tersedia: computer_vision"):
        knowledge.read_project("hexa")


def test_list_projects_points_to_the_skill_pool_outside_the_package():
    text = knowledge.list_projects()

    assert "## Skill pool" in text
    assert knowledge.SKILL_POOL_URL in text
    assert "mind map" in text


def test_read_project_skips_secrets_and_outputs(tmp_path, monkeypatch):
    app = tmp_path / "app"
    for name in ("README.md", ".env", ".gitignore", "outputs/hasil.csv", "src/main.py"):
        (app / name).parent.mkdir(parents=True, exist_ok=True)
        (app / name).write_text("# App\n\nIsi.\n", encoding="utf-8")
    monkeypatch.setattr(knowledge, "project_root", lambda: tmp_path)

    overview = knowledge.read_project("app")

    assert "- `src/main.py`" in overview and "- `.gitignore`" in overview
    assert ".env`" not in overview and "outputs/" not in overview
    for hidden in (".env", "outputs/hasil.csv"):
        with pytest.raises(RequestError, match="tidak ada"):
            knowledge.read_project("app", hidden)
    assert knowledge.read_project("app", ".gitignore").startswith("# app/.gitignore")


def test_every_boilerplate_is_listed_file_by_file_in_the_wheel():
    import tomllib

    root = Path(__file__).resolve().parents[2]
    pyproject = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    included = pyproject["tool"]["hatch"]["build"]["targets"]["wheel"]["force-include"]
    for folder in (root / "framework" / "project").iterdir():
        if not (folder / "README.md").is_file():
            continue
        base = f"framework/project/{folder.name}"
        assert base not in included, "folder utuh ikut membawa video dan .env lokal"
        for part in ("README.md", "pyproject.toml", "src", "tests"):
            if (folder / part).exists():
                assert f"{base}/{part}" in included


def test_read_source_returns_the_whole_file():
    text = knowledge.read_source("zul.computer_vision.zones")

    assert "File: `zul/computer_vision/zones.py`" in text
    assert "```python\n" in text
    assert "def " in text


def test_read_source_can_return_one_function_class_or_method():
    whole = knowledge.read_source("zul.computer_vision.timers")
    function = knowledge.read_source("zul.computer_vision.timers", "credit_cap")
    decorated = knowledge.read_source("computer_vision.timers", "ZoneVisit")
    method = knowledge.read_source("zul.computer_vision.timers", "ZoneTimer.update")

    assert function.startswith("# zul.computer_vision.timers.credit_cap")
    assert "```python\ndef credit_cap(" in function
    assert "```python\n@dataclass\nclass ZoneVisit" in decorated
    assert "```python\n    def update(" in method
    assert "def close_all" not in method
    assert ", baris " in method
    assert len(function) < len(whole) / 4


def test_read_source_lists_the_names_when_one_is_missing():
    with pytest.raises(RequestError) as error:
        knowledge.read_source("zul.computer_vision.timers", "tidak_ada")

    assert "ZoneTimer" in str(error.value)
    assert "Kelas.method" in str(error.value)


# --------------------------------------------------------------------------
# Dokumentasi
# --------------------------------------------------------------------------


def test_docs_are_found_from_the_repository():
    assert knowledge.docs_root() is not None
    assert "`panduan/berkontribusi`" in knowledge.list_docs()


def test_read_doc_returns_a_page_or_suggests_one():
    page = knowledge.read_doc("panduan/menghitung-dengan-garis-dan-poligon.md")
    with pytest.raises(RequestError) as missing:
        knowledge.read_doc("panduan/menghitung-garis")

    assert page.startswith("# ")
    assert "tidak ada" in str(missing.value)
    assert "panduan/menghitung-dengan-garis-dan-poligon" in str(missing.value)


def test_search_docs_ranks_pages_and_module_docstrings():
    text = knowledge.search_docs("garis penghitung", limit=3)

    assert text.startswith("# Hasil pencarian: garis penghitung")
    assert text.count("\n## ") == 3
    assert " > " in text


def _found_pages(query: str, count: int = 3) -> list[str]:
    text = knowledge.search_docs(query)
    pages = [
        line[3:].split(" > ")[0] for line in text.splitlines() if line[:3] == "## "
    ]
    return list(dict.fromkeys(pages))[:count]


def test_search_docs_answers_a_long_question_with_the_right_page():
    # Dulu pertanyaan panjang ini menaruh halaman pemasangan di urutan
    # satu, tanpa halaman garis dan poligon sama sekali, karena kata
    # umum seperti "yang" dan "di" menang hanya lewat jumlahnya.
    question = "menghitung orang yang melewati sebuah garis di video"

    assert _found_pages(question, 1) == ["panduan/menghitung-dengan-garis-dan-poligon"]


# Pertanyaan umum dan halaman atau modul yang menjawabnya.
#
# Pertanyaan tentang PDF hasil scan memang belum terjawab, karena halaman
# OCR tidak memakai kata "scan". Ia tetap dihitung sebagai kegagalan.
LINE = ["panduan/menghitung-dengan-garis-dan-poligon", "zul.computer_vision.zones"]
FACING = "panduan/membaca-arah-hadap-dan-jarak"
LAYOUT = ["panduan/merapikan-struktur-proyek", "konsep/struktur-proyek-berinduk"]
QUESTIONS = [
    ("menghitung orang melewati garis", LINE),
    ("berapa orang yang ada di dalam area poligon", LINE),
    (
        "berapa lama seseorang berada di sebuah zona",
        ["panduan/mengukur-durasi", "zul.computer_vision.timers"],
    ),
    (
        "menyamarkan wajah orang di frame video",
        ["panduan/menghitamkan-dan-menyamarkan-area", "zul.computer_vision.masks"],
    ),
    (
        "menggambar kotak dan teks di atas frame",
        ["panduan/menggambar-di-frame", "zul.computer_vision.draw"],
    ),
    ("arah hadap seseorang dari keypoint pose", [FACING, "zul.computer_vision.pose"]),
    ("jarak antar orang dalam meter", [FACING, "zul.computer_vision.distance"]),
    ("mengubah file PDF hasil scan menjadi teks", ["panduan/membaca-dokumen-ocr"]),
    ("mengubah markdown menjadi presentasi pptx", ["panduan/mengonversi-markdown"]),
    (
        "cara mengevaluasi retrieval RAG dengan ragas",
        ["panduan/mengevaluasi-retrieval"],
    ),
    ("menyimpan dan mencari vektor di milvus", ["panduan/memakai-milvus"]),
    ("menambah tool baru ke agent", ["panduan/menambah-tool"]),
    (
        "menyimpan riwayat percakapan agent di database",
        ["panduan/menyimpan-percakapan", "konsep/memory"],
    ),
    (
        "membatasi jumlah langkah agent",
        ["panduan/mengatur-batas-langkah", "konsep/agent-react"],
    ),
    (
        "menghubungkan zul ke cursor atau vs code",
        ["panduan/menghubungkan-code-assistant", "tutorial/code-assistant"],
    ),
    ("memisahkan proyek menjadi backend frontend mobile dan assets", LAYOUT),
    (
        "menguji agent tanpa memanggil LLM asli",
        ["panduan/menguji-agent", "konsep/pengujian"],
    ),
    (
        "kenapa library pihak ketiga hanya diimpor di adapter",
        ["konsep/lapisan-adapter"],
    ),
    ("harga emas dalam rupiah per gram", ["panduan/mengambil-harga-pasar"]),
    ("membuat mind map dari catatan", ["panduan/membuat-mindmap"]),
]


def test_search_docs_finds_the_answer_to_common_questions():
    rows = [
        {"retrieved_contexts": _found_pages(question), "reference_contexts": pages}
        for question, pages in QUESTIONS
    ]

    stats = retrieval_hit_stats(rows, threshold=1.0)

    assert stats["hit_rate"] >= 0.9, stats
    assert stats["mrr"] >= 0.8, stats


def test_search_docs_needs_real_keywords():
    with pytest.raises(RequestError, match="kata kunci"):
        knowledge.search_docs("  ")
    with pytest.raises(RequestError, match="'yang' dan 'di'"):
        knowledge.search_docs("yang di sebuah")
    assert "Tidak ada yang cocok" in knowledge.search_docs("qwxzvbn")


def test_limit_must_be_positive_and_is_capped():
    for tool in (knowledge.search_docs, knowledge.find_examples):
        for limit in (0, -1):
            with pytest.raises(RequestError, match="limit harus 1 atau lebih"):
                tool("garis", limit=limit)

    text = knowledge.search_docs("garis", limit=1000)

    assert text.count("\n## ") <= knowledge.MAX_RESULTS
    assert f"limit paling besar {knowledge.MAX_RESULTS}" in text


def test_find_examples_returns_dedented_python():
    text = knowledge.find_examples("garis penghitung", limit=2)

    assert "```python\n" in text
    blocks = text.split("```python\n")[1:]
    assert blocks
    assert all(not block.startswith(" ") for block in blocks)


def test_find_examples_needs_a_topic():
    with pytest.raises(RequestError, match="heatmap"):
        knowledge.find_examples("")


# --------------------------------------------------------------------------
# Aturan Gaya Dan Pemeriksaan Kode
# --------------------------------------------------------------------------


def test_conventions_come_from_the_adapter_docstring_and_contributing_page():
    text = knowledge.conventions()

    assert "## Fungsi kecil, bukan use case" in text
    assert "`numpy`" in text
    assert "## Mengikuti gaya kode" in text
    assert "## Yang boleh dan tidak boleh" in text
    assert "## Berkontribusi dengan bantuan AI" in text
    assert "AGPL" in text


def test_conventions_keep_code_blocks_that_contain_comment_lines():
    text = knowledge.conventions()
    start = text.index("## Menulis komentar dan docstring")
    rules = text[start : text.index("### Mengikuti gaya penulisan")]

    assert "# Batas Langkah" in rules
    assert "anak tangga" in rules
    assert rules.count("```") % 2 == 0


GOOD_MODULE = '''"""
Contoh modul.

Gunanya:
    Menjumlahkan dua angka.

Cara pakai:
    total(1, 2)
"""

import numpy as np


def total(a: float, b: float) -> float:
    return float(np.add(a, b))
'''

BAD_MODULE = """import cv2
import some_new_library

# Komentar pendek,
# lalu baris kedua yang jauh lebih panjang dari baris pertama,
# dan baris ketiga yang juga sangat panjang sampai hampir penuh.
x = 1
"""


def test_check_code_accepts_code_that_follows_the_rules():
    text = knowledge.check_code(GOOD_MODULE)

    assert text.startswith("Tidak ada masalah")
    assert "Diperiksa: sintaks" in text
    assert "docstring modul" in text


def test_check_code_outside_zul_says_what_it_did_not_check():
    text = knowledge.check_code("import cv2\nx = 1\n", inside_zul=False)

    assert text.startswith("Tidak ada masalah")
    assert "hanya berjalan dengan inside_zul=true" in text


def test_check_code_lists_every_problem():
    text = knowledge.check_code(BAD_MODULE)

    assert "Komentar belum anak tangga" in text
    assert "`Gunanya:`" in text
    assert "`cv2` diimpor langsung" in text
    assert "zul.adapters.opencv" in text
    assert "`some_new_library` diimpor langsung" in text
    assert "Buat adapter baru" in text


def test_check_code_outside_zul_skips_zul_only_rules():
    text = knowledge.check_code(BAD_MODULE, inside_zul=False)

    assert "Komentar belum anak tangga" in text
    assert "diimpor langsung" not in text
    assert text.endswith("hanya berjalan dengan inside_zul=true.")


def test_check_code_reports_syntax_errors():
    assert knowledge.check_code("def broken(:\n").startswith("Sintaks salah di baris 1")


def test_prompts_name_the_tools_to_call():
    assert "`conventions`" in prompts.tulis_modul_zul("timer baru")
    assert "`check_code`" in prompts.tulis_modul_zul("timer baru")
    assert "`search_docs`" in prompts.pakai_zul("hitung orang")
    template = prompts.evaluasi_retrieval("bandingkan rrf dan hybrid")
    assert "bandingkan rrf dan hybrid" in template
    assert "`evaluate_rag`" in template
    assert "panduan/mengevaluasi-retrieval" in template


# --------------------------------------------------------------------------
# Config Client
# --------------------------------------------------------------------------


def test_server_command_uses_zul_or_uv_in_a_repo(tmp_path):
    assert server_command(None) == ("zul", ["mcp", "serve"])
    command, args = server_command(tmp_path)
    assert command == "uv"
    assert args[:2] == ["--directory", str(tmp_path.resolve())]
    assert args[2:] == ["run", "--no-dev", "--extra", "mcp", "zul", "mcp", "serve"]


@pytest.mark.parametrize("client", ["cursor", "claude-desktop"])
def test_json_clients_use_mcp_servers(client):
    config = json.loads(client_config(client))

    assert config == {
        "mcpServers": {"zul": {"command": "zul", "args": ["mcp", "serve"]}}
    }


def test_vscode_uses_servers_with_a_type():
    config = json.loads(client_config("vscode"))

    assert config["servers"]["zul"]["type"] == "stdio"


def test_claude_code_gets_a_command_and_a_project_file():
    text = client_config("claude-code")

    assert "claude mcp add --scope user zul -- zul mcp serve" in text
    assert '"mcpServers"' in text


def test_cli_config_rejects_unknown_clients():
    good = runner.invoke(app, ["mcp", "config", "cursor"])
    bad = runner.invoke(app, ["mcp", "config", "notepad"])

    assert good.exit_code == 0
    assert json.loads(good.output)["mcpServers"]["zul"]["command"] == "zul"
    assert bad.exit_code == 2


# --------------------------------------------------------------------------
# MCP Server
# --------------------------------------------------------------------------
#
# Test di bawah butuh extra mcp. Client di proses yang sama memeriksa
# isi server, dan satu test menjalankan zul mcp serve sebagai proses
# terpisah, persis seperti saat dijalankan oleh code assistant.
#

EXPECTED_TOOLS = {
    "list_modules",
    "module_guide",
    "read_source",
    "list_docs",
    "read_doc",
    "search_docs",
    "find_examples",
    "list_projects",
    "read_project",
    "conventions",
    "check_code",
    "layout_rules",
    "check_layout",
}


def test_server_registers_every_tool_resource_and_prompt():
    pytest.importorskip("mcp")
    from zul.assistant import server

    result = server.check()

    assert set(result["tools"]) == EXPECTED_TOOLS
    assert set(result["resources"]) == {
        "zul://conventions",
        "zul://modules",
        "zul://layout",
        "zul://docs/{section}/{page}",
        "zul://source/{module}",
    }
    assert set(result["prompts"]) == {
        "tulis_modul_zul",
        "pakai_zul",
        "evaluasi_retrieval",
        "rapikan_arsitektur",
        "pasang_zul",
        "buat_laporan",
        "buat_dokumen_induk",
    }
    assert not result["sample_failed"]
    assert "Hasil pencarian" in result["sample"]


def test_resources_and_prompts_return_text():
    pytest.importorskip("mcp")
    from mcp.client import Client

    from zul.assistant.server import build_server

    async def read():
        async with Client(build_server()) as client:
            doc = await client.read_resource("zul://docs/panduan/berkontribusi")
            source = await client.read_resource(
                "zul://source/zul.computer_vision.zones"
            )
            prompt = await client.get_prompt("pakai_zul", {"tugas": "hitung orang"})
            tools = await client.list_tools()
        return doc, source, prompt, tools

    doc, source, prompt, tools = asyncio.run(read())

    assert doc.contents[0].text.startswith("# ")
    assert "zul/computer_vision/zones.py" in source.contents[0].text
    assert "hitung orang" in prompt.messages[0].content.text
    assert all(tool.annotations.read_only_hint for tool in tools.tools)


def _text(result) -> str:
    return "".join(getattr(part, "text", "") for part in result.content)


def test_failures_reach_the_client_as_errors_not_as_answers():
    pytest.importorskip("mcp")
    from mcp.client import Client
    from mcp.shared.exceptions import MCPError
    from mcp.types import INVALID_PARAMS

    from zul.assistant.server import build_server

    async def run():
        async with Client(build_server()) as client:
            tools = {
                name: await client.call_tool(name, arguments)
                for name, arguments in (
                    ("module_guide", {"module": "tidak.ada"}),
                    ("read_doc", {"page": "tidak/ada"}),
                    ("read_project", {"project": "tidak-ada"}),
                    ("search_docs", {"query": "  "}),
                    ("search_docs", {"query": "garis", "limit": 0}),
                    ("check_layout", {"path": "folder-yang-tidak-ada"}),
                )
            }
            errors = []
            for call in (
                lambda: client.read_resource("zul://docs/tidak/ada"),
                lambda: client.get_prompt("pakai_zul", {}),
                lambda: client.get_prompt("tidak_ada", {}),
            ):
                with pytest.raises(MCPError) as error:
                    await call()
                errors.append(error.value)
        return tools, errors

    tools, errors = asyncio.run(run())

    for name, result in tools.items():
        assert result.is_error, name
    assert "tidak ada di Zul" in _text(tools["module_guide"])
    assert "limit harus 1 atau lebih" in _text(tools["search_docs"])
    assert [error.error.code for error in errors] == [INVALID_PARAMS] * 3
    assert "tidak ada" in errors[0].error.message
    assert "belum diisi: tugas" in errors[1].error.message
    assert "pakai_zul" in errors[2].error.message


def test_every_resource_can_be_read():
    pytest.importorskip("mcp")
    from mcp.client import Client

    from zul.assistant.server import build_server

    uris = (
        "zul://conventions",
        "zul://modules",
        "zul://layout",
        "zul://docs/panduan/mengukur-durasi",
        "zul://source/zul.computer_vision.zones",
    )

    async def read():
        async with Client(build_server()) as client:
            return [await client.read_resource(uri) for uri in uris]

    for uri, result in zip(uris, asyncio.run(read()), strict=True):
        assert result.contents[0].text.startswith("# "), uri


def test_parallel_calls_get_their_own_answers():
    pytest.importorskip("mcp")
    from mcp.client import Client

    from zul.assistant.server import build_server

    modules = ["computer_vision.zones", "computer_vision.timers", "evaluation.hits"]

    async def call():
        async with Client(build_server()) as client:
            return await asyncio.gather(
                *(client.call_tool("module_guide", {"module": m}) for m in modules),
                client.call_tool("search_docs", {"query": "garis penghitung"}),
            )

    *guides, search = asyncio.run(call())

    for module, result in zip(modules, guides, strict=True):
        assert _text(result).startswith(f"# zul.{module}\n")
    assert _text(search).startswith("# Hasil pencarian: garis penghitung")


def test_wrapped_tools_keep_their_argument_schema():
    pytest.importorskip("mcp")
    from mcp.client import Client

    from zul.assistant.server import build_server

    async def schemas():
        async with Client(build_server()) as client:
            tools = await client.list_tools()
        return {tool.name: tool.input_schema for tool in tools.tools}

    found = asyncio.run(schemas())

    assert set(found["search_docs"]["properties"]) == {"query", "limit"}
    assert found["search_docs"]["required"] == ["query"]
    assert set(found["list_modules"]["properties"]) == {"package", "extra"}
    assert set(found["read_source"]["properties"]) == {"module", "name"}
    assert found["check_layout"]["properties"]["path"]["default"] == "."


def test_cli_check_prints_a_summary():
    pytest.importorskip("mcp")

    result = runner.invoke(app, ["mcp", "check"])

    assert result.exit_code == 0, result.output
    assert "MCP server zul siap: 13 tool, 5 resource, 7 prompt." in result.output


def test_serve_speaks_mcp_over_stdio():
    pytest.importorskip("mcp")
    from mcp.client import Client
    from mcp.client.stdio import StdioServerParameters

    parameters = StdioServerParameters(
        command=sys.executable, args=["-m", "zul.assistant"]
    )

    async def call():
        async with Client(parameters) as client:
            result = await client.call_tool(
                "module_guide", {"module": "computer_vision.zones"}
            )
        return "".join(part.text for part in result.content)

    text = asyncio.run(call())

    assert text.startswith("# zul.computer_vision.zones")


def test_a_prompt_without_its_argument_is_invalid_params_over_stdio():
    # Lewat stdio, SDK mengirim kegagalan prompt dengan kode galat 0. Kode
    # yang benar untuk argumen wajib yang belum diisi adalah -32602.
    pytest.importorskip("mcp")
    from mcp.client import Client
    from mcp.client.stdio import StdioServerParameters
    from mcp.shared.exceptions import MCPError
    from mcp.types import INVALID_PARAMS

    parameters = StdioServerParameters(
        command=sys.executable, args=["-m", "zul.assistant"]
    )

    async def call():
        async with Client(parameters) as client:
            with pytest.raises(MCPError) as error:
                await client.get_prompt("pakai_zul", {})
        return error.value

    error = asyncio.run(call())

    assert error.error.code == INVALID_PARAMS
    assert "tugas" in error.error.message
