"""Tests without a browser or model for scripts/build_report.py and the report tools.

python -m pytest framework/agentic/utilities/laporan_html/tests -q -p no:cacheprovider
"""

import base64
import copy
import json
import os
import re
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
sys.path.insert(0, str(SKILL.parent.parent))
import build_report as br  # noqa: E402
from utilities.laporan_html import laporan_html_skill as skill  # noqa: E402

EXAMPLE = SKILL / "contoh" / "report.json"
EMPTY = SKILL / "contoh" / "kosong.json"
PIXEL = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)


def example() -> dict:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def minimal(**changes) -> dict:
    report = {
        "judul": "Pengaturan B paling cepat",
        "tanggal": "2026-12-13",
        "jawaban": {
            "utama": "Pakai pengaturan B.",
            "poin": ["Lebih cepat.", "Belum dipasang."],
        },
        "bagian": [
            {"judul": "Hasil", "isi": [{"paragraf": "Saya ukur dua pengaturan."}]}
        ],
        "istilah": [
            {
                "istilah": "p95",
                "arti": "95 dari 100 permintaan selesai dalam waktu ini.",
                "perumpamaan": "Seperti 95 dari 100 bus yang tiba dalam 10 menit.",
                "contoh": "p95 pengaturan B adalah 95 ms.",
            }
        ],
    }
    report.update(changes)
    return report


def with_block(block: dict, **changes) -> dict:
    return minimal(bagian=[{"judul": "Hasil", "isi": [block]}], **changes)


def chart(**changes) -> dict:
    spec = {
        "jenis": "batang",
        "judul": "Waktu respons",
        "keterangan": "Sumber: data/hasil.csv.",
        "satuan": "ms",
        "label": ["A", "B"],
        "seri": [{"nama": "p95", "nilai": [820, 95]}],
    }
    spec.update(changes)
    return {"grafik": spec}


def problems(report: dict, folder: Path = SKILL) -> tuple[list[str], list[str]]:
    return br.check_report(report, folder)


# ---------------------------------------------------------------------------
# Examples
# ---------------------------------------------------------------------------


def test_the_example_passes_without_warnings():
    assert problems(example()) == ([], [])


def test_the_empty_template_names_every_missing_field():
    errors, warnings = problems(json.loads(EMPTY.read_text(encoding="utf-8")))

    joined = "\n".join(errors)
    for field in (
        "judul",
        "jawaban.utama",
        "bagian[0].judul",
        "bagian[0].isi[0].paragraf",
    ):
        assert field in joined
    assert any(w.startswith("tanggal") for w in warnings)


def test_the_example_contains_no_dashes_the_rules_forbid():
    assert "—" not in EXAMPLE.read_text(encoding="utf-8")
    assert "–" not in EXAMPLE.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Page order
# ---------------------------------------------------------------------------


def test_the_page_puts_the_answer_first_and_the_details_after_the_sections():
    page = br.render_report(example(), SKILL)

    order = [
        '<header class="dk-cover">',
        '<h1 class="dk-h">Cache Redis 5 menit paling cocok untuk halaman katalog</h1>',
        '<div class="answer"><p class="big">Pakai cache Redis 5 menit',
        '<nav class="path" aria-label="Baca dengan urutan ini">',
        "<h2>1. Empat pengaturan: kecepatan dan harganya</h2>",
        "<h2>3. Yang perlu diputuskan</h2>",
        '<h2 class="detail" id="detail">Detail untuk tim backend</h2>',
        "<h2>Detail 1. Alur permintaan setelah perubahan</h2>",
        "<h2>Lampiran</h2>",
        "<h3>A. Istilah</h3>",
        "<h3>B. Cara mengulang pengukuran</h3>",
        "<h3>C. Referensi</h3>",
    ]
    positions = [page.index(text) for text in order]
    assert positions == sorted(positions)
    assert page.count("<h1") == 1


# ---------------------------------------------------------------------------
# Deck cover
# ---------------------------------------------------------------------------


def cover_of(page: str) -> str:
    return page[page.index('<header class="dk-cover">') : page.index("</header>")]


def test_the_cover_names_the_readers_the_subject_the_date_and_the_contents():
    cover = cover_of(br.render_report(example(), SKILL))

    assert '<p class="dk-ck">Laporan untuk pemilik produk</p>' in cover
    assert (
        '<p class="dk-sub">Uji beban halaman katalog sebuah toko online '
        "(contoh fiktif)</p>"
    ) in cover
    chips = re.findall(r'<span class="dk-chip( g)?">([^<]+)</span>', cover)
    assert chips == [
        ("", "13 Desember 2026"),
        (" g", "3 bagian"),
        (" g", "detail untuk tim backend"),
        (" g", "4 tabel"),
        (" g", "2 grafik"),
        (" g", "1 diagram alur"),
    ]


def test_the_contents_link_every_section_heading_in_page_order():
    page = br.render_report(example(), SKILL)

    links = re.findall(r'<li><a href="#([^"]+)">([^<]+)</a></li>', cover_of(page))
    assert [anchor for anchor, _ in links] == [
        "bagian-1",
        "bagian-2",
        "bagian-3",
        "detail",
        "detail-1",
        "detail-2",
        "detail-3",
        "lampiran",
    ]
    assert links[4][1] == "Detail 1. Alur permintaan setelah perubahan"
    positions = [page.index(f'id="{anchor}"') for anchor, _ in links]
    assert positions == sorted(positions)
    assert len(links) == page.count("<h2")


def test_a_short_report_gets_a_short_cover():
    report = minimal(istilah=[])
    del report["tanggal"]

    cover = cover_of(br.render_report(report, SKILL))

    assert '<p class="dk-ck">Laporan</p>' in cover
    assert "dk-sub" not in cover
    assert re.findall(r'<span class="dk-chip[^"]*">([^<]+)</span>', cover) == [
        "1 bagian"
    ]
    assert re.findall(r'href="#([^"]+)"', cover) == ["bagian-1"]


def test_cover_text_is_escaped():
    report = minimal(
        judul="<i>Judul</i>",
        tentang="<b>tentang</b>",
        untuk="<u>pembaca</u>",
        bagian=[{"judul": "<s>Hasil</s>", "isi": [{"paragraf": "Isi."}]}],
    )

    cover = cover_of(br.render_report(report, SKILL))

    assert "<i>" not in cover and "<b>" not in cover and "<u>" not in cover
    assert "<s>" not in cover
    assert '<h1 class="dk-h">&lt;i&gt;Judul&lt;/i&gt;</h1>' in cover
    assert "&lt;b&gt;tentang&lt;/b&gt;" in cover
    assert "Laporan untuk &lt;u&gt;pembaca&lt;/u&gt;" in cover
    assert "1. &lt;s&gt;Hasil&lt;/s&gt;</a>" in cover


def test_the_deck_colors_apply_in_light_mode_and_print_and_the_cover_always():
    css = br.CSS
    light = "@media (prefers-color-scheme:light),print{"
    assert light in css
    deck = css[css.index(light) :]
    assert "background:#f4f4f8" in deck and "figure{background:#fff" in deck
    assert css.index(".dk-cover{") < css.index(light)
    assert "@media (prefers-color-scheme:dark)" not in css[css.index(".dk-cover{") :]
    assert "@media print{html,body{background:#fff}.dk-cover{break-after:page}" in css


def test_a_long_contents_card_is_never_cut_on_paper_or_narrow_screens():
    narrow = br.DECK_COVER[br.DECK_COVER.index("@media (max-width:860px)") :]
    printed = br.DECK_CSS[br.DECK_CSS.index("@media print{html") :]
    for css in (narrow, printed):
        toc = css[css.index(".dk-toc{") :]
        assert toc.index("max-height:none;overflow:visible") < toc.index("}")


def test_table_headers_keep_their_letters_so_units_stay_readable():
    assert "text-transform:uppercase" not in br.DECK_LIGHT


def test_without_details_and_appendix_the_page_has_neither():
    page = br.render_report(minimal(istilah=[]), SKILL)

    assert 'class="detail"' not in page
    assert "<h2>Lampiran</h2>" not in page


def test_references_link_urls_and_show_paths_as_code():
    page = br.render_report(example(), SKILL)

    assert '<a href="https://redis.io/docs/latest/commands/expire/">' in page
    assert "<code>data/load_test.csv</code>" in page


# ---------------------------------------------------------------------------
# Text
# ---------------------------------------------------------------------------


def test_text_is_escaped_and_only_bold_and_code_become_tags():
    report = with_block(
        {"paragraf": "Nilai <b>x</b> dan **tebal** dan `kode <i>`."},
        judul="<script>alert(1)</script>",
    )
    page = br.render_report(report, SKILL)

    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page
    assert (
        "Nilai &lt;b&gt;x&lt;/b&gt; dan <b>tebal</b> dan <code>kode &lt;i&gt;</code>."
        in page
    )


def test_long_sentences_and_dashes_are_warned_about():
    long = " ".join(["kata"] * 35) + "."
    report = with_block({"paragraf": f"{long} Hasilnya — cepat."})
    errors, warnings = problems(report)

    assert not errors
    assert any("35 kata" in w for w in warnings)
    assert any("em dash" in w for w in warnings)


def test_answer_point_count_and_missing_glossary_are_warned_about():
    report = minimal(jawaban={"utama": "Pakai B.", "poin": ["Cepat."]}, istilah=[])
    _, warnings = problems(report)

    assert any(w.startswith("jawaban.poin: ada 1 poin") for w in warnings)
    assert any(w.startswith("istilah: kosong") for w in warnings)


def test_each_term_needs_an_everyday_comparison_and_an_example():
    report = minimal(istilah=[{"istilah": "TTL", "arti": "Masa berlaku isi cache."}])
    errors, warnings = problems(report)

    comparison = (
        "istilah[0].perumpamaan: tulis perumpamaan sehari-hari untuk 'TTL', supaya "
        "pembaca pemula tidak perlu bertanya."
    )
    example = (
        "istilah[0].contoh: tulis contoh dari sistem atau data di laporan ini untuk "
        "'TTL', supaya pembaca pemula tidak perlu bertanya."
    )
    assert errors == []
    assert warnings == [comparison, example]
    report["istilah"][0]["contoh"] = 5
    assert "istilah[0].contoh: harus berupa teks." in problems(report)[0]


def test_the_comparison_and_example_follow_the_meaning_in_the_glossary():
    term = {
        "istilah": "TTL",
        "arti": "Masa berlaku.",
        "perumpamaan": "Seperti <kartu> akses.",
        "contoh": "TTL **5 menit**.",
    }
    page = br.render_report(minimal(istilah=[term]), SKILL)

    assert (
        '<td>Masa berlaku.<span class="gl"><b>Perumpamaan:</b> Seperti &lt;kartu&gt; '
        'akses.</span><span class="gl"><b>Contoh:</b> TTL <b>5 menit</b>.</span></td>'
    ) in page


def live_table(live) -> dict:
    return {"kolom": ["Ukuran", "Sekarang"], "baris": [["p95", "790 ms"]], "live": live}


def test_a_live_table_names_its_source_and_the_time_it_was_read():
    live = {
        "sumber": "dashboard <monitoring>, instance api-1",
        "dibaca": "2026-12-13 09:40",
    }
    report = with_block({"tabel": live_table(live)})

    assert problems(report) == ([], [])
    assert (
        '</table></div><p class="sumber">Angka live, dibaca dari dashboard '
        "&lt;monitoring&gt;, instance api-1 pada 13 Desember 2026 pukul 09.40.</p>"
    ) in br.render_report(report, SKILL)


@pytest.mark.parametrize(
    "live",
    [
        {"sumber": "dashboard monitoring"},
        {"sumber": " ", "dibaca": "2026-12-13 09:40"},
        {"sumber": "dashboard monitoring", "dibaca": "13-12-2026 09:40"},
        "dashboard monitoring pagi ini",
    ],
)
def test_a_live_table_without_its_source_or_read_time_fails(live):
    errors, _ = problems(with_block({"tabel": live_table(live)}))

    expected = (
        "bagian[0].isi[0].tabel.live: angka dari sistem yang sedang berjalan butuh "
        "sumber (nama sistem dan satu instance) dan dibaca (YYYY-MM-DD HH:MM saat "
        "angka itu dibaca ulang)."
    )
    assert errors == [expected]


def test_a_block_needs_exactly_one_known_key():
    errors, _ = problems(with_block({"paragraf": "a", "poin": ["b"]}))
    assert "satu blok berisi tepat satu kunci" in errors[0]

    errors, _ = problems(with_block({"video": "a.mp4"}))
    assert "satu blok berisi tepat satu kunci" in errors[0]


# ---------------------------------------------------------------------------
# Tables and numbers
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "text"),
    [(1234, "1.234"), (95.4, "95,4"), (0.912, "0,91"), (-3.0, "-3"), (12.0, "12")],
)
def test_numbers_use_indonesian_separators(value, text):
    assert br._number(value) == text


def test_units_follow_the_number():
    assert br._with_unit(95, "ms") == "95 ms"
    assert br._with_unit(91.5, "%") == "91,5%"
    assert br._with_unit(2.8, "x") == "2,8x"


def test_numeric_columns_are_right_aligned():
    table = {"kolom": ["Nama", "p95"], "baris": [["A", 820], ["B", "95 ms"]]}
    page = br.render_report(with_block({"tabel": table}), SKILL)

    assert '<th>Nama</th><th class="n">p95</th>' in page
    assert '<td>A</td><td class="n">820</td>' in page


def test_a_row_with_the_wrong_cell_count_fails():
    table = {"kolom": ["Nama", "p95"], "baris": [["A"]]}
    errors, _ = problems(with_block({"tabel": table}))

    assert errors == [
        "bagian[0].isi[0].tabel.baris[0]: harus berisi 2 sel, sama dengan jumlah kolom."
    ]


def test_a_table_with_more_than_four_columns_gets_a_warning():
    table = {
        "kolom": ["Nama", "p95", "Rata-rata", "Memori", "Catatan"],
        "baris": [["A", "820 ms", "410 ms", "0 MB", "lama"]],
    }
    errors, warnings = problems(with_block({"tabel": table}))

    expected = (
        "bagian[0].isi[0].tabel.kolom: ada 5 kolom. Pakai paling banyak 4 kolom, "
        "satu pertanyaan per tabel. Pecah tabelnya, lalu tulis detailnya sebagai "
        "kalimat di bawah tabel."
    )
    assert errors == []
    assert warnings == [expected]


def test_numbers_without_a_unit_get_one_warning_that_names_the_first_cell():
    table = {
        "kolom": ["#", "Nama", "p95", "Skor"],
        "baris": [[1, "A", 820, "0,91"], [2, "B", "95 ms", "≈ 0,88"]],
    }
    _, warnings = problems(with_block({"tabel": table}))

    expected = (
        "bagian[0].isi[0].tabel: 3 sel berisi angka tanpa satuan, misalnya "
        "baris[0] kolom 'p95' (820). Tulis satuannya di sel, misalnya '820 ms' "
        "atau '12 orang'. Skor 0 sampai 1 ditulis sebagai persen."
    )
    assert warnings == [expected]


@pytest.mark.parametrize(
    "cell",
    ["820 ms", "91,5%", "12 orang", "59 dari 100", "2026-12-13", "13:05", "v1.2"],
)
def test_numbers_with_a_unit_dates_and_times_pass(cell):
    table = {"kolom": ["Nama", "Nilai"], "baris": [["A", cell]]}

    assert problems(with_block({"tabel": table})) == ([], [])


def test_a_column_that_mixes_units_gets_a_warning():
    table = {"kolom": ["Nama", "Waktu"], "baris": [["A", "820 ms"], ["B", "1,2 s"]]}
    _, warnings = problems(with_block({"tabel": table}))

    expected = (
        "bagian[0].isi[0].tabel.kolom 'Waktu': satuannya campur (ms, s). "
        "Pakai satu satuan dalam satu kolom."
    )
    assert warnings == [expected]


# ---------------------------------------------------------------------------
# Reading path
# ---------------------------------------------------------------------------


def path_of(page: str) -> str:
    start = page.index('<nav class="path"')
    return page[start : page.index("</nav>", start)]


def test_the_reading_path_links_every_numbered_section_then_details_and_appendix():
    page = br.render_report(example(), SKILL)

    links = re.findall(r'href="#([^"]+)"', path_of(page))
    assert links == ["bagian-1", "bagian-2", "bagian-3", "detail", "lampiran"]
    for anchor in links:
        assert f'id="{anchor}"' in page
    assert "<b>1</b> Empat pengaturan: kecepatan dan harganya</a>" in path_of(page)
    assert page.index('class="answer"') < page.index('class="path"')
    assert page.index('class="path"') < page.index('id="bagian-1"')


def test_without_details_and_appendix_the_path_lists_only_the_sections():
    page = br.render_report(minimal(istilah=[]), SKILL)

    assert re.findall(r'href="#([^"]+)"', path_of(page)) == ["bagian-1"]


def test_section_titles_in_the_path_are_escaped():
    report = minimal(bagian=[{"judul": "<b>Hasil</b>", "isi": [{"paragraf": "Isi."}]}])

    page = br.render_report(report, SKILL)

    assert "<b>1</b> &lt;b&gt;Hasil&lt;/b&gt;</a>" in path_of(page)


# ---------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------


def test_ticks_are_round_numbers_that_cover_the_values():
    assert br._ticks(0, 820) == [0, 250, 500, 750, 1000]
    assert br._ticks(0, 0) == [0, 0.25, 0.5, 0.75, 1]


def test_a_bar_chart_has_a_bar_a_value_and_a_table_per_value():
    page = br.render_report(with_block(chart()), SKILL)

    assert page.count('class="m bar c-s1"') == 2
    assert '<span class="val">820 ms</span>' in page
    assert '<td class="n">95 ms</td>' in page
    assert "<summary>Lihat tabel</summary>" in page
    assert 'data-tip="A: 820 ms"' in page


def test_bars_are_placed_by_percent_and_no_chart_text_is_drawn_in_svg():
    page = br.render_report(with_block(chart()), SKILL)

    assert 'style="--a:0.00%;--b:82.00%"' in page
    assert 'style="--a:0.00%;--b:9.50%"' in page
    assert "<text" not in page and "<svg" not in page


def test_a_negative_bar_grows_left_from_zero_with_room_for_its_value():
    page = br.render_report(
        with_block(chart(seri=[{"nama": "p95", "nilai": [-50, 100]}])), SKILL
    )

    assert '<span class="hit neg" tabindex="0" style="--a:0.00%;--b:33.33%"' in page
    assert "--lroom:calc(7ch + 6px);--rroom:calc(7ch + 6px)" in page


@pytest.mark.parametrize(
    "values, unit, kind",
    [
        ([820, 95], "ms", "bars"),
        ([820, 95], "permintaan/s", "bars vb-sm"),
        ([-3000, 12000], "ms", "bars vb-md"),
    ],
)
def test_long_values_move_below_their_bars_on_narrow_screens(values, unit, kind):
    spec = chart(satuan=unit, seri=[{"nama": "p95", "nilai": values}])
    page = br.render_report(with_block(spec), SKILL)

    assert f'<div class="{kind}" role="group"' in page
    assert ".bars.vb-md{grid-template-columns:0 minmax(0,1fr) 0}" in br.CSS
    assert ".bars.vb-sm{grid-template-columns:0 minmax(0,1fr) 0}" in br.CSS


def test_a_line_chart_uses_svg_only_for_its_lines():
    series = [{"nama": "p95", "nilai": [1, 2, 3, 4]}]
    page = br.render_report(
        with_block(chart(jenis="garis", label=list("abcd"), seri=series)), SKILL
    )

    assert '<svg viewBox="0 0 100 100" preserveAspectRatio="none"' in page
    assert "<text" not in page
    assert page.count('class="m dot c-s1"') == 4
    assert 'style="--x:100.00%;--y:0.00%"' in page


def test_short_axis_labels_stay_on_one_row_at_every_width():
    series = [{"nama": "p95", "nilai": [1, 2, 3, 4]}]
    page = br.render_report(
        with_block(chart(jenis="garis", label=list("abcd"), seri=series)), SKILL
    )

    rows = re.findall(r"--r:(\d);--w:[^;]+;--rl:(\d);--wl:[^;]+;--rm:(\d);", page)
    assert rows == [("1", "1", "1")] * 4
    assert page.count(";--rs:1;") == 4
    assert '<div class="ax">' in page


def test_crowded_axis_labels_move_to_another_row_and_none_is_hidden():
    months = "Januari Februari Maret April Mei Juni Juli Agustus September Oktober November Desember"
    series = [{"nama": "Permintaan", "nilai": list(range(12))}]
    page = br.render_report(
        with_block(chart(jenis="garis", label=months.split(), seri=series)), SKILL
    )

    labels = re.findall(r'<span class="at" style="([^"]+)">(\w+)</span>', page)
    assert [name for _, name in labels] == [
        "Januari",
        "Maret",
        "Mei",
        "Juli",
        "September",
        "November",
        "Desember",
    ]
    styles = {name: style for style, name in labels}
    assert "--r:1;" in styles["November"] and "--r:2;" in styles["Desember"]
    assert "--rs:1;" in styles["Januari"] and "--rs:4;" in styles["Desember"]


def test_dense_axis_labels_are_written_upright_on_narrow_screens():
    dates = [f"2026-12-0{day}" for day in range(1, 9)]
    series = [{"nama": "CPU", "nilai": [35.5, 42, 38.25, 50, 61, 58, 47, 44]}]
    page = br.render_report(
        with_block(chart(jenis="garis", satuan="%", label=dates, seri=series)), SKILL
    )

    assert '<div class="ax vm vs">' in page
    assert ".ax:where(.vs) .at{max-width:none;writing-mode:vertical-rl;" in br.CSS


def test_labels_needing_three_rows_are_written_upright_when_that_fits():
    fractions = [0, 0.1, 0.25, 0.5, 0.9, 1]
    widths = [60, 30, 45, 80, 70, 70]

    assert br._rows(fractions, widths, 250) == [1, 2, 3, 1, 2, 1]
    assert br._axis_layout(fractions, widths, 250) == ([1] * 6, [100.0] * 6, True)
    rows, _, upright = br._axis_layout(fractions, widths, 150)
    assert rows == [1, 2, 3, 4, 1, 2] and not upright


def test_axis_label_widths_keep_neighbours_in_a_row_apart():
    fractions = [0, 0.1, 0.25, 0.5, 0.9, 1]
    widths = [60, 30, 45, 80, 70, 70]
    for plot in (150, 300, 400, 800):
        rows, rooms, upright = br._axis_layout(fractions, widths, plot)
        assert not upright
        for i, row in enumerate(rows):
            later = [j for j in range(i + 1, len(rows)) if rows[j] == row]
            if later:
                j = later[0]
                reach = (1 - fractions[i]) * rooms[i] + fractions[j] * rooms[j]
                assert reach <= (fractions[j] - fractions[i]) * 100 + 1e-9
            assert rooms[i] / 100 * plot >= widths[i] - 1e-9


def test_the_baseline_is_grey_and_the_others_take_colors_in_order():
    series = [
        {"nama": "Sekarang", "pembanding": True, "nilai": [3, 4]},
        {"nama": "A", "nilai": [1, 2]},
        {"nama": "B", "nilai": [2, 3]},
        {"nama": "C", "nilai": [3, 1]},
    ]
    report = with_block(chart(jenis="garis", seri=series))
    assert problems(report) == ([], [])

    page = br.render_report(report, SKILL)
    for cls in ("c-base", "c-s1", "c-s2", "c-s3"):
        assert f'class="ln {cls}"' in page
    assert 'class="sw sw-base"></span>Sekarang' in page


def test_more_than_three_colored_series_fail():
    series = [{"nama": n, "nilai": [1, 2]} for n in "ABCD"]
    errors, _ = problems(with_block(chart(seri=series)))

    assert "paling banyak 3 seri berwarna" in errors[0]


def test_series_must_have_one_number_per_label():
    errors, _ = problems(with_block(chart(seri=[{"nama": "p95", "nilai": [1]}])))
    assert errors == [
        "bagian[0].isi[0].grafik.seri[0].nilai: harus berisi 2 nilai, satu per label."
    ]

    errors, _ = problems(with_block(chart(seri=[{"nama": "p95", "nilai": ["1", 2]}])))
    assert errors == [
        "bagian[0].isi[0].grafik.seri[0].nilai: hanya boleh angka atau null."
    ]


def test_a_unit_with_markup_is_shown_as_text():
    report = with_block(chart(satuan="<b>ms"))
    assert problems(report) == ([], [])

    page = br.render_report(report, SKILL)

    assert "<b>ms" not in page
    assert '<span class="val">820 &lt;b&gt;ms</span>' in page
    assert '<span class="unit">&lt;b&gt;ms</span>' in page
    assert '<td class="n">95 &lt;b&gt;ms</td>' in page


def test_a_unit_must_be_short_text():
    errors, _ = problems(with_block(chart(satuan="<script>alert(1)</script>")))
    assert errors == [
        "bagian[0].isi[0].grafik.satuan: tulis satuan pendek, paling banyak 12 huruf, "
        "misalnya ms atau %."
    ]

    errors, _ = problems(with_block(chart(satuan=5)))
    assert errors[0].startswith("bagian[0].isi[0].grafik.satuan:")


def test_a_gap_in_a_line_starts_a_new_segment():
    series = [{"nama": "p95", "nilai": [1, None, 3, 4]}]
    page = br.render_report(
        with_block(chart(jenis="garis", label=list("abcd"), seri=series)), SKILL
    )

    path = re.search(r'class="ln c-s1" d="([^"]+)"', page).group(1)
    assert path.count("M") == 2
    assert "b: tidak ada data" not in page


def test_a_chart_without_a_source_is_warned_about():
    _, warnings = problems(with_block(chart(keterangan="")))

    assert any("sebutkan asal angkanya" in w for w in warnings)


# ---------------------------------------------------------------------------
# Flows and images
# ---------------------------------------------------------------------------


def flow(**changes) -> dict:
    spec = {
        "judul": "Permintaan",
        "langkah": [
            {"nama": "Browser"},
            {"nama": "API", "isi": "menyusun daftar", "tanda": "berubah"},
            {"nama": "Database", "tanda": "gagal"},
        ],
        "panah": ["minta", "baca"],
    }
    spec.update(changes)
    return {"alur": spec}


def test_a_flow_draws_boxes_arrows_marks_and_a_text_version():
    page = br.render_report(with_block(flow()), SKILL)

    assert page.count('<div class="node') == 3
    assert page.count('<div class="conn">') == 2
    assert 'class="node berubah"' in page and 'class="node gagal"' in page
    assert "titik gagal" in page and "yang berubah" in page
    assert "<li>API: menyusun daftar (berubah), lalu baca</li>" in page


def test_a_flow_turns_into_a_column_when_its_row_does_not_fit():
    page = br.render_report(with_block(flow()), SKILL)

    assert 'style="--measure:448px;--conn:56px"' in page
    assert '<span class="al">minta</span><i class="ar"></i>' in page
    assert "@container conn (width > 8rem)" in br.CSS


def test_flow_limits_fail_with_a_fix():
    steps = [{"nama": f"Langkah {n}"} for n in range(6)]
    errors, _ = problems(with_block(flow(langkah=steps, panah=None)))
    assert "tulis 2 sampai 5 komponen" in errors[0]

    errors, _ = problems(with_block(flow(panah=["minta"])))
    assert errors == [
        "bagian[0].isi[0].alur.panah: harus berisi 2 teks, satu per panah."
    ]

    bad = flow()
    bad["alur"]["langkah"][0]["tanda"] = "rusak"
    errors, _ = problems(with_block(bad))
    assert "tanda: pilih gagal atau berubah" in errors[0]


def test_an_image_is_embedded_and_needs_alt_text(tmp_path):
    (tmp_path / "titik.png").write_bytes(PIXEL)
    report = with_block({"gambar": {"file": "titik.png", "alt": "Satu titik"}})

    page = br.render_report(report, tmp_path)
    assert '<img alt="Satu titik" src="data:image/png;base64,' in page

    errors, _ = problems(with_block({"gambar": {"file": "titik.png"}}), tmp_path)
    assert errors == [
        "bagian[0].isi[0].gambar.alt: tulis isi gambar dalam satu kalimat untuk pembaca layar."
    ]

    errors, _ = problems(
        with_block({"gambar": {"file": "hilang.png", "alt": "x"}}), tmp_path
    )
    assert "tidak ditemukan" in errors[0]


def test_an_image_outside_the_report_folder_is_never_read(tmp_path):
    folder = tmp_path / "laporan"
    (folder / "gambar").mkdir(parents=True)
    (tmp_path / "rahasia.png").write_bytes(PIXEL)
    (folder / "gambar" / "titik.png").write_bytes(PIXEL)

    outside = [
        "../rahasia.png",
        "gambar/../../rahasia.png",
        str(tmp_path / "rahasia.png"),
        "C:/rahasia.png",
        "\\\\server\\share\\rahasia.png",
        "/rahasia.png",
    ]
    for name in outside:
        report = with_block({"gambar": {"file": name, "alt": "Satu titik"}})
        errors, _ = problems(report, folder)
        assert errors[0].startswith(
            "bagian[0].isi[0].gambar.file: tulis path di dalam"
        ), name
        with pytest.raises(br.ReportError):
            br.render_report(report, folder)

    inside = with_block(
        {"gambar": {"file": "gambar/../gambar/titik.png", "alt": "Satu titik"}}
    )
    assert problems(inside, folder) == ([], [])


# ---------------------------------------------------------------------------
# Files, PDF, and command line
# ---------------------------------------------------------------------------


def test_render_refuses_a_report_with_problems():
    with pytest.raises(br.ReportError) as raised:
        br.render_report(minimal(judul=""), SKILL)

    assert raised.value.problems[0].startswith("judul:")


def test_the_command_writes_the_page_next_to_the_json(tmp_path, capsys):
    source = tmp_path / "report.json"
    source.write_text(json.dumps(minimal()), encoding="utf-8")

    assert br.main([str(source)]) == 0
    assert (
        (tmp_path / "report.html")
        .read_text(encoding="utf-8")
        .startswith("<!doctype html>")
    )
    assert "OK" in capsys.readouterr().out


def test_the_command_exit_codes(tmp_path, capsys):
    assert br.main([str(EXAMPLE), "--periksa"]) == 0
    assert capsys.readouterr().out.strip().endswith("LOLOS")
    assert br.main([str(EMPTY), "--periksa"]) == 1
    assert br.main([str(tmp_path / "tidak-ada.json")]) == 2
    broken = tmp_path / "rusak.json"
    broken.write_text('{"judul": "a",}', encoding="utf-8")
    assert br.main([str(broken)]) == 2
    assert "JSON rusak di baris 1" in capsys.readouterr().out


def test_without_a_browser_the_pdf_fails_with_a_fix(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(br, "find_browser", lambda: None)
    source = tmp_path / "report.json"
    source.write_text(json.dumps(minimal()), encoding="utf-8")

    assert br.main([str(source), "--pdf"]) == 1
    assert "CHROME_PATH" in capsys.readouterr().out


def test_the_pdf_is_printed_headless_with_its_own_profile(tmp_path, monkeypatch):
    calls = []

    def fake_run(command, **kwargs):
        calls.append(command)
        target = next(a for a in command if a.startswith("--print-to-pdf="))
        Path(target.split("=", 1)[1]).write_bytes(b"%PDF-1.7")

    monkeypatch.setattr(br, "find_browser", lambda: "browser.exe")
    monkeypatch.setattr(br.subprocess, "run", fake_run)
    page = tmp_path / "report.html"
    page.write_text("<p>x</p>", encoding="utf-8")

    assert br.print_pdf(page, tmp_path / "report.pdf") == tmp_path / "report.pdf"
    assert calls[0][0] == "browser.exe"
    assert "--headless=new" in calls[0]
    assert "--generate-pdf-document-outline" in calls[0]
    assert "--no-sandbox" not in calls[0]
    assert any(a.startswith("--user-data-dir=") for a in calls[0])
    assert calls[0][-1] == page.resolve().as_uri()


def test_the_browser_profile_is_removed_after_printing(tmp_path, monkeypatch):
    profiles = []

    def fake_run(command, **kwargs):
        profile = next(a for a in command if a.startswith("--user-data-dir="))
        profiles.append(Path(profile.split("=", 1)[1]))
        (profiles[0] / "Default").mkdir()
        (tmp_path / "report.pdf").write_bytes(b"%PDF-1.7")

    monkeypatch.setattr(br, "find_browser", lambda: "browser.exe")
    monkeypatch.setattr(br.subprocess, "run", fake_run)
    page = tmp_path / "report.html"
    page.write_text("<p>x</p>", encoding="utf-8")

    br.print_pdf(page, tmp_path / "report.pdf")

    assert profiles[0].name.startswith("laporan-")
    assert not profiles[0].exists()


def test_the_pdf_path_given_to_the_browser_is_absolute(tmp_path, monkeypatch):
    calls = []

    def fake_run(command, **kwargs):
        calls.append(command)
        (tmp_path / "report.pdf").write_bytes(b"%PDF-1.7")

    monkeypatch.setattr(br, "find_browser", lambda: "browser.exe")
    monkeypatch.setattr(br.subprocess, "run", fake_run)
    monkeypatch.chdir(tmp_path)
    Path("report.html").write_text("<p>x</p>", encoding="utf-8")

    br.print_pdf(Path("report.html"), Path("report.pdf"))

    target = next(a for a in calls[0] if a.startswith("--print-to-pdf="))
    assert target == f"--print-to-pdf={tmp_path / 'report.pdf'}"


def test_the_pdf_is_waited_for_when_the_browser_returns_before_writing_it(
    tmp_path, monkeypatch
):
    target = tmp_path / "report.pdf"
    sleeps = []

    def slow_browser(seconds):
        sleeps.append(seconds)
        if len(sleeps) == 1:
            target.write_bytes(b"%PDF-1.7")

    monkeypatch.setattr(br, "find_browser", lambda: "browser.exe")
    monkeypatch.setattr(br.subprocess, "run", lambda command, **kwargs: None)
    monkeypatch.setattr(br.time, "sleep", slow_browser)
    page = tmp_path / "report.html"
    page.write_text("<p>x</p>", encoding="utf-8")

    assert br.print_pdf(page, target) == target
    assert target.read_bytes() == b"%PDF-1.7"
    assert len(sleeps) == 2


def test_a_pdf_that_never_appears_fails_with_a_fix(tmp_path, monkeypatch):
    monkeypatch.setattr(br, "find_browser", lambda: "browser.exe")
    monkeypatch.setattr(br.subprocess, "run", lambda command, **kwargs: None)
    monkeypatch.setattr(br, "PDF_WAIT_SECONDS", 0)
    page = tmp_path / "report.html"
    page.write_text("<p>x</p>", encoding="utf-8")

    with pytest.raises(br.ReportError, match="PDF tidak terbentuk"):
        br.print_pdf(page, tmp_path / "report.pdf")


def test_print_styles_force_the_light_colors():
    css = br.CSS
    assert css.index("@media (prefers-color-scheme:dark)") < css.index("@media print")
    assert f"@media print{{:root{{{br.LIGHT}}}" in css


def test_charts_print_their_colors_and_long_words_never_widen_the_page():
    css = br.CSS
    assert ".bars,.lines,.flow,.legend{-webkit-print-color-adjust:exact;" in css
    assert "overflow-wrap:break-word" in css and "anywhere" not in css
    for width in ("40rem", "30rem", "20rem"):
        assert f"@container fig (width < {width})" in css


# ---------------------------------------------------------------------------
# Paper
# ---------------------------------------------------------------------------


def test_the_pdf_is_a4_with_page_numbers_everywhere_but_the_cover():
    printed = br.PRINT_CSS

    assert br.CSS.rstrip().endswith(printed.rstrip())
    assert "@page{size:A4;" in printed
    assert 'content:"Halaman " counter(page) " dari " counter(pages);' in printed
    first = "@page:first{@bottom-left{content:none}@bottom-right{content:none}}"
    assert first in printed


@pytest.mark.parametrize(
    ("title", "content"),
    [
        ("Cache 5 menit paling cocok", "Cache 5 menit paling cocok"),
        ('Pakai "B"', r"Pakai \22 B\22 "),
        (r"Pindah ke D:\data", r"Pindah ke D\3a \5c data"),
        ("a</style><b>", r"a\3c \2f style\3e \3c b\3e "),
    ],
)
def test_the_title_is_plain_text_at_the_foot_of_every_page(title, content):
    page = br.render_report(minimal(judul=title), SKILL)

    assert f'@page{{@bottom-left{{content:"{content}"}}}}</style>' in page
    assert page.count("</style>") == 1


def test_every_table_repeats_its_headers_on_the_next_page():
    table = {"kolom": ["Nama", "p95"], "baris": [["A", "820 ms"]]}
    section = {"judul": "Hasil", "isi": [{"tabel": table}, chart()]}
    page = br.render_report(minimal(bagian=[section]), SKILL)

    heads = re.findall(r"<table><thead><tr>(.*?)</tr></thead><tbody><tr>", page)
    assert heads == [
        '<th>Nama</th><th class="n">p95</th>',
        '<th>Label</th><th class="n">p95</th>',
        "<th>Istilah</th><th>Arti</th>",
    ]
    assert page.count("<table") == page.count("</tbody></table>") == 3


def test_a_table_may_continue_on_the_next_page_but_its_rows_stay_whole():
    rules = re.findall(r"([^{}]+)\{[^{}]*break-inside:avoid", br.CSS)
    whole = [name for rule in rules for name in rule.strip().split(",")]

    assert {"tr", "figure", "p", "li", ".answer"} <= set(whole)
    assert "table" not in whole and ".wrap" not in whole


def test_a_long_path_in_a_table_breaks_after_its_slashes_on_paper_only():
    path = r"C:\Users\NAMA\AppData\Local\aplikasi.json"
    url = "https://contoh.id/panduan/membuat-laporan"
    table = {"kolom": ["Berkas", "Isi"], "baris": [[f"`{path}`", url], ["a/b", "ya"]]}
    source = {"teks": "Panduan", "lokasi": url}
    page = br.render_report(with_block({"tabel": table}, referensi=[source]), SKILL)

    assert "<code>" + path.replace("\\", "\\<wbr>") + "</code>" in page
    assert "<td>https://<wbr>contoh.id/<wbr>panduan/<wbr>membuat-laporan</td>" in page
    assert "<td>a/b</td>" in page and f'<a href="{url}">{url}</a>' in page
    assert "wbr{display:none}" in br.CSS[: -len(br.PRINT_CSS)]
    assert "wbr{display:inline}" in br.PRINT_CSS


def test_a_tall_image_fits_on_one_page():
    assert "figure img{display:block;max-height:220mm" in br.PRINT_CSS


def test_paper_leaves_out_only_what_a_reader_would_have_to_open():
    hidden = re.findall(r"^(.+)\{display:none\}", br.PRINT_CSS, re.MULTILINE)

    assert hidden == ["details,.viz-tip"]


# ---------------------------------------------------------------------------
# Wrapper
# ---------------------------------------------------------------------------


def test_the_wrapper_checks_fenced_json():
    text = "```json\n" + json.dumps(minimal()) + "\n```"

    assert skill.periksa_laporan(text).endswith("LOLOS")
    assert skill.periksa_laporan('{"judul": ').startswith("GAGAL")
    assert skill.periksa_laporan("bukan json").startswith("GAGAL      isian bukan JSON")


def test_the_wrapper_writes_inside_the_output_folder(tmp_path, monkeypatch):
    monkeypatch.setenv("LAPORAN_OUTPUT_DIR", str(tmp_path))

    result = skill.buat_laporan(minimal(), "uji-cache")

    assert (tmp_path / "uji-cache" / "report.html").is_file()
    assert (tmp_path / "uji-cache" / "report.json").is_file()
    assert result.splitlines()[-1].startswith("OK")


def test_the_wrapper_refuses_folder_names_that_leave_the_output(tmp_path, monkeypatch):
    monkeypatch.setenv("LAPORAN_OUTPUT_DIR", str(tmp_path))

    for name in ("../luar", "a/b", ".."):
        assert skill.buat_laporan(minimal(), name).startswith("GAGAL      nama folder")
    assert not any(tmp_path.parent.glob("luar"))


def test_the_wrapper_writes_nothing_when_the_report_fails(tmp_path, monkeypatch):
    monkeypatch.setenv("LAPORAN_OUTPUT_DIR", str(tmp_path))

    result = skill.buat_laporan(minimal(judul=""), "kosong")

    assert result.endswith("BELUM LOLOS")
    assert not (tmp_path / "kosong").exists()


def test_the_wrapper_does_not_change_the_input():
    report = minimal()
    before = copy.deepcopy(report)

    skill.periksa_laporan(report)

    assert report == before


# ---------------------------------------------------------------------------
# Browser only from absolute PATH folders
# ---------------------------------------------------------------------------

EXE = ".EXE" if os.name == "nt" else ""


def install(folder: Path, name: str) -> Path:
    """An empty program file that find_program accepts on this system."""
    folder.mkdir(parents=True, exist_ok=True)
    program = folder / f"{name}{EXE}"
    program.write_text("", encoding="utf-8")
    program.chmod(0o755)
    return program


def test_the_browser_comes_from_path_and_never_from_the_working_folder(tmp_path, monkeypatch):
    for name in br.BROWSER_NAMES:
        install(tmp_path / "work", name)
        install(tmp_path / "work" / "relative", name)
    (tmp_path / "bin").mkdir()
    monkeypatch.chdir(tmp_path / "work")
    monkeypatch.setenv("PATH", os.pathsep.join(["relative", str(tmp_path / "bin")]))
    monkeypatch.setenv("PATHEXT", ".EXE")
    monkeypatch.delenv("CHROME_PATH", raising=False)
    found = br.find_browser()
    assert found is None or not Path(found).resolve().is_relative_to(tmp_path.resolve())

    msedge = install(tmp_path / "bin", "msedge")

    assert os.path.normcase(br.find_browser()) == os.path.normcase(str(msedge))
