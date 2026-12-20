"""Bagian dokumen induk yang membaca disk dan git.

Isinya tiga pekerjaan untuk build_handbook.py: membaca laporan HTML dan PDF
dari folder library, membandingkan commit yang dijelaskan halaman dengan
cabang repository-nya, dan menyalin versi halaman yang sudah di-commit ke
archive/ sebelum versi barunya ditulis. Hanya library standar Python.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

GIT_TIMEOUT_SECONDS = 60
SAFE_GIT_CONFIG = (
    "core.fsmonitor=false",
    f"core.hooksPath={os.devnull}",
    "log.showSignature=false",
    "protocol.ext.allow=never",
    "maintenance.auto=false",
)
RISKY_FETCH_KEY = re.compile(
    r"core\.(sshcommand|gitproxy|askpass|alternaterefscommand)"
    r"|credential\.(.+\.)?helper"
    r"|remote\..+\.(uploadpack|receivepack)"
    r"|protocol\..+"
)
SEARCH_CHARS = 3000
SNIPPET_CHARS = 200
DOCUMENT_SUFFIXES = (".html", ".htm", ".pdf")
SKIPPED_TAGS = {"script", "style", "svg", "template", "noscript"}
DATE_IN_PATH = re.compile(r"(?<!\d)(\d{4}-\d{2}(?:-\d{2})?)(?!\d)")
HASH_META = re.compile(r'<meta name="handbook-hash" content="([0-9a-f]{64})">')
AS_OF_META = re.compile(r'<meta name="handbook-as-of" content="(\d{4}-\d{2}-\d{2})">')
HEAD_TAG = re.compile(r"<head>", re.IGNORECASE)
BODY_TAG = re.compile(r"<body>", re.IGNORECASE)


# ---------------------------------------------------------------------------
# Git
# ---------------------------------------------------------------------------


def git_program(root: Path) -> str | None:
    """Path absolut program git dari folder di PATH, atau None jika tidak ada.

    Nama `git` saja tidak dipakai, karena di Windows nama itu juga dicari di
    folder kerja. Folder PATH yang relatif atau berada di dalam `root` juga
    dilewati, jadi git.exe yang ditaruh di folder dokumen tidak ikut jalan.
    """
    checked = root.resolve()
    names = ("git.exe",) if os.name == "nt" else ("git",)
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        if not folder or not os.path.isabs(folder):
            continue
        place = Path(folder).resolve()
        if place == checked or checked in place.parents:
            continue
        for name in names:
            program = place / name
            if program.is_file() and os.access(program, os.X_OK):
                return str(program)
    return None


def git(folder: Path, *args: str) -> subprocess.CompletedProcess | None:
    """Jalankan git di `folder`. None jika git tidak ada atau tidak bisa dijalankan.

    Setiap panggilan membawa SAFE_GIT_CONFIG lewat `-c`. Nilai dari baris
    perintah mengalahkan config repository, jadi repository yang disalin dari
    arsip tidak bisa menjalankan fsmonitor, hook, program verifikasi tanda
    tangan, transport ext::, atau maintenance otomatis.
    """
    program = git_program(folder)
    if program is None:
        return None
    settings = [part for item in SAFE_GIT_CONFIG for part in ("-c", item)]
    try:
        return subprocess.run(
            [program, *settings, "-C", str(folder), *args],
            capture_output=True,
            timeout=GIT_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None


def _text(done: subprocess.CompletedProcess) -> str:
    return done.stdout.decode("utf-8", "replace").strip()


def existing_parent(path: Path) -> Path:
    """Folder terdekat yang sudah ada: path itu sendiri atau salah satu induknya."""
    for place in (path, *path.parents):
        if place.is_dir():
            return place
    return path


def in_git(path: Path) -> bool:
    """True jika path, atau induk terdekat yang sudah ada, ada di repository git."""
    done = git(existing_parent(path), "rev-parse", "--is-inside-work-tree")
    return done is not None and done.returncode == 0 and _text(done) == "true"


def is_ignored(path: Path) -> bool | None:
    """True jika git mengabaikan path ini, None jika path di luar repository git."""
    place = existing_parent(path.parent)
    if not in_git(place):
        return None
    name = os.path.relpath(path, place).replace(os.sep, "/")
    done = git(place, "check-ignore", "-q", "--", name)
    return None if done is None else done.returncode == 0


def risky_config(folder: Path) -> list[str] | None:
    """Kunci config repository yang bisa menjalankan program saat git fetch.

    Yang dinilai hanya config lokal dan worktree, termasuk file yang di-include
    dari sana. Config global dan system milik pengguna tidak ikut dinilai.
    Kunci ini tidak bisa dinetralkan dengan `-c` tanpa mengubah config
    pengguna, jadi repository yang menyetelnya tidak di-fetch. None jika
    config tidak bisa dibaca.
    """
    done = git(
        folder, "config", "--list", "--show-scope", "--includes", "--name-only", "-z"
    )
    if done is None or done.returncode != 0:
        return None
    parts = done.stdout.decode("utf-8", "replace").split("\0")
    return [
        key
        for scope, key in zip(parts[::2], parts[1::2])
        if scope in ("local", "worktree") and RISKY_FETCH_KEY.fullmatch(key.lower())
    ]


def fetch_branch(folder: Path, branch: str) -> tuple[str, str]:
    """git fetch satu cabang dari origin, tanpa submodule.

    Hasilnya pasangan (reason, detail): ("", "") jika berhasil,
    ("unsafe-config", nama kunci) jika config repository bisa menjalankan
    program, dan ("no-fetch", "") jika fetch gagal.
    """
    risky = risky_config(folder)
    if risky is None:
        return "no-fetch", ""
    if risky:
        return "unsafe-config", ", ".join(risky)
    done = git(folder, "fetch", "--quiet", "--no-recurse-submodules", "origin", branch)
    if done is None or done.returncode != 0:
        return "no-fetch", ""
    return "", ""


# ---------------------------------------------------------------------------
# Umur halaman
# ---------------------------------------------------------------------------


@dataclass
class Freshness:
    """Hasil membandingkan commit yang dijelaskan halaman dengan cabangnya."""

    repo: str
    commit: str
    paths: list[str]
    ref: str
    state: str = "unknown"
    newer: int = 0
    reason: str = ""
    detail: str = ""


def describes(page: dict) -> list[dict]:
    """Isian describes halaman selalu sebagai daftar."""
    value = page.get("describes")
    if isinstance(value, dict):
        return [value]
    return value if isinstance(value, list) else []


def freshness(spec: dict, folder: Path, fetch: bool = False) -> dict[str, list]:
    """Untuk setiap halaman, daftar Freshness dari isian describes-nya.

    state berisi "current" jika tidak ada commit baru, "behind" jika ada
    commit baru (yang menyentuh paths, bila diisi), dan "unknown" beserta
    reason jika tidak bisa diperiksa: no-git, no-folder, no-commit, no-ref,
    no-fetch, atau unsafe-config.
    """
    repos = spec.get("repos") or {}
    fetched: dict[str, tuple[str, str]] = {}
    return {
        page["slug"]: [
            _compare(repos, item, folder, fetch, fetched) for item in describes(page)
        ]
        for page in spec["pages"]
    }


def _compare(repos: dict, item: dict, folder: Path, fetch: bool, fetched) -> Freshness:
    name = item["repo"]
    repo = repos[name]
    branch = repo.get("branch") or "main"
    found = Freshness(name, item["commit"], list(item.get("paths") or []), branch)
    place = (folder / repo["path"]).resolve()
    if not place.is_dir():
        found.reason = "no-folder"
        return found
    if git_program(place) is None:
        found.reason = "no-git"
        return found
    if fetch:
        if name not in fetched:
            fetched[name] = fetch_branch(place, branch)
        reason, detail = fetched[name]
        if reason:
            found.reason, found.detail = reason, detail
            return found
        found.ref = f"origin/{branch}"
    done = git(place, "rev-parse", "--verify", "--quiet", f"{found.commit}^{{commit}}")
    if done is None or done.returncode != 0:
        found.reason = "no-commit"
        return found
    done = git(place, "rev-parse", "--verify", "--quiet", f"{found.ref}^{{commit}}")
    if done is None or done.returncode != 0:
        found.reason = "no-ref"
        return found
    done = git(
        place, "rev-list", "--count", f"{found.commit}..{found.ref}", "--", *found.paths
    )
    if done is None or done.returncode != 0:
        found.reason = "no-ref"
        return found
    found.newer = int(_text(done) or 0)
    found.state = "behind" if found.newer else "current"
    return found


# ---------------------------------------------------------------------------
# Library laporan
# ---------------------------------------------------------------------------


@dataclass
class Document:
    """Satu laporan di library: file HTML atau PDF, dan PDF pasangannya."""

    title: str
    path: Path
    kind: str
    topic: str
    date: str = ""
    snippet: str = ""
    search: str = ""
    pdf: Path | None = None
    order: tuple = field(default=(), repr=False)


class _Reader(HTMLParser):
    """Mengambil judul, deskripsi, tanggal, paragraf pertama, dan teks halaman."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title = self.description = self.date = self.first = ""
        self.parts: list[str] = []
        self._skip = 0
        self._title = False
        self._paragraph: list[str] | None = None

    def handle_starttag(self, tag, attrs) -> None:
        values = dict(attrs)
        if tag in SKIPPED_TAGS:
            self._skip += 1
        elif tag == "title":
            self._title = True
        elif tag == "meta":
            name = (values.get("name") or "").lower()
            if name == "description":
                self.description = values.get("content") or ""
            elif name == "date":
                self.date = values.get("content") or ""
        elif tag == "p" and not self.first and self._paragraph is None:
            self._paragraph = []

    def handle_endtag(self, tag) -> None:
        if tag in SKIPPED_TAGS and self._skip:
            self._skip -= 1
        elif tag == "title":
            self._title = False
        elif tag == "p" and self._paragraph is not None:
            self.first = " ".join("".join(self._paragraph).split())
            self._paragraph = None

    def handle_data(self, data) -> None:
        if self._title:
            self.title += data
        elif not self._skip:
            self.parts.append(data)
            if self._paragraph is not None:
                self._paragraph.append(data)


def scan_library(
    folders: list[str], folder: Path, skip: set[Path]
) -> tuple[list[Document], list[str]]:
    """Laporan HTML dan PDF di folder-folder library, terbaru lebih dulu.

    Folder dan file yang namanya diawali titik dilewati, begitu juga path di
    `skip` dan isinya (halaman dokumen induk itu sendiri). PDF yang punya
    file HTML bernama sama di folder yang sama menjadi tautan di laporan
    HTML-nya. Mengembalikan daftar laporan dan folder yang tidak ditemukan.
    """
    found: list[Document] = []
    missing: list[str] = []
    for name in folders:
        root = (folder / name).resolve()
        if not root.is_dir():
            missing.append(name)
            continue
        found.extend(_scan(root, skip))
    found.sort(key=lambda doc: doc.order)
    return found, missing


def _scan(root: Path, skip: set[Path]) -> list[Document]:
    files = []
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if (
            not path.is_file()
            or path.suffix.lower() not in DOCUMENT_SUFFIXES
            or any(part.startswith(".") for part in relative.parts)
            or any(path == s or s in path.parents for s in skip)
        ):
            continue
        files.append(path)
    pages = {(p.parent, p.stem.lower()) for p in files if p.suffix.lower() != ".pdf"}
    documents = {}
    for path in files:
        key = (path.parent, path.stem.lower())
        if path.suffix.lower() == ".pdf" and key in pages:
            continue
        documents[key] = _document(path, root)
    for path in files:
        key = (path.parent, path.stem.lower())
        if path.suffix.lower() == ".pdf" and documents[key].path != path:
            documents[key].pdf = path
    return list(documents.values())


def _document(path: Path, root: Path) -> Document:
    relative = path.relative_to(root).as_posix()
    topic = path.parent.relative_to(root).as_posix()
    topic = root.name if topic == "." else topic
    dated = DATE_IN_PATH.search(relative)
    if path.suffix.lower() == ".pdf":
        title = path.stem.replace("-", " ").replace("_", " ").strip() or path.name
        title = title[:1].upper() + title[1:]
        doc = Document(title, path, "PDF", topic, dated.group(1) if dated else "")
        doc.search = f"{title} {topic} {relative}".lower()
    else:
        reader = _Reader()
        reader.feed(path.read_text(encoding="utf-8", errors="replace"))
        text = " ".join(" ".join(reader.parts).split())
        title = " ".join(reader.title.split()) or path.stem
        date = reader.date.strip()[:10] or (dated.group(1) if dated else "")
        snippet = _short(" ".join(reader.description.split()) or reader.first)
        doc = Document(title, path, "HTML", topic, date, snippet)
        doc.search = " ".join([title, topic, text[:SEARCH_CHARS]]).lower()
    doc.order = (_negated(doc.date), doc.title.lower(), relative)
    return doc


def _short(text: str) -> str:
    if len(text) <= SNIPPET_CHARS:
        return text
    cut = text[:SNIPPET_CHARS].rsplit(" ", 1)[0]
    return f"{cut} ..."


def _negated(date: str) -> tuple:
    """Kunci urutan supaya tanggal terbaru di depan dan yang tanpa tanggal di akhir."""
    if not date:
        return (1,)
    return (0, *(-int(piece) for piece in date.split("-")))


# ---------------------------------------------------------------------------
# Arsip versi lama
# ---------------------------------------------------------------------------


def read_versions(out: Path) -> dict[str, list[dict]]:
    """Isi archive/versions.json: slug halaman ke daftar versi, terbaru lebih dulu."""
    path = out / "archive" / "versions.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {
        slug: [entry for entry in entries if _version(entry)]
        for slug, entries in data.items()
        if isinstance(entries, list)
    }


def _version(entry) -> bool:
    keys = ("as_of", "hash", "file")
    return isinstance(entry, dict) and all(isinstance(entry.get(k), str) for k in keys)


def archive(out: Path, pages: list[dict], hashes: dict[str, str]) -> list[Path]:
    """Salin versi halaman yang sudah di-commit jika isinya berbeda dari versi baru.

    Yang disalin hanya versi di HEAD, jadi build berulang sebelum commit
    tidak menambah arsip. Setiap salinan mendapat <base> ke folder dokumen
    induk dan tanda bahwa itu versi lama. Mengembalikan file yang ditulis.
    """
    if not in_git(out):
        return []
    versions = read_versions(out)
    written = []
    place = existing_parent(out)
    for page in pages:
        slug = page["slug"]
        name = os.path.relpath(out / f"{slug}.html", place).replace(os.sep, "/")
        done = git(place, "show", f"HEAD:./{name}")
        if done is None or done.returncode != 0:
            continue
        old = done.stdout.decode("utf-8", "replace")
        found = HASH_META.search(old)
        entries = versions.setdefault(slug, [])
        if (
            not found
            or found.group(1) == hashes[slug]
            or any(entry.get("hash") == found.group(1) for entry in entries)
        ):
            continue
        dated = AS_OF_META.search(old)
        as_of = dated.group(1) if dated else "undated"
        file = f"archive/{slug}/{as_of}-{found.group(1)[:8]}.html"
        target = out / file
        target.parent.mkdir(parents=True, exist_ok=True)
        write(target, _archived(old, slug, as_of))
        entries.append({"as_of": as_of, "hash": found.group(1), "file": file})
        entries.sort(key=lambda entry: entry["as_of"], reverse=True)
        written.append(target)
    if written:
        path = out / "archive" / "versions.json"
        kept = {slug: entries for slug, entries in versions.items() if entries}
        write(path, json.dumps(kept, ensure_ascii=False, indent=2) + "\n")
        written.append(path)
    return written


def _archived(old: str, slug: str, as_of: str) -> str:
    banner = (
        '<p style="border:2px solid #c98a2a;border-radius:10px;padding:10px 16px;'
        'margin:12px 0">This is an archived version of this page, as of '
        f'{as_of}. <a href="{slug}.html">Open the current version</a>.</p>'
    )
    text = HEAD_TAG.sub('<head><base href="../../">', old, count=1)
    return BODY_TAG.sub(f"<body>{banner}", text, count=1)


def write(path: Path, text: str) -> None:
    """Tulis teks UTF-8 dengan akhir baris \\n di semua sistem operasi."""
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
