"""
Pengetahuan Zul untuk code assistant: modul, cara pakai, contoh, dan aturan gaya.

Gunanya:
    Fungsi di sini membaca source code dan dokumentasi Zul, lalu
    mengembalikannya sebagai teks Markdown yang siap dibaca code assistant.
    Dengan itu, assistant bisa memakai fungsi Zul yang sudah ada dan menulis
    kode baru dengan cara yang sama. MCP server Zul (zul.assistant.server)
    mendaftarkan fungsi-fungsi ini sebagai tool, tetapi semuanya juga bisa
    dipanggil langsung tanpa MCP. Hanya butuh library standar.

    Permintaan yang tidak bisa dijawab, misalnya modul yang tidak ada atau
    kata kunci yang kosong, melempar RequestError. Pesannya menyebut apa
    yang salah dan apa yang bisa dipanggil sebagai gantinya.

Cara pakai:
    from zul.assistant import knowledge

    print(knowledge.list_modules(package="computer_vision"))
    print(knowledge.module_guide("zul.computer_vision.zones"))
    print(knowledge.search_docs("menghitung orang yang melewati garis"))
    print(knowledge.check_code(kode_python_baru))

Kode dibaca dengan ast, bukan diimpor, jadi semua modul bisa dijelaskan
walaupun extra-nya belum ter-install.
"""

from __future__ import annotations

import ast
import math
import re
import sys
import textwrap
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from difflib import get_close_matches
from functools import cache, lru_cache
from pathlib import Path

from zul.adapters import EMBEDDED

from .comment_style import check_source, describe

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
DOC_SECTIONS = ("tutorial", "panduan", "referensi", "konsep")
SITE_URL = "https://zulkit.my.id"
SKILL_POOL_URL = (
    "https://github.com/kazuma313/zul_utilities/tree/main/framework/agentic"
)
HEADING = re.compile(r"^#{1,6} ")
MAX_RESULTS = 20


class RequestError(Exception):
    """Permintaan yang tidak bisa dijawab, dengan pesan cara memperbaikinya.

    Dilempar untuk nama yang tidak ada (modul, fungsi, halaman, boilerplate,
    atau file) dan argumen yang salah (kata kunci kosong, limit di bawah 1,
    atau folder di luar jangkauan). MCP server Zul meneruskannya ke client
    sebagai jawaban galat (`isError`), bukan sebagai hasil biasa.
    """


def _suggestion(wanted: str, names: list[str], short: Callable[[str], str]) -> str:
    """Kalimat "Mungkin maksudnya" untuk sampai tiga nama yang mirip, atau kosong.

    Nama dibandingkan lewat `short`, misalnya tanpa awalan `zul.` atau tanpa
    bagian `panduan/`, supaya awalan yang sama tidak membuat nama yang jauh
    berbeda terlihat mirip.
    """
    by_short: dict[str, list[str]] = {}
    for name in names:
        by_short.setdefault(short(name), []).append(name)
    near = get_close_matches(short(wanted), by_short, n=3, cutoff=0.6)
    found = [name for key in near for name in by_short[key]][:3]
    return f" Mungkin maksudnya: {', '.join(found)}." if found else ""


def _checked_limit(limit: int) -> int:
    if limit < 1:
        raise RequestError(f"limit harus 1 atau lebih, bukan {limit}.")
    return min(limit, MAX_RESULTS)


# --------------------------------------------------------------------------
# Lokasi Kode Dan Dokumentasi
# --------------------------------------------------------------------------
#
# Saat di-install dari wheel, dokumentasi dan boilerplate ikut disalin
# sebagai zul/_docs dan zul/_project. Di repository, keduanya dibaca
# dari folder docs di root dan framework/project. Tanpa keduanya,
# tool yang membacanya hanya menyebut alamat situs dokumentasi.
#


def docs_root() -> Path | None:
    """Folder dokumentasi Markdown, atau None jika tidak ikut ter-install."""
    for candidate in (PACKAGE_ROOT / "_docs", PACKAGE_ROOT.parents[2] / "docs"):
        if (candidate / "panduan").is_dir():
            return candidate
    return None


def project_root() -> Path | None:
    """Folder boilerplate proyek, atau None jika tidak ikut ter-install."""
    for candidate in (PACKAGE_ROOT / "_project", PACKAGE_ROOT.parents[1] / "project"):
        if candidate.is_dir():
            return candidate
    return None


def _module_files() -> dict[str, Path]:
    files = {}
    for path in sorted(PACKAGE_ROOT.rglob("*.py")):
        parts = path.relative_to(PACKAGE_ROOT).parts
        if parts[0] in {"templates", "_docs", "_project"} or "__pycache__" in parts:
            continue
        name = ".".join(("zul", *parts)).removesuffix(".py")
        files[name.removesuffix(".__init__")] = path
    return files


def _resolve_module(module: str) -> tuple[str, Path]:
    files = _module_files()
    name = module.strip().removesuffix(".py").replace("/", ".")
    for candidate in (name, f"zul.{name}"):
        if candidate in files:
            return candidate, files[candidate]
    hint = _suggestion(name, list(files), lambda item: item.removeprefix("zul."))
    raise RequestError(
        f"Modul '{module}' tidak ada di Zul.{hint} Lihat daftar di list_modules."
    )


def _docstring(path: Path) -> str:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except SyntaxError:
        return ""
    return ast.get_docstring(tree) or ""


# --------------------------------------------------------------------------
# Modul Dan Source Code
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class _ModuleRow:
    group: str
    name: str
    summary: str
    extras: tuple[str, ...]


def _module_rows() -> list[_ModuleRow]:
    rows = []
    for name, path in _module_files().items():
        doc = _docstring(path)
        summary = doc.strip().splitlines()[0] if doc.strip() else ""
        extra = re.search(r"zul\[([a-z,]+)\]", doc)
        parts = name.split(".")
        package = len(parts) > 1 and (PACKAGE_ROOT / parts[1]).is_dir()
        group = parts[1] if package else "zul"
        extras = tuple(extra.group(1).split(",")) if extra else ()
        rows.append(_ModuleRow(group, name, summary, extras))
    return rows


def list_modules(package: str = "", extra: str = "") -> str:
    """Modul Zul per paket, dengan ringkasan isi dan extra yang dibutuhkan.

    Panggil ini lebih dulu untuk tahu fungsi apa yang sudah tersedia
    sebelum menulis kode baru. Daftar lengkapnya panjang; persempit dengan
    `package`, misalnya `computer_vision`, atau `extra`, misalnya `vision`.
    """
    rows = _module_rows()
    filters = []
    if package.strip():
        wanted = package.strip().removeprefix("zul.")
        groups = list(dict.fromkeys(row.group for row in rows))
        if wanted not in groups:
            raise RequestError(
                f"Paket '{package}' tidak ada di Zul. Pilih: {', '.join(groups)}."
            )
        rows = [row for row in rows if row.group == wanted]
        filters.append(f"paket `{wanted}`")
    if extra.strip():
        wanted = extra.strip()
        extras = sorted({name for row in _module_rows() for name in row.extras})
        if wanted not in extras:
            raise RequestError(
                f"Extra '{extra}' tidak dipakai modul mana pun. "
                f"Pilih: {', '.join(extras)}."
            )
        rows = [row for row in rows if wanted in row.extras]
        filters.append(f"extra `{wanted}`")

    lines = ["# Modul Zul", ""]
    if filters:
        lines += [f"Hanya modul dengan {' dan '.join(filters)}.", ""]
    if not rows:
        lines.append("Tidak ada modul yang cocok dengan kedua syarat itu.")
    groups: dict[str, list[str]] = {}
    for row in rows:
        extras = ",".join(row.extras) or "-"
        line = f"| `{row.name}` | {row.summary} | {extras} |"
        groups.setdefault(row.group, []).append(line)
    for group, lines_of_group in groups.items():
        lines += [f"## {group}", "", "| Modul | Isi | Extra |", "|---|---|---|"]
        lines += lines_of_group + [""]
    return "\n".join(lines)


def module_guide(module: str) -> str:
    """Cara memakai satu modul: docstring, signature fungsi publik, dan kelasnya.

    `module` boleh ditulis lengkap atau tanpa awalan zul, misalnya
    `computer_vision.zones`.
    """
    name, path = _resolve_module(module)
    tree = ast.parse(path.read_text(encoding="utf-8"))
    lines = [f"# {name}", "", ast.get_docstring(tree) or "(tanpa docstring)", ""]
    public = [
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef)
        and not node.name.startswith("_")
    ]
    if public:
        lines += ["## Fungsi dan kelas publik", ""]
    for node in public:
        lines += _describe_node(node)
    return "\n".join(lines).rstrip() + "\n"


def _describe_node(node: ast.AST) -> list[str]:
    if isinstance(node, ast.ClassDef):
        init = next(
            (
                item
                for item in node.body
                if isinstance(item, ast.FunctionDef) and item.name == "__init__"
            ),
            None,
        )
        arguments = _arguments(init, skip_self=True) if init else ""
        lines = [f"### `{node.name}({arguments})`", "", ast.get_docstring(node) or ""]
        methods = [
            item
            for item in node.body
            if isinstance(item, ast.FunctionDef | ast.AsyncFunctionDef)
            and not item.name.startswith("_")
        ]
        for method in methods:
            summary = (ast.get_docstring(method) or "").split("\n\n")[0]
            if _is_property(method):
                lines.append(f"- `{method.name}` (property): {summary}")
                continue
            signature = f"{method.name}({_arguments(method, skip_self=True)})"
            lines.append(f"- `{signature}`: {summary}")
        return lines + [""]
    returns = f" -> {ast.unparse(node.returns)}" if node.returns else ""
    signature = f"{node.name}({_arguments(node)}){returns}"
    return [f"### `{signature}`", "", ast.get_docstring(node) or "", ""]


def _is_property(node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    return any(
        isinstance(decorator, ast.Name) and decorator.id == "property"
        for decorator in node.decorator_list
    )


def _arguments(node: ast.FunctionDef | ast.AsyncFunctionDef, skip_self=False) -> str:
    text = ast.unparse(node.args)
    if skip_self:
        text = re.sub(r"^(self|cls)(, )?", "", text)
    return text


DEFINITIONS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


def read_source(module: str, name: str = "") -> str:
    """Source code satu modul Zul, untuk ditiru gaya dan polanya.

    Tanpa `name`, seluruh file dikembalikan. Dengan `name`, hanya satu
    fungsi atau kelas, atau satu method (`Kelas.method`), beserta nomor
    barisnya. Cocok dibaca sebelum menulis modul baru yang mirip, misalnya
    `zul.computer_vision.zones` untuk alat hitung baru atau
    `zul.adapters.opencv` untuk adapter library baru.
    """
    module_name, path = _resolve_module(module)
    relative = path.relative_to(PACKAGE_ROOT.parent).as_posix()
    body = path.read_text(encoding="utf-8")
    if not name.strip():
        return f"# {module_name}\n\nFile: `{relative}`\n\n```python\n{body}```\n"

    tree = ast.parse(body)
    node = _definition(tree, name.strip())
    if node is None:
        known = [item.name for item in tree.body if isinstance(item, DEFINITIONS)]
        raise RequestError(
            f"'{name}' tidak ada di {module_name}. Fungsi dan kelasnya: "
            f"{', '.join(known) or 'tidak ada'}. Untuk method, tulis Kelas.method."
        )
    start = min([node.lineno] + [item.lineno for item in node.decorator_list])
    end = node.end_lineno or node.lineno
    segment = "\n".join(body.splitlines()[start - 1 : end])
    return (
        f"# {module_name}.{name.strip()}\n\n"
        f"File: `{relative}`, baris {start}-{end}\n\n```python\n{segment}\n```\n"
    )


def _definition(tree: ast.Module, dotted: str) -> ast.AST | None:
    """Fungsi atau kelas tingkat atas bernama `dotted`, atau method `Kelas.method`."""
    scope: list[ast.stmt] = tree.body
    found = None
    for part in dotted.split("."):
        found = next(
            (
                item
                for item in scope
                if isinstance(item, DEFINITIONS) and item.name == part
            ),
            None,
        )
        if found is None:
            return None
        scope = found.body if isinstance(found, ast.ClassDef) else []
    return found


# --------------------------------------------------------------------------
# Dokumentasi
# --------------------------------------------------------------------------
#
# Halaman dipotong per judul bagian, lalu setiap bagian dinilai dengan BM25.
# Kata yang jarang muncul bernilai lebih tinggi daripada kata yang ada di
# mana-mana, dan bagian yang panjang tidak menang hanya karena panjang.
# Kata di judul bagian dihitung tiga kali, nama dan judul halamannya
# dua kali, jadi hasil teratas menunjuk ke bagian yang membahas
# topik itu, bukan ke halaman yang paling banyak kata umumnya.
#


@dataclass(frozen=True)
class _Section:
    page: str
    heading: str
    text: str


def _pages() -> dict[str, Path]:
    root = docs_root()
    if root is None:
        return {}
    pages = {}
    for section in DOC_SECTIONS:
        for path in sorted((root / section).glob("*.md")):
            pages[f"{section}/{path.stem}"] = path
    return pages


def _sections() -> list[_Section]:
    sections = []
    for page, path in _pages().items():
        heading, buffer, in_code = "", [], False
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.lstrip().startswith("```"):
                in_code = not in_code
            if in_code or not HEADING.match(line):
                buffer.append(line)
                continue
            if "".join(buffer).strip():
                sections.append(_Section(page, heading, "\n".join(buffer).strip("\n")))
            heading, buffer = line.lstrip("#").strip(), []
        if "".join(buffer).strip():
            sections.append(_Section(page, heading, "\n".join(buffer).strip("\n")))
    return sections


def _no_docs() -> str:
    return (
        "Dokumentasi Zul tidak ikut ter-install di sini. "
        f"Baca dokumentasinya di {SITE_URL}, atau pakai module_guide."
    )


def list_docs() -> str:
    """Halaman dokumentasi Zul per bagian: tutorial, panduan, referensi, konsep."""
    pages = _pages()
    if not pages:
        return _no_docs()
    lines = ["# Dokumentasi Zul", ""]
    current = ""
    for page, path in pages.items():
        section = page.split("/")[0]
        if section != current:
            lines += ["", f"## {section}", ""]
            current = section
        first = path.read_text(encoding="utf-8").lstrip().splitlines()[0]
        lines.append(f"- `{page}`: {first.lstrip('# ').strip()}")
    return "\n".join(lines).strip() + "\n"


def read_doc(page: str) -> str:
    """Isi lengkap satu halaman dokumentasi, misalnya `panduan/menggambar-di-frame`."""
    pages = _pages()
    if not pages:
        return _no_docs()
    name = page.strip().removesuffix(".md").removesuffix("/")
    if name in pages:
        return pages[name].read_text(encoding="utf-8")
    hint = _suggestion(name, list(pages), lambda item: item.rsplit("/", 1)[-1])
    raise RequestError(f"Halaman '{page}' tidak ada.{hint} Lihat daftar di list_docs.")


# --------------------------------------------------------------------------
# Kata Kunci
# --------------------------------------------------------------------------
#
# Kata umum seperti "yang", "di", dan "sebuah" dibuang dari kueri dan
# isi, karena muncul di hampir setiap bagian. Imbuhan dilepas dengan
# aturan sederhana, supaya "menghitung", "penghitung", dan "hitung"
# menjadi kata yang sama. Aturannya kasar, tetapi dipakai sama
# untuk kueri dan isi, jadi kata yang sama tetap bertemu.
#

STOPWORD_TEXT = """\
yang di ke dari dan atau untuk dengan sebuah seorang satu ini itu pada dalam
adalah akan juga saya kamu kita kami anda aku apa bagaimana kenapa mengapa
berapa bisa dapat harus ada tidak bukan sudah belum masih lalu agar supaya oleh
sebagai tentang secara para tiap setiap jika kalau saat ketika atas bawah antara
hanya pun lebih sangat cara the a an of to in for and is are be or on with by
"""
STOPWORDS = frozenset(STOPWORD_TEXT.split())
# Awalan panjang dicoba lebih dulu: "meng" sebelum "me".
PREFIXES = (
    "meng",
    "meny",
    "mem",
    "men",
    "me",
    "peng",
    "peny",
    "pem",
    "pen",
    "per",
    "pe",
    "ber",
    "ter",
    "di",
    "ke",
    "se",
)
SUFFIXES = ("nya", "kan", "an", "i")
HEADING_WEIGHT = 3
PAGE_WEIGHT = 2
SECTIONS_PER_PAGE = 2
BM25_K1 = 1.2
BM25_B = 0.75


@cache
def _stem(word: str) -> str:
    """Kata dasar kasar: satu akhiran, lalu satu awalan, dilepas dari kata panjang."""
    if not word.isalpha() or len(word) <= 5:
        return word
    for suffix in SUFFIXES:
        if word.endswith(suffix) and len(word) - len(suffix) >= 5:
            word = word[: -len(suffix)]
            break
    for prefix in PREFIXES:
        if word.startswith(prefix) and len(word) - len(prefix) >= 4:
            return word[len(prefix) :]
    return word


def _words(text: str) -> list[str]:
    return [
        _stem(word)
        for word in re.findall(r"\w+", text.lower())
        if len(word) > 1 and word not in STOPWORDS
    ]


def _query_terms(query: str, example: str) -> list[str]:
    terms = list(dict.fromkeys(_words(query)))
    if not terms:
        raise RequestError(
            f"Tulis kata kunci yang spesifik, misalnya: {example}. Kata umum "
            "seperti 'yang' dan 'di' tidak dihitung."
        )
    return terms


@dataclass(frozen=True)
class _Entry:
    page: str
    heading: str
    text: str
    counts: Counter[str]
    length: int


def _entry(page: str, heading: str, text: str, *fields: tuple[str, int]) -> _Entry:
    """Satu kandidat hasil, dengan kata dari setiap bagiannya dikalikan bobotnya."""
    counts: Counter[str] = Counter()
    length = 0
    for field_text, weight in fields:
        words = _words(field_text)
        for word in words:
            counts[word] += weight
        length += weight * len(words)
    return _Entry(page, heading, text, counts, length)


def _bm25(terms: list[str], entries: list[_Entry]) -> list[float]:
    if not entries:
        return []
    total = len(entries)
    average = sum(entry.length for entry in entries) / total or 1
    documents = Counter(word for entry in entries for word in entry.counts)
    scores = []
    for entry in entries:
        score = 0.0
        for term in terms:
            count = entry.counts.get(term, 0)
            if not count:
                continue
            rarity = math.log(
                1 + (total - documents[term] + 0.5) / (documents[term] + 0.5)
            )
            norm = BM25_K1 * (1 - BM25_B + BM25_B * entry.length / average)
            score += rarity * count * (BM25_K1 + 1) / (count + norm)
        scores.append(score)
    return scores


def _best(terms: list[str], entries: list[_Entry], limit: int) -> list[_Entry]:
    """Kandidat terbaik, paling banyak SECTIONS_PER_PAGE dari halaman yang sama."""
    scores = _bm25(terms, entries)
    ranked = sorted(
        (index for index, score in enumerate(scores) if score > 0),
        key=lambda index: -scores[index],
    )
    chosen: list[_Entry] = []
    used: Counter[str] = Counter()
    for index in ranked:
        entry = entries[index]
        if used[entry.page] < SECTIONS_PER_PAGE:
            used[entry.page] += 1
            chosen.append(entry)
        if len(chosen) == limit:
            break
    return chosen


def _indexed_files() -> tuple[tuple[str, int], ...]:
    files = [*_pages().values(), *_module_files().values()]
    return tuple((str(path), path.stat().st_mtime_ns) for path in files)


@lru_cache(maxsize=1)
def _search_index(files: tuple[tuple[str, int], ...]) -> list[_Entry]:
    """Kandidat search_docs: setiap bagian halaman dan setiap docstring modul.

    `files` hanya kunci cache, berisi path dan waktu ubah setiap file, jadi
    indeks dibangun ulang saat ada file yang berubah.
    """
    entries = []
    titles: dict[str, str] = {}
    for section in _sections():
        title = titles.setdefault(section.page, section.heading)
        page_words = section.page.rsplit("/", 1)[-1] + " " + title
        entries.append(
            _entry(
                section.page,
                section.heading,
                section.text,
                (section.text, 1),
                (section.heading, HEADING_WEIGHT),
                (page_words, PAGE_WEIGHT),
            )
        )
    for name, path in _module_files().items():
        doc = _docstring(path)
        summary = doc.strip().splitlines()[0] if doc.strip() else ""
        name_words = name.replace(".", " ").replace("_", " ")
        entries.append(
            _entry(
                name,
                "docstring modul",
                doc,
                (doc, 1),
                (summary, HEADING_WEIGHT),
                (name_words, PAGE_WEIGHT),
            )
        )
    return entries


def search_docs(query: str, limit: int = 8) -> str:
    """Cari bagian dokumentasi dan docstring modul yang paling cocok dengan kata kunci.

    `query` boleh berupa pertanyaan lengkap. Mengembalikan paling banyak
    `limit` bagian (1 sampai 20), paling banyak dua dari halaman yang sama,
    beserta potongan isinya. Baca halaman lengkapnya dengan read_doc.
    """
    count = _checked_limit(limit)
    terms = _query_terms(query, "garis penghitung")
    hits = _best(terms, _search_index(_indexed_files()), count)
    if not hits:
        return f"Tidak ada yang cocok dengan '{query}'. Coba kata kunci lain."
    lines = [f"# Hasil pencarian: {query}", ""]
    if limit > MAX_RESULTS:
        lines += [
            f"Hanya {MAX_RESULTS} hasil teratas; limit paling besar {MAX_RESULTS}.",
            "",
        ]
    for hit in hits:
        lines += [f"## {hit.page} > {hit.heading}", "", _snippet(hit.text, terms), ""]
    return "\n".join(lines)


def _snippet(text: str, terms: list[str], width: int = 400) -> str:
    wanted = set(terms)
    first = next(
        (
            match.start()
            for match in re.finditer(r"\w+", text)
            if _stem(match.group().lower()) in wanted
        ),
        0,
    )
    start = max(0, first - 120)
    snippet = text[start : start + width].strip()
    return ("…" if start else "") + snippet + ("…" if len(text) > start + width else "")


def find_examples(topic: str, limit: int = 5) -> str:
    """Contoh kode Python dari dokumentasi Zul yang cocok dengan sebuah topik.

    Mengembalikan paling banyak `limit` contoh (1 sampai 20). Contoh berjudul
    file, misalnya `garis_penghitung.py`, dijalankan oleh test Zul, jadi pasti
    berjalan dengan versi Zul ini.
    """
    count = _checked_limit(limit)
    terms = _query_terms(topic, "heatmap")
    pattern = re.compile(r"^( *)```python([^\n]*)\n(.*?)^\1```", re.S | re.M)
    entries = []
    for section in _sections():
        for _, title, code in pattern.findall(section.text):
            named = re.search(r'title="([^"]+)"', title)
            label = f" ({named.group(1) if named else title.strip()})"
            heading = section.heading + (label if title.strip() else "")
            context = f"{section.heading} {title}"
            entries.append(
                _entry(
                    section.page, heading, code, (code, 1), (context, HEADING_WEIGHT)
                )
            )
    examples = _best(terms, entries, count)
    if not examples:
        return f"Tidak ada contoh untuk '{topic}'. Coba search_docs."
    lines = [f"# Contoh kode: {topic}", ""]
    for example in examples:
        lines += [f"## {example.page} > {example.heading}", ""]
        lines += ["```python", textwrap.dedent(example.text).rstrip(), "```", ""]
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Boilerplate Proyek
# --------------------------------------------------------------------------
#
# Boilerplate adalah aplikasi lengkap yang mengimpor zul, misalnya
# analitik CCTV. File yang dibaca harus berada di dalam folder
# boilerplate-nya; path yang keluar dari folder itu ditolak.
#

SKIPPED_PROJECT_PARTS = {"__pycache__", ".venv", "outputs", "videos", "models"}
READABLE_DOTFILES = {".gitignore", ".dockerignore"}
FENCE_LANGUAGES = {".py": "python", ".yaml": "yaml", ".yml": "yaml", ".toml": "toml"}

SKILL_POOL_NOTE = (
    "Skill dan utility untuk agent, misalnya mind map, infografis, silabus, "
    "transcript YouTube, dan harga pasar, tidak ikut paket ini. Semuanya ada di "
    f"repository ({SKILL_POOL_URL}) dan dipakai dari checkout repository. "
    "Cara memakainya ada di halaman panduan bagian Skill dan Utilities; "
    "cari dengan search_docs."
)


def _projects() -> dict[str, Path]:
    root = project_root()
    if root is None:
        return {}
    return {
        folder.name: folder
        for folder in sorted(root.iterdir())
        if folder.is_dir() and (folder / "README.md").is_file()
    }


def list_projects() -> str:
    """Boilerplate aplikasi yang dibangun di atas Zul, untuk ditiru di aplikasi baru.

    Baca satu boilerplate dengan read_project.
    """
    projects = _projects()
    if not projects:
        return (
            f"Boilerplate Zul tidak ikut ter-install di sini. Lihat {SITE_URL}.\n\n"
            f"{SKILL_POOL_NOTE}\n"
        )
    lines = ["# Boilerplate Zul", ""]
    for name, folder in projects.items():
        lines.append(f"- `{name}`: {_first_paragraph(folder / 'README.md')}")
    lines += [
        "",
        "Baca dengan read_project(project), lalu read_project(project, path).",
        "",
        "## Skill pool",
        "",
        SKILL_POOL_NOTE,
    ]
    return "\n".join(lines) + "\n"


def read_project(project: str, path: str = "") -> str:
    """README dan daftar file sebuah boilerplate, atau isi satu file di dalamnya.

    `path` relatif terhadap folder boilerplate, misalnya
    `src/cctv/pipeline.py` atau `configs/base.yaml`.
    """
    projects = _projects()
    if project not in projects:
        known = ", ".join(projects) or "tidak ada"
        raise RequestError(
            f"Boilerplate '{project}' tidak ada. Yang tersedia: {known}."
        )
    folder = projects[project].resolve()
    if not path:
        files = [
            item.relative_to(folder).as_posix()
            for item in sorted(folder.rglob("*"))
            if item.is_file() and _readable(item.relative_to(folder).parts)
        ]
        readme = (folder / "README.md").read_text(encoding="utf-8")
        listing = "\n".join(f"- `{name}`" for name in files)
        return f"{readme.rstrip()}\n\n## File\n\n{listing}\n"
    target = (folder / path).resolve()
    inside = target.is_relative_to(folder)
    if (
        not inside
        or not target.is_file()
        or not _readable(target.relative_to(folder).parts)
    ):
        raise RequestError(
            f"File '{path}' tidak ada di boilerplate '{project}'. "
            f"Daftar filenya ada di read_project('{project}')."
        )
    language = FENCE_LANGUAGES.get(target.suffix, "")
    body = target.read_text(encoding="utf-8")
    return f"# {project}/{path}\n\n```{language}\n{body.rstrip()}\n```\n"


def _readable(parts: tuple[str, ...]) -> bool:
    # File rahasia seperti .env dan folder video atau keluaran tidak dibaca.
    hidden = any(p.startswith(".") and p not in READABLE_DOTFILES for p in parts)
    return not hidden and not SKIPPED_PROJECT_PARTS & set(parts)


def _first_paragraph(readme: Path) -> str:
    paragraphs = readme.read_text(encoding="utf-8").split("\n\n")
    text = next((p for p in paragraphs if p.strip() and not p.startswith("#")), "")
    return " ".join(text.split())


# --------------------------------------------------------------------------
# Aturan Gaya
# --------------------------------------------------------------------------
#
# Aturan diambil dari tempat yang sama dengan yang dibaca orang: docstring
# lapisan adapter dan halaman Berkontribusi. Begitu halamannya berubah,
# aturan yang dibaca code assistant ikut berubah juga tanpa disalin.
#

BUILDING_BLOCKS = """\
Setiap modul mengerjakan satu hal kecil yang bisa dirangkai, misalnya teks
di sudut frame, garis penghitung, atau timer. Jangan membuat kelas untuk satu
kasus, seperti "perhatian ke rak"; tunjukkan kasus itu sebagai rangkaian
fungsi yang sudah ada. Nama fungsi dan kelas bersifat umum, tanpa istilah
domain. Setiap nilai masuk lewat argumen, tanpa pengaturan global."""

LICENSE_RULES = """\
Zul berlisensi MIT. Jangan menambah library berlisensi AGPL atau GPL;
test_no_dependency_uses_an_agpl_license gagal jika ada. Library berlisensi
MIT, BSD, atau Apache 2.0 boleh dipakai, lewat adapter."""


def conventions() -> str:
    """Aturan menulis kode seperti Zul: fungsi kecil, adapter, docstring, komentar.

    Baca ini sebelum menulis atau mengubah kode di dalam Zul.
    """
    adapters = _docstring(PACKAGE_ROOT / "adapters" / "__init__.py")
    embedded = "\n".join(f"- `{name}`: {reason}" for name, reason in EMBEDDED.items())
    lines = [
        "# Cara menulis kode seperti Zul",
        "",
        "## Fungsi kecil, bukan use case",
        "",
        BUILDING_BLOCKS,
        "",
        "## Library pihak ketiga hanya lewat adapter",
        "",
        adapters,
        "",
        "Library yang boleh diimpor langsung di modul mana pun:",
        "",
        embedded,
        "",
    ]
    contributing = _pages().get("panduan/berkontribusi")
    if contributing is not None:
        text = contributing.read_text(encoding="utf-8")
        for heading in (
            "## Mengikuti gaya kode",
            "## Menulis komentar dan docstring",
            "### Mengikuti gaya penulisan",
            "## Yang boleh dan tidak boleh",
            "## Berkontribusi dengan bantuan AI",
        ):
            lines += [_section_text(text, heading), ""]
    else:
        lines += [
            "## Gaya kode",
            "",
            "Format dengan black dan ruff, panjang baris 88. Setiap modul diawali",
            "docstring dengan bagian Gunanya dan Cara pakai. Paragraf komentar",
            "berbentuk anak tangga; periksa dengan check_code.",
            "",
        ]
    lines += ["## Lisensi", "", LICENSE_RULES, ""]
    return "\n".join(lines)


def _section_text(markdown: str, heading: str) -> str:
    level = len(heading.split(" ")[0])
    lines = markdown.splitlines()
    start = lines.index(heading)
    end, in_code = len(lines), False
    for index in range(start + 1, len(lines)):
        line = lines[index]
        if line.lstrip().startswith("```"):
            in_code = not in_code
        marks = len(line) - len(line.lstrip("#"))
        if not in_code and HEADING.match(line) and marks <= level:
            end = index
            break
    return "\n".join(lines[start:end]).strip()


# --------------------------------------------------------------------------
# Memeriksa Kode Baru
# --------------------------------------------------------------------------
#
# Setiap jawaban menyebut apa saja yang diperiksa. Tanpa itu, "tidak ada
# masalah" untuk kode di luar Zul terbaca seolah docstring dan impornya
# juga sudah lolos, padahal keduanya hanya diperiksa di dalam Zul.
#

ALWAYS_CHECKED = "sintaks dan paragraf komentar anak tangga"
ZUL_CHECKED = (
    "docstring modul (`Gunanya:` dan `Cara pakai:`) dan library pihak ketiga "
    "yang diimpor di luar adapter"
)


def check_code(code: str, inside_zul: bool = True) -> str:
    """Periksa kode Python terhadap aturan Zul sebelum dipakai.

    Yang diperiksa: sintaks, bentuk anak tangga paragraf komentar, dan
    untuk modul di dalam Zul (`inside_zul`), docstring modul serta
    library pihak ketiga yang diimpor di luar adapter. Jawabannya selalu
    menyebut apa saja yang diperiksa.
    """
    try:
        tree = ast.parse(code)
    except SyntaxError as error:
        return f"Sintaks salah di baris {error.lineno}: {error.msg}"

    problems = []
    for finding in check_source(code):
        advice = (
            "Pakai baris berikut:\n"
            + "\n".join(f"    # {line}" for line in finding.folded)
            if finding.folded
            else "Ganti satu atau dua kata sampai bisa dilipat."
        )
        problems.append(f"Komentar belum anak tangga.\n{describe(finding)}\n{advice}")

    if inside_zul:
        doc = ast.get_docstring(tree) or ""
        for part in ("Gunanya:", "Cara pakai:"):
            if part not in doc:
                problems.append(f"Docstring modul belum punya bagian `{part}`.")
        owners = _adapter_owners()
        for library in sorted(_third_party_imports(tree)):
            adapter = owners.get(library)
            where = (
                f"Pakai fungsi dari `zul.adapters.{adapter}`, yang sudah membungkusnya."
                if adapter
                else "Buat adapter baru di zul/adapters/, dinamai sesuai library-nya."
            )
            problems.append(
                f"`{library}` diimpor langsung. Di dalam Zul, library pihak ketiga "
                f"hanya diimpor di adapter. {where}"
            )

    if inside_zul:
        checked = f"Diperiksa: {ALWAYS_CHECKED}, serta {ZUL_CHECKED}."
    else:
        checked = (
            f"Diperiksa: {ALWAYS_CHECKED}. Pemeriksaan {ZUL_CHECKED} hanya "
            "berjalan dengan inside_zul=true."
        )
    if not problems:
        return f"Tidak ada masalah. {checked}"
    numbered = "\n\n".join(f"{index}. {text}" for index, text in enumerate(problems, 1))
    return f"{numbered}\n\n{checked}"


def _adapter_owners() -> dict[str, str]:
    """Library pihak ketiga dan adapter yang mengimpornya, misalnya cv2 ke opencv."""
    owners = {}
    for path in sorted((PACKAGE_ROOT / "adapters").glob("*.py")):
        if path.stem == "__init__":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for library in _third_party_imports(tree) - {"numpy"}:
            owners.setdefault(library, path.stem)
    return owners


def _third_party_imports(tree: ast.AST) -> set[str]:
    roots = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name.partition(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            roots.add(node.module.partition(".")[0])
    allowed = set(sys.stdlib_module_names) | {"zul", "__future__"} | set(EMBEDDED)
    return roots - allowed
