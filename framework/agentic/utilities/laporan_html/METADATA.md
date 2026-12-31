---
name: laporan-html
description: Technical report as one report.html file (and report.pdf on request) in a deck presentation look (a dark cover with the title, chips and a table of contents, then white cards on a light lavender page; the dark mode keeps its own colors and gets the cover only) and a fixed order - a title that states the answer, an answer box for decision makers, a numbered reading path, numbered sections, details for the technical team, then an appendix with the glossary first (each term with its meaning, an everyday comparison and an example) and the references last. Bar and line charts with a table view, flow diagrams, tables and images are embedded in the one file, with colors checked for colorblind readers and a light and dark mode. Use whenever the user asks for a report ("report", "laporan") on a test, an A/B test, a benchmark, a model or setting comparison, an incident or a work summary, even when they only say "buat report" or "jadikan HTML". The model only fills report.json; a script checks it with plain-language repair messages and builds the page. Standard library only; PDF needs Edge or Chrome.
version: 1.4.0
license: MIT
requires:
  python: ">=3.9"
  pip: []                      # standard library only
  optional:
    - Microsoft Edge, Google Chrome or Chromium (report.pdf only; 131 or newer for the title and page number at the foot of each page)
    - langchain-core (only for the tools periksa_laporan_tool and buat_laporan_tool)
  model: none                  # no language model in the script; the agent fills report.json
entry: laporan_html_skill.py
functions:
  - periksa_laporan(isi_json, folder) -> str (PERINGATAN and GAGAL lines, then LOLOS or BELUM LOLOS)
  - buat_laporan(isi_json, folder_keluar, pdf) -> str (report.json, report.html and report.pdf under LAPORAN_OUTPUT_DIR, or the problems)
tools:
  - periksa_laporan_tool (laporan_html_skill.py; None without langchain-core)
  - buat_laporan_tool (laporan_html_skill.py; None without langchain-core)
scripts:
  - scripts/build_report.py (report.json -> report.html, --pdf for report.pdf, --periksa to check only; also importable: load_report, check_report, render_report, write_report, print_pdf)
assets: [contoh/kosong.json, contoh/report.json]
env:
  CHROME_PATH: path to the browser executable used for the PDF
  LAPORAN_OUTPUT_DIR: output folder for buat_laporan (default ./hasil)
inputs:
  - report.json (shape of contoh/kosong.json; blocks paragraf, poin, catatan, tabel, grafik, alur, gambar; glossary entries istilah, arti, perumpamaan, contoh; a tabel may carry live with sumber and dibaca)
outputs: [html, pdf]
limits:
  answer_points: 2 to 5 (warning)
  sentence_words: 30 (warning)
  chart_series: 3 colored plus 1 grey baseline
  bars_per_chart: 12 (warning)
  flow_steps: 2 to 5
  table_columns: 4 (warning)
  table_cells: 'a number needs its unit in the cell; row-number columns titled # or No are not checked (warning)'
  table_units: one unit per column (warning)
  image_size: 5 MB (warning)
  glossary: istilah and arti required; perumpamaan and contoh (warning)
  live_numbers: a tabel with live needs sumber and dibaca (YYYY-MM-DD HH:MM)
  image_path: inside the folder of report.json; absolute paths and paths that leave it are refused
  unit: text of at most 12 characters, escaped in the page
verified: 2026-12-13 - contoh/report.json built to report.html and report.pdf with Microsoft Edge headless on Windows 11; light and dark rendering checked by screenshot; chart colors checked for protan, deutan and tritan separation (Machado 2009) and 3:1 contrast on both surfaces; tests/ cover the checks, the page order, escaping, charts, flows, images, the wrapper and the exit codes without a browser or model; 2026-12-19 - contoh/report.json and a harder report (4 series with negative values, 12 month labels, 8 date labels, a 5-step flow) measured in Chromium 156 at 240, 320, 360, 414, 768, 1024, 1280 and 1920 px - the page never scrolls sideways, chart text stays at least 11 px, and no chart label overlaps another or breaks inside a word; dark mode and the PDF pages checked by screenshot; tests/ also cover the narrow-screen chart layout, the PDF wait and the absolute PDF path; 2026-12-20 - version 1.1.0 - contoh/report.json passes with no warnings after its 5-column table was split in two; tests/ cover the column, bare-number and mixed-unit warnings and the reading path; the reading path checked in Chromium at 240 px in light mode and at desktop width in dark mode - the links wrap and the page does not scroll sideways; 2026-12-20 - version 1.2.0 - contoh/report.json passes with no warnings, with a comparison and an example for every term and one live table; tests/ cover the glossary warnings, escaping in the new glossary lines, and the live check and its note; in Chromium at 240 px in light mode and at 1280 px in dark mode the glossary stays two columns, the live table and the glossary fit their boxes, and the page does not scroll sideways; report.pdf built with Microsoft Edge and its live table and glossary pages checked by screenshot; 1.2.1 looks up the browser on PATH only in absolute folders (in 1.2.0 an msedge.exe in the working folder could be run for the PDF on Windows); 2026-12-31 - version 1.3.0 - deck look: contoh/report.json measured in Chromium 156 at 1280 px in light and dark mode, at 240 px in light mode and at 375 px in dark mode - the page does not scroll sideways, nothing leaves the cover, chart text stays at least 11 px, and the dark mode keeps its colors with the cover on top; report.pdf built with Microsoft Edge - the cover fills page 1 and the white cards print without shadows (7 pages, 635 KB); tests/ cover the cover text and chips, the contents links in page order, escaping in the cover, the light-only deck colors, the print rules and table headers that keep their letters; 2026-12-31 - version 1.4.0 - PDF on A4 paper: contoh/report.json (5 pages, 7 before), a report of 38 pages with 13 images, and a harder report (a six-line title with quotes and markup, 42 lines of contents, a table with 8 columns, a table with 60 rows, a row longer than a page, Windows paths in cells, a 1080x2400 image) printed with Microsoft Edge 159, and every page checked by screenshot - the title and the page number stand at the foot of every page after the cover, column headers repeat when a table continues, images and rows that fit on one page stay whole, long paths break after their slashes, and the headings become bookmarks; known limits: the cover runs on to page 2 when a long title meets about 40 lines of contents, and a table wider than the paper is still cut off at the right; report.html compared with version 1.3.0 in Edge at 1280 px in light and dark mode, at 768 and 375 px in light mode and at 240 px in dark mode - every element of contoh/report.json and of the 38-page report keeps its place, size and color, and a table with long paths moves by at most a quarter of a pixel; tests/ cover the paper size, the page numbers, escaping of the title in the page foot, the repeated headers, the line breaks in paths, the image height and what is left out on paper
---
