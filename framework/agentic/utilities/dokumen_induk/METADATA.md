---
name: dokumen-induk
description: System handbook as numbered HTML pages that always read in the same order - a title, one purpose sentence, a summary, a numbered reading path, then the content, with dates, sources and commits folded away. Every page opens with the deck cover that laporan_html uses (a dark cover with a kicker, the title, the purpose sentence, chips with the date and counts, and a Contents card that links every heading), and the content sits on white cards over a light lavender page; the dark mode keeps its own colors and gets the cover only. index.html lists every page, the HTML and PDF reports found in the report folders, the pictures and videos and the glossary, and all of it is searchable. Each page records the commit it describes; the build flags pages whose code changed since then and copies the old committed version of a changed page to archive/. Pages can hold a flow picture whose dots follow the measured traffic, a capacity simulator that names the jam and gives max input and max output, and a topology picture of how many copies of each part run. Personal reports only go into index-local.html. One beginner glossary with everyday comparisons, and one HTML page per picture or video. Use whenever the user asks for a handbook, a parent document ("dokumen induk"), system or architecture documentation, a searchable list of reports, or a beginner glossary. The model only fills handbook.json; a script checks it with plain-language repair messages and builds the pages. Standard library only; the commit check and the archive need git.
version: 1.3.0
license: MIT
requires:
  python: ">=3.9"
  pip: []                      # standard library only
  optional:
    - git (commit check and archive of old versions)
    - langchain-core (only for the tools periksa_dokumen_induk_tool and buat_dokumen_induk_tool)
  model: none                  # no language model in the script; the agent fills handbook.json
entry: dokumen_induk_skill.py
functions:
  - periksa_dokumen_induk(path, strict) -> str (PERINGATAN and GAGAL lines, then LOLOS or BELUM LOLOS)
  - buat_dokumen_induk(path, strict, fetch) -> str (the pages next to handbook.json, or the problems)
tools:
  - periksa_dokumen_induk_tool (dokumen_induk_skill.py; None without langchain-core)
  - buat_dokumen_induk_tool (dokumen_induk_skill.py; None without langchain-core)
scripts:
  - scripts/build_handbook.py (handbook.json -> numbered pages, index.html, glossary.html and media pages; --periksa to check only, --strict, --fetch, -o; also importable - check_spec, prepare, write_site, render_site, page_hash)
  - scripts/handbook_diagrams.py (the flow and topology blocks: their checks, the SVG and HTML, and the small script that moves the dots)
  - scripts/handbook_simulator.py (the simulator block: a formula parser without eval, simulate() and its sentences, the same model in JavaScript, and the checks at every min and max combination)
  - scripts/handbook_library.py (git calls that never search the working folder for git.exe and run without hooks, fsmonitor, signature checks or ext::, a fetch that skips repositories whose local config can start programs, the commit check, the report library scan and the archive of old versions)
assets: [contoh/handbook.json, contoh/pictures/plot-map.svg, contoh/reports/]
env:
  DOKUMEN_INDUK_ROOT: folder that handbook.json must be inside for the Python functions and tools (default the working folder)
inputs:
  - handbook.json (shape of contoh/handbook.json; blocks p, list, steps, note, warn, code, table, figure, flow, topology, simulator)
outputs: [html]
limits:
  summary_points: 2 to 5 (warning)
  sentence_words: 30 (warning)
  table_columns: 4 (warning)
  table_cells: 'a number needs its unit in the cell; row-number columns titled # or No are not checked (warning)'
  table_units: one unit per column (warning)
  live_numbers: a source and a read_at time (YYYY-MM-DD HH:MM) are required
  media_files: png, jpg, jpeg, gif, svg, webp, mp4 or webm inside the folder of handbook.json
  library: team folders inside the folder of handbook.json; HTML and PDF files only
  overwrite: HTML files in the output folder that build_handbook.py did not write are never overwritten
  flow_nodes: 2 to 12, one per cell of a 6 by 6 grid, labels of at most 3 lines of 17 letters
  flow_edges: from and to are two known ids, one arrow per direction, rate is a measured number of 0 or more
  topology: 1 to 8 tiers of 1 to 12 parts, count 1 to 9999, a source (warning)
  simulator: per second, minute, hour or day; 1 to 8 inputs with min below max and a source; 1 to 8 stages; formulas of at most 120 letters that use input ids except arrivals; capacity above 0 and factor and queue 0 or more at the starting values and at every min and max combination
verified: 2026-12-31 - version 1.3.0 - deck look: contoh/handbook.json built and measured in Chromium 156 at 240, 375, 768 and 1280 px in light mode and at 375 and 1280 px in dark mode - no page scrolls sideways, nothing leaves the cover, flow text stays at least 12 px, every Contents link lands on a heading of its own page, and the dark mode keeps its colors with the cover on top; overview.html and index.html printed with Microsoft Edge - the cover fills page 1, the white cards print without shadows, and the top bar, pager and search box stay off paper, which 1.2.1 printed because .top and .pager were styled after the print rule; tests/ cover the cover text and chips on every kind of page, the contents links in page order, the short cover, escaping in the cover, the local copy, the light-only deck colors, the print rules and table headers that keep their letters - version 1.2.1 - a planted core.sshCommand, remote.origin.uploadpack or protocol.ext.allow ran a program during --fetch in 1.2.0 and is refused in 1.2.1, as are credential.helper and the other listed keys; a reference-transaction hook does not run during fetch; the user's global config is not judged - version 1.2.0 - contoh/handbook.json passes with no warnings and builds 4 pages, index.html, glossary.html and one media page; tests/ cover the simulator (the formula parser and its messages, the order of operations, division by zero, the jam, max input and the stage that limits it, max output, what reaches the next stage, the page, escaping inside the model JSON, every check, and the same numbers and sentences from the JavaScript run in Node), the flow (line width and dots follow the rate, two-way arrows side by side, the tall drawing, escaping, every check) and the topology (one square per copy up to 12, every check), the page order, the reading path, escaping and unsafe links, every check, the library scan, the local index, the glossary, the media pages, the commit check and the archive in throwaway git repositories, the overwrite guard, the wrapper and the exit codes, and replace every value of the example with odd values to make sure the checks report problems instead of crashing; pages checked in Chromium at desktop width in dark and light mode and at 240 and 320 px in light mode, including the moving dots, Pause and Play, the still start with reduced motion, and the simulator inputs, the clamping to min and max, and Reset
---
