"""Tests without a browser or network for scripts/build_handbook.py and its helpers.

python -m pytest framework/agentic/utilities/dokumen_induk/tests -q -p no:cacheprovider

Tests that need git create throwaway repositories under tmp_path and are
skipped when git is not installed.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
sys.path.insert(0, str(SKILL.parent.parent))
import build_handbook as bh  # noqa: E402
import handbook_diagrams as hd  # noqa: E402
import handbook_library as hl  # noqa: E402
from utilities.dokumen_induk import dokumen_induk_skill as skill  # noqa: E402

EXAMPLE = SKILL / "contoh" / "handbook.json"
GIT = hl.git_program(SKILL)
needs_git = pytest.mark.skipif(GIT is None, reason="git is not installed")


def example() -> dict:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def page(**changes) -> dict:
    found = {
        "slug": "overview",
        "title": "What the system does",
        "lead": "This page explains what the system does.",
        "summary": ["It books plots.", "It sends reminders."],
        "sections": [{"title": "Parts", "blocks": [{"p": "Four parts do the work."}]}],
        "history": [{"date": "2026-12-20", "change": "First version."}],
    }
    found.update(changes)
    return found


def spec(*pages, **changes) -> dict:
    found = {"title": "Test handbook", "as_of": "2026-12-20", "pages": list(pages)}
    if not found["pages"]:
        found["pages"] = [page()]
    found.update(changes)
    return found


def with_block(block: dict, **changes) -> dict:
    return spec(page(sections=[{"title": "Parts", "blocks": [block]}]), **changes)


def problems(data, folder: Path = SKILL / "contoh"):
    return bh.check_spec(data, folder)


def build(data, folder: Path, out: Path) -> bh.Plan:
    plan = bh.prepare(data, folder, out)
    assert plan.errors == []
    bh.write_site(plan)
    return plan


def run_git(folder: Path, *args: str) -> str:
    done = subprocess.run(
        [
            GIT,
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "-c",
            "commit.gpgsign=false",
            "-c",
            "init.defaultBranch=main",
            "-C",
            str(folder),
            *args,
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return done.stdout.strip()


def commit_all(folder: Path, message: str) -> str:
    run_git(folder, "add", "-A")
    run_git(folder, "commit", "-q", "-m", message)
    return run_git(folder, "rev-parse", "HEAD")


def new_repo(folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    run_git(folder, "init", "-q")
    return folder


# ---------------------------------------------------------------------------
# Example
# ---------------------------------------------------------------------------


def test_the_example_passes_without_warnings():
    assert problems(example()) == ([], [])


def test_the_example_builds_every_page(tmp_path):
    plan = bh.prepare(example(), EXAMPLE.parent, tmp_path)
    written = {path.relative_to(tmp_path).as_posix() for path in bh.write_site(plan)}

    assert plan.errors == []
    assert all("repository git" in warning for warning in plan.warnings)
    assert written == {
        "index.html",
        "glossary.html",
        "overview.html",
        "booking-flow.html",
        "reminders.html",
        "on-call.html",
        "media/plot-map.html",
    }


# ---------------------------------------------------------------------------
# One page
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def site(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("site")
    build(example(), EXAMPLE.parent, out)
    return out


def read(site: Path, name: str) -> str:
    return (site / name).read_text(encoding="utf-8")


def cover_of(text: str) -> str:
    return text[text.index('<header class="dk-cover">') : text.index("</header>")]


def chips_of(cover: str) -> list[str]:
    return re.findall(r'<span class="dk-chip[^"]*">([^<]+)</span>', cover)


def test_a_page_reads_in_the_fixed_order(site):
    text = read(site, "overview.html")
    marks = [
        '<nav class="top"',
        '<header class="dk-cover">',
        '<p class="dk-ck"><span>Page 1 of 4</span><span>Start here</span></p>',
        '<h1 class="dk-h">What Tanam Kota does and what runs it</h1>',
        '<p class="dk-sub">This page explains',
        '<nav class="dk-toc" aria-label="Contents">',
        '<h2 id="short">In short</h2>',
        '<nav class="path" aria-label="Read in this order">',
        "<summary>About this page: date, sources, how current it is</summary>",
        '<section id="s-1"><h2>1. What gardeners can do</h2>',
        '<section id="s-2"><h2>2. The parts of the system</h2>',
        '<section id="appendix"><h2>A. Earlier versions and references</h2>',
        "<h3>A.1 Earlier versions of this page</h3>",
        "<h3>A.2 Earlier documents and pictures</h3>",
        '<section id="history"><h2>Change history</h2>',
        '<nav class="pager"',
        '<p class="foot">Built by build_handbook.py',
    ]
    places = [text.index(mark) for mark in marks]
    assert places == sorted(places)
    assert text.count("<h1") == 1


def test_the_cover_names_the_page_date_and_what_it_holds(site):
    cover = cover_of(read(site, "overview.html"))

    assert chips_of(cover) == ["As of 2026-12-20", "2 sections", "3 words explained"]
    assert '<span class="dk-chip">As of 2026-12-20</span>' in cover


def test_the_contents_link_every_heading_of_the_page_in_order(site):
    text = read(site, "overview.html")

    links = re.findall(r'<li><a href="#([^"]+)">([^<]+)</a></li>', cover_of(text))
    assert links == [
        ("s-1", "1. What gardeners can do"),
        ("s-2", "2. The parts of the system"),
        ("appendix", "A. Earlier versions and references"),
        ("history", "Change history"),
    ]
    places = [text.index(f'id="{anchor}"') for anchor, _ in links]
    assert places == sorted(places)


def test_a_short_page_gets_a_short_cover(tmp_path):
    build(spec(page(history=[])), tmp_path, tmp_path / "out")
    cover = cover_of((tmp_path / "out" / "overview.html").read_text(encoding="utf-8"))

    assert '<p class="dk-ck"><span>Page 1 of 1</span></p>' in cover
    assert chips_of(cover) == ["As of 2026-12-20", "1 section"]
    assert re.findall(r'href="#([^"]+)"', cover) == ["s-1"]


def test_every_cover_link_lands_on_a_heading_of_its_own_page(site):
    for name in ("index.html", "glossary.html", "overview.html", "booking-flow.html"):
        text = read(site, name)
        for anchor in re.findall(r'href="#([^"]+)"', cover_of(text)):
            assert re.search(f'<section id="{anchor}"[^>]*><h2', text), (name, anchor)


def test_cover_text_is_escaped(tmp_path):
    data = spec(
        page(
            title="<i>Title</i>",
            group="<u>Group</u>",
            sections=[{"title": "<s>Parts</s>", "blocks": [{"p": "Text."}]}],
        )
    )
    build(data, tmp_path, tmp_path / "out")
    cover = cover_of((tmp_path / "out" / "overview.html").read_text(encoding="utf-8"))

    assert "<i>" not in cover and "<u>" not in cover and "<s>" not in cover
    assert '<h1 class="dk-h">&lt;i&gt;Title&lt;/i&gt;</h1>' in cover
    assert "<span>&lt;u&gt;Group&lt;/u&gt;</span>" in cover
    assert '<a href="#s-1">1. &lt;s&gt;Parts&lt;/s&gt;</a>' in cover


def test_the_deck_colors_apply_in_light_mode_and_print_and_the_cover_always():
    css = bh.CSS
    light = "@media (prefers-color-scheme:light),print{"
    deck = css[css.index(light) :]

    assert "background:#f4f4f8" in deck and "figure{background:#fff" in deck
    assert css.index(".dk-cover{") < css.index(light)
    assert css.index(bh.DECK_CSS) > css.index(bh.simulator.STYLE)
    assert "@media (prefers-color-scheme:dark)" not in css[css.index(".dk-cover{") :]
    assert "@media print{html,body{background:#fff}.dk-cover{break-after:page" in css


def test_the_top_bar_pager_and_search_box_stay_off_paper():
    css = bh.CSS
    hidden = css.rindex("@media print{.top,.pager,.find{display:none}}")

    assert hidden > css.index(".top{display:flex")
    assert hidden > css.index(".pager{display:flex")


def test_the_contents_card_is_never_cut():
    assert "max-height" not in bh.DECK_CSS and "overflow" not in bh.DECK_CSS


def test_table_headers_keep_their_letters_so_units_stay_readable():
    assert "text-transform:uppercase" not in bh.DECK_LIGHT


def test_the_reading_path_links_each_section_then_the_appendix(site):
    text = read(site, "overview.html")
    path = text[
        text.index('<nav class="path"') : text.index(
            "</nav>", text.index('<nav class="path"')
        )
    ]

    assert re.findall(r'href="#([^"]+)"', path) == ["s-1", "s-2", "appendix"]
    assert "<b>2</b> The parts of the system</a>" in path


def test_the_folded_details_name_date_scope_sources_and_words(site):
    text = read(site, "overview.html")
    about = text[text.index('<details class="about">') : text.index("</details>")]

    for fact in ("As of", "Scope", "Written from", "Sources", "Words"):
        assert f"<dt>{fact}</dt>" in about
    assert "Not linked to a commit." in about
    assert (
        '<a href="glossary.html#g-overview">3 words explained in the glossary</a>'
        in about
    )


def test_the_pager_and_top_bar_link_the_neighbouring_pages(site):
    text = read(site, "booking-flow.html")

    assert '<span class="count">Page 2 of 4</span>' in text
    assert '<a rel="prev" href="overview.html"><span>Previous</span>' in text
    assert '<a rel="next" href="reminders.html"><span>Next</span>' in text


def test_pages_carry_their_hash_and_date_for_the_archive(site):
    text = read(site, "overview.html")

    assert (
        f'<meta name="handbook-hash" content="{bh.page_hash(example()["pages"][0])}">'
        in text
    )
    assert '<meta name="handbook-as-of" content="2026-12-20">' in text
    assert bh.GENERATOR in text


def test_live_numbers_name_their_source_and_reading_time(site):
    text = read(site, "booking-flow.html")

    assert (
        "Live numbers, read from the Booking API board, pod api-1 at 2026-12-19 08:30."
        in text
    )


def test_numeric_columns_are_right_aligned(site):
    text = read(site, "booking-flow.html")

    assert '<th scope="col" class="n">p95</th>' in text
    assert '<td class="n">380 ms</td>' in text


def test_figures_link_to_the_media_page(site):
    text = read(site, "overview.html")

    assert 'src="' in text and "plot-map.svg" in text
    assert '<a href="media/plot-map.html">About this picture</a>' in text


def test_text_is_escaped_and_unsafe_links_stay_text(tmp_path):
    data = with_block(
        {
            "p": "Click [here](javascript:alert(1)), [this](on-call.html#s-1) or [up](../a.html)."
        }
    )
    data["pages"][0]["title"] = "<script>alert(1)</script>"
    errors, warnings = problems(data)
    build(data, tmp_path, tmp_path / "out")
    text = (tmp_path / "out" / "overview.html").read_text(encoding="utf-8")

    assert errors == []
    assert any("tautan 'javascript:alert(1'" in warning for warning in warnings)
    assert '<h1 class="dk-h">&lt;script&gt;alert(1)&lt;/script&gt;</h1>' in text
    assert 'href="javascript' not in text
    assert '<a href="on-call.html#s-1">this</a>' in text
    assert '<a href="../a.html">up</a>' in text


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------


def test_missing_page_fields_are_named():
    errors, _ = problems(spec({"slug": "a"}))

    joined = "\n".join(errors)
    for field in (
        "pages[0].title",
        "pages[0].lead",
        "pages[0].summary",
        "pages[0].sections",
    ):
        assert field in joined


def test_top_level_title_date_and_pages_are_required():
    errors, _ = problems({"pages": []})

    assert errors == [
        "title: tulis judul dokumen induk.",
        "as_of: tulis tanggal YYYY-MM-DD, misalnya 2026-12-20.",
        'pages: tulis minimal satu halaman, misalnya {"slug": "overview", ...}.',
    ]


@pytest.mark.parametrize("slug", ["Overview", "index", "a/b", "-x"])
def test_bad_or_reserved_slugs_fail(slug):
    errors, _ = problems(spec(page(slug=slug)))

    assert any(error.startswith("pages[0].slug") for error in errors)


def test_two_pages_with_one_slug_fail():
    errors, _ = problems(spec(page(), page()))

    assert errors == ["pages[1].slug: 'overview' sudah dipakai."]


def test_a_lead_with_two_sentences_warns():
    _, warnings = problems(spec(page(lead="One sentence. Two sentences.")))

    assert warnings == ["pages[0].lead: tulis satu kalimat saja."]


def test_a_summary_outside_two_to_five_points_warns():
    _, warnings = problems(spec(page(summary=["Only one."])))

    assert warnings == ["pages[0].summary: ada 1 kalimat. Pakai 2 sampai 5 kalimat."]


def test_long_sentences_and_em_dashes_warn():
    long = " ".join(["word"] * 31) + "."
    _, warnings = problems(with_block({"list": [long, "Plots \u2014 and beds."]}))

    assert len(warnings) == 2
    assert warnings[0].startswith(
        "pages[0].sections[0].blocks[0].list[0]: satu kalimat berisi 31 kata"
    )
    assert "em dash" in warnings[1]


def test_a_page_without_history_warns():
    data = spec(page())
    del data["pages"][0]["history"]

    _, warnings = problems(data)

    assert warnings[0].startswith("pages[0].history: catat perubahan halaman")


def test_groups_that_are_not_next_to_each_other_warn():
    data = spec(
        page(slug="a", group="Start"),
        page(slug="b", group="Run"),
        page(slug="c", group="Start"),
    )

    _, warnings = problems(data)

    assert warnings == [
        (
            "pages[2].group: halaman grup 'Start' tidak berdampingan. Letakkan semua "
            "halaman satu grup berurutan."
        )
    ]


def every_place(value, path=()):
    """Path ke setiap nilai di dalam nilai JSON, termasuk nilai itu sendiri."""
    yield path
    if isinstance(value, dict):
        for key, item in value.items():
            yield from every_place(item, (*path, key))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from every_place(item, (*path, index))


def replaced(value, path, new):
    if not path:
        return new
    changed = list(value) if isinstance(value, list) else dict(value)
    changed[path[0]] = replaced(value[path[0]], path[1:], new)
    return changed


ODD_VALUES = [None, 10**400, float("nan"), "a\x00b", ["x"], {"x": 1}]


def test_odd_values_give_messages_instead_of_crashing(tmp_path, monkeypatch):
    monkeypatch.setattr(bh.library, "in_git", lambda path: True)
    data = example()
    built = 0

    for place in every_place(data):
        for odd in ODD_VALUES:
            changed = replaced(data, place, odd)
            plan = bh.prepare(changed, EXAMPLE.parent, tmp_path)
            if not plan.errors:
                hashes = {page["slug"]: bh.page_hash(page) for page in changed["pages"]}
                bh.render_site(plan, hashes, {})
                built += 1

    assert built > 0


def test_an_unknown_block_names_the_allowed_ones():
    errors, _ = problems(with_block({"chart": {}}))

    assert errors[0].startswith(
        "pages[0].sections[0].blocks[0]: satu blok berisi tepat satu kunci, salah satu dari p, list"
    )


# ---------------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------------


def table(columns, rows, **changes) -> dict:
    found = {
        "title": "Time per step, test of 2026-11-20",
        "columns": columns,
        "rows": rows,
    }
    found.update(changes)
    return {"table": found}


def test_a_table_with_more_than_four_columns_warns():
    _, warnings = problems(
        with_block(
            table(["A", "B", "C", "D", "E"], [["x", "1 ms", "2 ms", "3 ms", "y"]])
        )
    )

    assert warnings == [
        (
            "pages[0].sections[0].blocks[0].table.columns: ada 5 kolom. Pakai paling banyak "
            "4 kolom, satu pertanyaan per tabel. Pecah tabelnya, lalu tulis detailnya "
            "sebagai kalimat di bawah tabel."
        )
    ]


def test_numbers_without_a_unit_warn_once_per_table():
    rows = [[1, "A", 820, "0.91"], [2, "B", "95 ms", "≈ 0.88"]]

    _, warnings = problems(with_block(table(["#", "Name", "p95", "Score"], rows)))

    assert warnings == [
        (
            "pages[0].sections[0].blocks[0].table: 3 sel berisi angka tanpa satuan, "
            "misalnya rows[0] kolom 'p95' (820). Tulis satuannya di sel, misalnya '820 ms' "
            "atau '12 pods'. Skor 0 sampai 1 ditulis sebagai persen."
        )
    ]


@pytest.mark.parametrize(
    "cell", ["820 ms", "91.5%", "12 pods", "59 of 100", "2026-12-13", "13:05", "v1.2"]
)
def test_numbers_with_a_unit_dates_and_times_pass(cell):
    assert problems(with_block(table(["Name", "Value"], [["A", cell]]))) == ([], [])


def test_a_column_that_mixes_units_warns():
    rows = [["A", "820 ms"], ["B", "1.2 s"]]

    _, warnings = problems(with_block(table(["Name", "Time"], rows)))

    assert warnings == [
        (
            "pages[0].sections[0].blocks[0].table.columns 'Time': satuannya campur "
            "(ms, s). Pakai satu satuan dalam satu kolom."
        )
    ]


def test_a_table_without_a_title_warns():
    block = {"table": {"columns": ["Name", "Time"], "rows": [["A", "8 ms"]]}}

    _, warnings = problems(with_block(block))

    assert warnings[0].startswith(
        "pages[0].sections[0].blocks[0].table.title: tulis judul"
    )


def test_a_row_with_the_wrong_cell_count_fails():
    errors, _ = problems(with_block(table(["Name", "Time"], [["A"]])))

    assert errors == [
        (
            "pages[0].sections[0].blocks[0].table.rows[0]: harus berisi 2 sel, sama "
            "dengan jumlah kolom."
        )
    ]


@pytest.mark.parametrize(
    "live",
    [
        {"source": "board"},
        {"read_at": "2026-12-19 08:30"},
        {"source": "b", "read_at": "today"},
    ],
)
def test_live_numbers_need_a_source_and_a_reading_time(live):
    errors, _ = problems(
        with_block(table(["Name", "Time"], [["A", "8 ms"]], live=live))
    )

    assert errors[0].startswith("pages[0].sections[0].blocks[0].table.live:")


# ---------------------------------------------------------------------------
# Flow and topology
# ---------------------------------------------------------------------------


def flow(**changes) -> dict:
    found = {
        "title": "Traffic on Saturday morning",
        "unit": "per minute",
        "source": "the queue board, 2026-12-19 from 08:00 to 08:30",
        "nodes": [
            {"id": "web", "label": "Website", "col": 0, "row": 0},
            {"id": "api", "label": "Booking API", "col": 1, "row": 0},
            {"id": "queue", "label": "Reminder queue", "col": 2, "row": 0},
        ],
        "edges": [
            {"from": "web", "to": "api", "rate": 180, "label": "booking requests"},
            {"from": "api", "to": "queue", "rate": 12, "label": "messages"},
        ],
    }
    found.update(changes)
    return found


NODES = flow()["nodes"]
EDGES = flow()["edges"]


def changed(items: list, index: int, **changes) -> list:
    return [
        dict(item, **changes) if number == index else item
        for number, item in enumerate(items)
    ]


def built_page(block: dict, folder: Path) -> str:
    build(with_block(block), folder, folder / "out")
    return (folder / "out" / "overview.html").read_text(encoding="utf-8")


def drawing(text: str, name: str = "wide") -> str:
    start = text.index(f'<svg class="{name}"')
    return text[start : text.index("</svg>", start)]


def test_the_example_flow_lists_every_arrow_with_its_number(site):
    text = read(site, "booking-flow.html")
    start = text.index('<figure class="flow"')
    figure = text[start : text.index("</figure>", start)]

    assert figure.count('<g class="edge"') == 10
    assert drawing(figure).count('<g class="badge">') == 5
    assert (
        "<li><b>Reminder queue → Reminder workers</b>: messages taken to send, "
        "12 per minute.</li>"
    ) in figure
    assert "Numbers from the Booking API board for all 3 pods" in figure
    assert '<button type="button" class="play" hidden>Pause</button>' in figure
    assert text.count("prefers-reduced-motion") == 1
    assert "prefers-reduced-motion" not in read(site, "reminders.html")


def test_busier_arrows_get_thicker_lines_and_more_dots(tmp_path):
    busy, quiet = re.findall(
        r'<g class="edge".*?</g>', drawing(built_page({"flow": flow()}, tmp_path))
    )

    def width(edge: str) -> float:
        return float(re.search(r'stroke-width="([\d.]+)"', edge).group(1))

    assert width(busy) > width(quiet)
    assert busy.count('class="dot"') > quiet.count('class="dot"') >= 1


def test_an_arrow_without_traffic_has_no_dots(tmp_path):
    edges = [{"from": "web", "to": "api", "rate": 0, "label": "nothing yet"}]
    wide = drawing(built_page({"flow": flow(edges=edges)}, tmp_path))

    assert 'class="dot"' not in wide
    assert 'stroke-width="1.5"' in wide


def test_two_way_arrows_sit_side_by_side_outside_the_boxes(tmp_path):
    edges = [
        {"from": "web", "to": "api", "rate": 5, "label": "requests"},
        {"from": "api", "to": "web", "rate": 5, "label": "answers"},
    ]
    wide = drawing(built_page({"flow": flow(edges=edges)}, tmp_path))
    (x1, y1, x2, y2), (u1, v1, u2, v2) = [
        tuple(map(float, line.split()))
        for line in re.findall(r'data-line="([^"]+)"', wide)
    ]
    left, right = hd.CELL_W / 2, hd.CELL_W * 1.5

    assert y1 == y2 and v1 == v2 and abs(y1 - v1) == 2 * hd.OFFSET
    assert x1 < x2 and u1 > u2
    assert x1 > left + hd.BOX_W / 2 and x2 < right - hd.BOX_W / 2


def test_only_flows_wider_than_tall_get_a_tall_drawing_too(tmp_path):
    column = flow(
        nodes=[dict(node, col=0, row=index) for index, node in enumerate(NODES)]
    )
    data = spec(
        page(
            sections=[
                {"title": "Parts", "blocks": [{"flow": flow()}, {"flow": column}]}
            ]
        )
    )
    build(data, tmp_path, tmp_path / "out")
    text = (tmp_path / "out" / "overview.html").read_text(encoding="utf-8")
    first, second = text.split('<figure class="flow"')[1:]
    markers = re.findall(r'<marker id="([^"]+)"', text)

    assert '<svg class="tall"' in first and '<svg class="tall"' not in second
    assert text.count("@container") == 1
    assert len(markers) == len(set(markers)) == 6
    assert text.count(hd.FLOW_SCRIPT) == 1


def test_flow_labels_are_escaped(tmp_path):
    text = built_page(
        {
            "flow": flow(
                title="<i>Saturday</i>", nodes=changed(NODES, 0, label="<i>Web</i>")
            )
        },
        tmp_path,
    )

    assert "<i>" not in text
    assert "&lt;i&gt;Web&lt;/i&gt;" in text
    assert "&lt;i&gt;Saturday&lt;/i&gt;" in text


def test_labels_wrap_at_spaces():
    assert hd.wrap("Booking API") == ["Booking API"]
    assert hd.wrap("Reminder queue for every garden") == [
        "Reminder queue",
        "for every garden",
    ]


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"unit": ""}, "unit: tulis satuan rate"),
        ({"unit": "messages per minute per pod"}, "unit: paling banyak 20 huruf"),
        ({"source": None}, "source: tulis asal angka rate"),
        ({"nodes": NODES[:1]}, "nodes: tulis 2 sampai 12 komponen"),
        ({"nodes": changed(NODES, 0, id="Web")}, "id: pakai huruf kecil"),
        ({"nodes": changed(NODES, 1, id="web")}, "'web' sudah dipakai"),
        ({"nodes": changed(NODES, 1, col=0)}, "col 0 dan row 0 sudah dipakai"),
        ({"nodes": changed(NODES, 0, col=6)}, "bilangan bulat 0 sampai 5"),
        ({"nodes": changed(NODES, 0, row=True)}, "bilangan bulat 0 sampai 5"),
        ({"nodes": changed(NODES, 0, label="Supercalifragilistic")}, "muat di 3 baris"),
        (
            {
                "nodes": changed(
                    NODES,
                    0,
                    label="Reminder worker that sends every confirmation email",
                )
            },
            "muat di 3 baris",
        ),
        ({"edges": []}, "edges: tulis minimal satu panah"),
        ({"edges": changed(EDGES, 0, to="db")}, "from dan to harus id komponen"),
        ({"edges": changed(EDGES, 0, to="web")}, "dua komponen yang berbeda"),
        ({"edges": [*EDGES, EDGES[0]]}, "panah dari web ke api sudah ada"),
        ({"edges": changed(EDGES, 0, rate=-1)}, "rate: tulis angka yang diukur"),
        ({"edges": changed(EDGES, 0, rate=True)}, "rate: tulis angka yang diukur"),
        ({"edges": changed(EDGES, 0, rate="180")}, "rate: tulis angka yang diukur"),
        ({"edges": changed(EDGES, 0, label="")}, "tulis apa yang lewat di panah ini"),
    ],
)
def test_flow_problems_are_named(changes, message):
    errors, _ = problems(with_block({"flow": flow(**changes)}))

    assert any(message in error for error in errors), errors


def topology(**changes) -> dict:
    found = {
        "title": "What runs in production",
        "source": "deploy/production.yaml, read on 2026-12-19",
        "tiers": [
            {"name": "API", "items": [{"label": "Booking API pod", "count": 3}]},
            {
                "name": "Jobs",
                "items": [
                    {"label": "Reminder worker", "count": 20, "note": "One per garden."}
                ],
            },
        ],
    }
    found.update(changes)
    return found


def test_the_topology_draws_one_square_per_copy_up_to_twelve(tmp_path):
    text = built_page({"topology": topology()}, tmp_path)
    api, jobs = re.findall(
        r'<span class="sqs" aria-hidden="true">(.*?)</span><b>', text
    )

    assert api.count('class="sq"') == 3 and "more" not in api
    assert jobs.count('class="sq"') == 12 and '<span class="more">+8</span>' in jobs
    assert "<b>20 × Reminder worker</b>" in text
    assert '<span class="what">One per garden.</span>' in text
    assert "Source: deploy/production.yaml, read on 2026-12-19." in text


def test_a_topology_without_a_source_warns_and_shows_no_source_line(tmp_path):
    data = topology(source=None)
    errors, warnings = problems(with_block({"topology": data}))
    text = built_page({"topology": data}, tmp_path)

    assert errors == []
    assert any(
        "topology.source: tulis asal daftar ini" in warning for warning in warnings
    )
    assert "Source:" not in text


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"title": ""}, "title: tulis judul gambar"),
        ({"source": ""}, "source: harus berupa teks"),
        ({"tiers": []}, "tiers: tulis 1 sampai 8 lapisan"),
        (
            {"tiers": [{"name": "", "items": [{"label": "pod", "count": 1}]}]},
            "nama lapisan",
        ),
        (
            {"tiers": [{"name": "API", "items": []}]},
            "items: tulis 1 sampai 12 komponen",
        ),
        (
            {"tiers": [{"name": "API", "items": [{"count": 1}]}]},
            "label: tulis nama komponen",
        ),
        (
            {"tiers": [{"name": "API", "items": [{"label": "pod", "count": 0}]}]},
            "count: tulis jumlah salinan",
        ),
        (
            {"tiers": [{"name": "API", "items": [{"label": "pod", "count": 1.5}]}]},
            "count: tulis jumlah salinan",
        ),
        (
            {
                "tiers": [
                    {"name": "API", "items": [{"label": "pod", "count": 1, "note": ""}]}
                ]
            },
            "note: harus berupa teks",
        ),
    ],
)
def test_topology_problems_are_named(changes, message):
    errors, _ = problems(with_block({"topology": topology(**changes)}))

    assert any(message in error for error in errors), errors


def test_flow_and_topology_words_are_searchable(site):
    text = read(site, "index.html")

    assert "messages taken to send" in text
    assert "holds the reminder queue" in text


# ---------------------------------------------------------------------------
# Media, references and the library
# ---------------------------------------------------------------------------


def media(**changes) -> dict:
    found = {
        "slug": "map",
        "file": "pictures/plot-map.svg",
        "title": "Plot map",
        "purpose": "Shows the plots.",
        "visible": "Twelve plots.",
        "used_when": "When plots change.",
    }
    found.update(changes)
    return found


@pytest.mark.parametrize(
    ("file", "message"),
    [
        ("../handbook.json", "tanpa keluar lewat '..'"),
        ("C:/Windows/win.ini", "bukan path absolut"),
        ("pictures/missing.png", "tidak ditemukan"),
        ("handbook.json", "pakai file"),
    ],
)
def test_media_files_stay_inside_the_folder_and_exist(file, message):
    errors, _ = problems(spec(media=[media(file=file)]))

    assert len(errors) == 1 and message in errors[0]


def test_media_needs_purpose_what_is_visible_and_when_it_is_used():
    errors, _ = problems(spec(media=[media(purpose="", visible=" ", used_when=None)]))

    assert [error.split(":")[0] for error in errors] == [
        "media[0].purpose",
        "media[0].visible",
        "media[0].used_when",
    ]


def test_a_figure_must_name_a_known_media_item():
    errors, _ = problems(with_block({"figure": {"media": "nothing"}}))

    assert errors[0].startswith("pages[0].sections[0].blocks[0].figure.media:")


@pytest.mark.parametrize(
    ("reference", "message"),
    [
        (
            {"title": "Old map", "file": "pictures/plot-map.svg"},
            "Gambar dan video didaftarkan",
        ),
        ({"title": "Old", "media": "nothing"}, "tidak ada di daftar media"),
        ({"title": "Old", "url": "ftp://example.invalid/x"}, "https://"),
        (
            {
                "title": "Old",
                "file": "reports/x.html",
                "url": "https://example.invalid",
            },
            "tepat satu",
        ),
    ],
)
def test_references_are_html_pdf_media_or_web_pages(reference, message):
    errors, _ = problems(spec(page(references=[reference])))

    assert len(errors) == 1 and message in errors[0]


def test_team_library_folders_stay_inside_the_handbook_folder():
    errors, _ = problems(spec(library={"team": ["../.."], "local": ["../../.."]}))

    assert errors == [
        (
            "library.team[0]: folder laporan tim harus berada di dalam folder "
            "handbook.json. Laporan di luar folder itu masuk ke library.local."
        )
    ]


def write_html(path: Path, title: str, body: str, date: str = "") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    meta = f'<meta name="date" content="{date}">' if date else ""
    path.write_text(
        f"<html><head>{meta}<title>{title}</title><style>p{{}}</style></head>"
        f"<body><nav>Menu</nav><p>{body}</p><script>var secret = 1;</script></body></html>",
        encoding="utf-8",
    )


def test_the_library_lists_html_and_pdf_only_newest_first(tmp_path):
    root = tmp_path / "reports"
    write_html(
        root / "2026-11-01-load" / "report.html",
        "Load test",
        "Three pods.",
        "2026-11-01",
    )
    (root / "2026-11-01-load" / "report.pdf").write_bytes(b"%PDF-1.4")
    write_html(
        root / "2026-12-05-delay" / "report.html",
        "Late reminders",
        "One worker stopped.",
    )
    (root / "notes" / "summary-2026-10.pdf").parent.mkdir(parents=True)
    (root / "notes" / "summary-2026-10.pdf").write_bytes(b"%PDF-1.4")
    (root / "notes" / "todo.md").write_text("# todo", encoding="utf-8")
    (root / "notes" / "photo.png").write_bytes(b"png")
    write_html(root / ".drafts" / "draft.html", "Draft", "Not ready.")

    documents, missing = hl.scan_library(["reports", "gone"], tmp_path, set())

    assert missing == ["gone"]
    assert [(d.title, d.kind, d.date) for d in documents] == [
        ("Late reminders", "HTML", "2026-12-05"),
        ("Load test", "HTML", "2026-11-01"),
        ("Summary 2026 10", "PDF", "2026-10"),
    ]
    assert documents[1].pdf == root / "2026-11-01-load" / "report.pdf"
    assert documents[0].topic == "2026-12-05-delay"


def test_library_search_text_has_the_body_but_not_scripts(tmp_path):
    write_html(tmp_path / "r" / "a.html", "Load test", "Three pods took 240 bookings.")

    documents, _ = hl.scan_library(["r"], tmp_path, set())

    assert "three pods took 240 bookings" in documents[0].search
    assert "secret" not in documents[0].search
    assert documents[0].snippet == "Three pods took 240 bookings."


def test_personal_reports_only_go_to_the_local_index(tmp_path):
    write_html(tmp_path / "reports" / "a.html", "Team report", "Shared.")
    write_html(tmp_path / "mine" / "b.html", "My own notes", "Private.")
    data = spec(library={"team": ["reports"], "local": ["mine"]})

    build(data, tmp_path, tmp_path / "out")
    shared = (tmp_path / "out" / "index.html").read_text(encoding="utf-8")
    local = (tmp_path / "out" / "index-local.html").read_text(encoding="utf-8")

    assert "Team report" in shared and "My own notes" not in shared
    assert "Team report" in local and "My own notes" in local
    assert "keep index-local.html out of git" in local
    assert "1 report" in chips_of(cover_of(shared))
    assert "2 reports" in chips_of(cover_of(local))
    assert "<span>Handbook</span><span>Local copy</span>" in cover_of(local)


@needs_git
def test_the_local_index_must_be_ignored_by_git(tmp_path):
    new_repo(tmp_path)
    write_html(tmp_path / "mine" / "b.html", "My own notes", "Private.")
    data = spec(library={"local": ["mine"]})

    before = bh.prepare(data, tmp_path).warnings
    (tmp_path / ".gitignore").write_text("index-local.html\n", encoding="utf-8")
    after = bh.prepare(data, tmp_path).warnings

    assert any(w.startswith("index-local.html belum ada di .gitignore") for w in before)
    assert not any("gitignore" in w for w in after)


# ---------------------------------------------------------------------------
# Index, glossary and media pages
# ---------------------------------------------------------------------------


def test_the_index_lists_pages_in_order_with_their_groups(site):
    text = read(site, "index.html")
    titles = re.findall(r'<span class="num">(\d+)</span>([^<]+)</a>', text)

    assert titles == [
        ("1", "What Tanam Kota does and what runs it"),
        ("2", "How a plot booking moves through the system"),
        ("3", "How reminder messages are sent"),
        ("4", "What to check when bookings slow down"),
    ]
    assert text.index("<h3>Start here</h3>") < text.index("<h3>How it works</h3>")
    assert '<input id="find" type="search"' in text


def test_the_index_counts_pages_and_reports(site, tmp_path):
    build(spec(), tmp_path, tmp_path / "out")
    one = (tmp_path / "out" / "index.html").read_text(encoding="utf-8")

    assert chips_of(cover_of(one)) == ["As of 2026-12-20", "1 page", "0 reports"]
    assert chips_of(cover_of(read(site, "index.html"))) == [
        "As of 2026-12-20",
        "4 pages",
        "2 reports",
        "1 picture",
        "10 words",
    ]


def test_the_index_cover_lists_its_parts(site):
    cover = cover_of(read(site, "index.html"))

    assert '<p class="dk-ck"><span>Handbook</span></p>' in cover
    assert '<h1 class="dk-h">Tanam Kota system handbook</h1>' in cover
    assert '<p class="dk-sub">How the Tanam Kota plot-booking system works' in cover
    links = re.findall(r'href="#([^"]+)"', cover)
    assert links == ["pages", "reports", "media", "words"]


def test_the_index_lists_reports_with_searchable_text(site):
    text = read(site, "index.html")

    assert "Reminders were up to 3 hours late on 6 December</a>" in text
    assert re.search(
        r'data-search="[^"]*the worker stopped after a network error', text
    )
    assert "2026-12-08-late-reminders, 2026-12-08" in text


def test_the_glossary_groups_terms_by_page(site):
    text = read(site, "glossary.html")

    assert text.index('id="g-overview"') < text.index('id="g-booking-flow"')
    assert "<h3>lock</h3>" in text
    assert (
        '<span class="lbl">Everyday comparison:</span> Like the occupied sign' in text
    )
    assert '<a href="booking-flow.html">Back to page 2</a>' in text
    cover = cover_of(text)
    assert chips_of(cover) == ["As of 2026-12-20", "10 words", "from 4 pages"]
    assert re.findall(r'href="#([^"]+)"', cover)[0] == "g-overview"


def test_each_picture_gets_a_page_that_explains_it(site):
    text = read(site, "media/plot-map.html")

    cover = cover_of(text)
    assert '<p class="dk-ck"><span>Picture</span></p>' in cover
    assert '<h1 class="dk-h">Map of the plots at Kebun Melati</h1>' in cover
    assert chips_of(cover) == ["2026-11-02", "Used on 1 page"]
    assert "dk-toc" not in cover
    for label in ("What it is for", "What you can see", "When it is used", "Used on"):
        assert f"<dt>{label}</dt>" in text
    assert 'src="../../contoh/pictures/plot-map.svg"' not in text
    assert "plot-map.svg" in text and 'alt="Twelve plots in three rows' in text
    assert (
        '<a href="../overview.html">What Tanam Kota does and what runs it</a>' in text
    )


def test_a_hand_written_html_file_is_not_overwritten(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "index.html").write_text("<html>my own page</html>", encoding="utf-8")

    plan = bh.prepare(spec(), tmp_path, out)

    assert plan.errors == [
        (
            "index.html sudah ada di folder hasil dan bukan buatan build_handbook.py. "
            "Pindahkan file itu, atau pakai -o untuk folder hasil lain."
        )
    ]


# ---------------------------------------------------------------------------
# Freshness
# ---------------------------------------------------------------------------


@pytest.fixture
def app_repo(tmp_path):
    repo = new_repo(tmp_path / "app")
    (repo / "api").mkdir()
    (repo / "api" / "a.py").write_text("one\n", encoding="utf-8")
    first = commit_all(repo, "first")
    (repo / "api" / "a.py").write_text("two\n", encoding="utf-8")
    second = commit_all(repo, "second")
    (repo / "docs.md").write_text("docs\n", encoding="utf-8")
    commit_all(repo, "third")
    return repo, first, second


def described(commit: str, **changes) -> dict:
    found = {"repo": "app", "commit": commit, "paths": ["api"]}
    found.update(changes)
    return spec(page(describes=found), repos={"app": {"path": "app"}})


@needs_git
def test_a_page_whose_paths_have_newer_commits_is_flagged(tmp_path, app_repo):
    _, first, _ = app_repo
    data = described(first)

    plan = build(data, tmp_path, tmp_path / "out")
    text = (tmp_path / "out" / "overview.html").read_text(encoding="utf-8")
    index = (tmp_path / "out" / "index.html").read_text(encoding="utf-8")

    assert plan.fresh["overview"][0].state == "behind"
    assert plan.fresh["overview"][0].newer == 1
    assert any(
        f"main di repo app punya 1 commit baru di api sejak {first[:7]}" in w
        for w in plan.warnings
    )
    assert "<strong>This page may be out of date.</strong>" in text
    assert (
        f"app at <code>{first[:7]}</code> in api: main has 1 newer commit since then."
        in text
    )
    assert "Out of date: 1 newer commit" in index


@needs_git
def test_commits_outside_the_paths_keep_the_page_current(tmp_path, app_repo):
    _, _, second = app_repo

    plan = build(described(second), tmp_path, tmp_path / "out")
    text = (tmp_path / "out" / "overview.html").read_text(encoding="utf-8")

    assert plan.fresh["overview"][0].state == "current"
    assert "out of date" not in text
    assert "no newer commits on main." in text


@needs_git
def test_an_unknown_commit_is_reported_not_guessed(tmp_path, app_repo):
    plan = bh.prepare(described("abcdef1"), tmp_path)

    assert plan.fresh["overview"][0].reason == "no-commit"
    assert any(
        "commit abcdef1 di repo app tidak bisa diperiksa" in w for w in plan.warnings
    )


def test_a_missing_repository_folder_is_reported(tmp_path):
    plan = bh.prepare(described("abcdef1"), tmp_path)

    assert plan.fresh["overview"][0].reason == "no-folder"


def write_marker_command(marker: Path) -> str:
    return f"echo ran > '{marker.as_posix()}';"


@needs_git
@pytest.mark.parametrize(
    ("key", "value", "url"),
    [
        ("core.sshCommand", "MARK", "ssh://example.invalid/app.git"),
        ("remote.origin.uploadpack", "MARK", "LOCAL"),
        ("credential.helper", "!MARK", "https://example.invalid/app.git"),
        ("protocol.ext.allow", "always", "ext::sh -c EXT"),
    ],
)
def test_fetch_skips_a_repository_whose_config_can_start_programs(
    tmp_path, app_repo, key, value, url
):
    repo, first, _ = app_repo
    marker = tmp_path / "ran.txt"
    command = write_marker_command(marker)
    origin = tmp_path / "origin.git"
    run_git(tmp_path, "clone", "-q", "--bare", str(repo), str(origin))
    url = url.replace("LOCAL", str(origin)).replace("MARK", command)
    url = url.replace("EXT", command.replace(" ", "% "))
    run_git(repo, "remote", "add", "origin", url)
    run_git(repo, "config", key, value.replace("MARK", command))

    plan = bh.prepare(described(first), tmp_path, fetch=True)
    entry = plan.fresh["overview"][0]

    assert (entry.reason, entry.detail) == ("unsafe-config", key.lower())
    assert not marker.exists()
    assert any(
        f"jadi fetch tidak dijalankan: {key.lower()}." in w for w in plan.warnings
    )


@needs_git
def test_fetch_runs_no_hooks_from_the_repository(tmp_path):
    work = new_repo(tmp_path / "work")
    (work / "a.txt").write_text("one\n", encoding="utf-8")
    first = commit_all(work, "first")
    origin = tmp_path / "origin.git"
    run_git(tmp_path, "clone", "-q", "--bare", str(work), str(origin))
    repo = tmp_path / "app"
    run_git(tmp_path, "clone", "-q", str(origin), str(repo))
    marker = tmp_path / "hook-ran.txt"
    hook = repo / ".git" / "hooks" / "reference-transaction"
    hook.write_text(
        f"#!/bin/sh\n{write_marker_command(marker)}\n", encoding="utf-8", newline="\n"
    )
    hook.chmod(0o755)
    run_git(repo, "update-ref", "refs/heads/probe", "HEAD")
    assert marker.exists(), "git on this computer should run the hook"
    marker.unlink()
    (work / "a.txt").write_text("two\n", encoding="utf-8")
    commit_all(work, "second")
    run_git(work, "push", "-q", str(origin), "main")

    plan = bh.prepare(described(first, paths=[]), tmp_path, fetch=True)
    entry = plan.fresh["overview"][0]

    assert (entry.ref, entry.state, entry.newer) == ("origin/main", "behind", 1)
    assert not marker.exists()


@needs_git
def test_only_the_repositorys_own_config_is_judged(tmp_path, monkeypatch):
    user_config = tmp_path / "user.gitconfig"
    user_config.write_text("[credential]\n\thelper = manager\n", encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(user_config))
    repo = new_repo(tmp_path / "app")

    assert hl.risky_config(repo) == []

    extra = repo / ".git" / "extra.cfg"
    extra.write_text('[remote "origin"]\n\tuploadpack = x\n', encoding="utf-8")
    run_git(repo, "config", "include.path", "extra.cfg")

    assert hl.risky_config(repo) == ["remote.origin.uploadpack"]


@pytest.mark.parametrize(
    ("describes", "message"),
    [
        ({"repo": "web", "commit": "abcdef1"}, "tidak ada di repos"),
        ({"repo": "app", "commit": "HEAD~1"}, "hash commit"),
        ({"repo": "app", "commit": "abcdef1", "paths": "api"}, "daftar folder"),
    ],
)
def test_describes_names_a_known_repo_and_a_commit_hash(describes, message):
    data = spec(page(describes=describes), repos={"app": {"path": "app"}})

    errors, _ = problems(data)

    assert len(errors) == 1 and message in errors[0]


def test_branch_names_cannot_become_git_options():
    errors, _ = problems(
        spec(repos={"app": {"path": "app", "branch": "--upload-pack=x"}})
    )

    assert errors == ["repos.app.branch: tulis nama cabang, misalnya main."]


def test_pages_without_describes_warn_when_repos_are_listed():
    _, warnings = problems(spec(repos={"app": {"path": "app"}}))

    assert warnings[0].startswith("pages[0].describes: catat commit")


# ---------------------------------------------------------------------------
# Archive
# ---------------------------------------------------------------------------


@needs_git
def test_a_changed_committed_page_is_archived_once(tmp_path):
    repo = new_repo(tmp_path / "docs")
    data = spec(page())
    build(data, repo, repo)
    old_hash = bh.page_hash(data["pages"][0])
    commit_all(repo, "first build")

    data["pages"][0]["lead"] = "This page explains the system in a new way."
    build(data, repo, repo)
    build(data, repo, repo)

    archived = list((repo / "archive" / "overview").glob("*.html"))
    assert [p.name for p in archived] == [f"2026-12-20-{old_hash[:8]}.html"]
    copy = archived[0].read_text(encoding="utf-8")
    assert '<head><base href="../../">' in copy
    assert "This is an archived version of this page, as of 2026-12-20." in copy
    assert "This page explains what the system does." in copy
    versions = json.loads(
        (repo / "archive" / "versions.json").read_text(encoding="utf-8")
    )
    assert versions == {
        "overview": [
            {
                "as_of": "2026-12-20",
                "hash": old_hash,
                "file": f"archive/overview/2026-12-20-{old_hash[:8]}.html",
            }
        ]
    }
    text = (repo / "overview.html").read_text(encoding="utf-8")
    assert (
        f'<a href="archive/overview/2026-12-20-{old_hash[:8]}.html">Version as of 2026-12-20</a>'
        in text
    )


def test_broken_entries_in_versions_json_are_ignored(tmp_path):
    (tmp_path / "archive").mkdir()
    kept = {"as_of": "2026-12-01", "hash": "a" * 64, "file": "archive/on-call/x.html"}
    broken = {"overview": "x", "on-call": [1, {"as_of": "2026-12-01"}, kept]}
    (tmp_path / "archive" / "versions.json").write_text(
        json.dumps(broken), encoding="utf-8"
    )

    assert hl.read_versions(tmp_path) == {"on-call": [kept]}


@needs_git
def test_uncommitted_builds_are_not_archived(tmp_path):
    repo = new_repo(tmp_path / "docs")
    data = spec(page())
    build(data, repo, repo)
    data["pages"][0]["lead"] = "A second lead that was never committed."
    build(data, repo, repo)

    assert not (repo / "archive").exists()


# ---------------------------------------------------------------------------
# Command line and wrapper
# ---------------------------------------------------------------------------


def test_the_command_line_checks_builds_and_reports_problems(tmp_path, capsys):
    good = tmp_path / "handbook.json"
    good.write_text(json.dumps(spec()), encoding="utf-8")
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"pages": []}), encoding="utf-8")
    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")

    assert bh.main([str(good), "--periksa"]) == 0
    assert capsys.readouterr().out.strip().endswith("LOLOS")
    assert bh.main([str(good), "-o", str(tmp_path / "out")]) == 0
    assert "OK         " in capsys.readouterr().out
    assert bh.main([str(good), "--strict", "-o", str(tmp_path / "out")]) == 1
    assert "GAGAL      --strict: ada 1 peringatan." in capsys.readouterr().out
    assert bh.main([str(bad)]) == 1
    assert bh.main([str(broken)]) == 2


def test_the_wrapper_checks_and_builds(tmp_path, monkeypatch):
    monkeypatch.setenv("DOKUMEN_INDUK_ROOT", str(tmp_path))
    source = tmp_path / "handbook.json"
    source.write_text(json.dumps(spec()), encoding="utf-8")

    checked = skill.periksa_dokumen_induk(str(source))
    built = skill.buat_dokumen_induk(str(source))

    assert checked.splitlines()[-1] == "LOLOS"
    assert any(
        line.startswith("OK") and line.endswith("index.html")
        for line in built.splitlines()
    )
    assert skill.periksa_dokumen_induk(str(source), strict=True).endswith("BELUM LOLOS")


def test_the_wrapper_explains_unreadable_files(tmp_path, monkeypatch):
    monkeypatch.setenv("DOKUMEN_INDUK_ROOT", str(tmp_path))
    broken = tmp_path / "handbook.json"
    broken.write_text('{"title": }', encoding="utf-8")

    assert skill.periksa_dokumen_induk(str(broken)).startswith(
        "GAGAL      JSON rusak di baris 1"
    )
    assert skill.buat_dokumen_induk(str(tmp_path / "none.json")).startswith("GAGAL")
    listed = tmp_path / "list.json"
    listed.write_text("[]", encoding="utf-8")
    assert skill.periksa_dokumen_induk(str(listed)) == (
        "GAGAL      handbook.json harus berisi satu objek JSON.\nBELUM LOLOS"
    )


def test_the_wrapper_only_reads_inside_its_root(tmp_path, monkeypatch):
    inside = tmp_path / "root"
    inside.mkdir()
    outside = tmp_path / "handbook.json"
    outside.write_text(json.dumps(spec()), encoding="utf-8")
    monkeypatch.setenv("DOKUMEN_INDUK_ROOT", str(inside))

    for result in (
        skill.periksa_dokumen_induk(str(outside)),
        skill.buat_dokumen_induk(str(inside / ".." / "handbook.json")),
    ):
        assert result.startswith("GAGAL") and "di luar" in result
    assert not (tmp_path / "index.html").exists()
