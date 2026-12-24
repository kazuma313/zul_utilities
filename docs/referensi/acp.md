# Agent ACP

`zul acp` menjalankan enam agent Zul untuk editor lewat Agent Client Protocol (ACP). ACP adalah protokol antara editor, misalnya Zed, dan agent yang berjalan sebagai proses terpisah lewat stdin dan stdout. Setiap agent hanya membawa tool untuk satu jenis pekerjaan, jadi model tidak perlu memilih dari semua tool Zul sekaligus.

Setiap agent bisa dijalankan dengan salah satu dari dua engine:

- **Engine API**: Zul memanggil model lewat endpoint yang kompatibel dengan OpenAI, misalnya Ollama, lalu menjalankan tool agent itu sendiri.
- **Engine code assistant**: Zul meneruskan percakapan ke code assistant yang bisa ACP, misalnya `claude-agent-acp`, dan memberinya tool agent itu lewat MCP server.

Kodenya ada di `framework/src/zul/agents/` (katalog agent, pemuat tool, dan engine API) dan di `framework/src/zul/commands/acp.py`. Protokolnya ditangani adapter `zul.adapters.acp`, satu-satunya file yang mengimpor SDK `agent-client-protocol` (Apache 2.0). Cara memakainya di editor ada di [Menjalankan agent Zul di editor](../panduan/menjalankan-agent-lewat-acp.md).

## Perintah

Perintah `zul acp` punya lima subperintah:

| Perintah | Kegunaan | Butuh extra |
|---|---|---|
| `zul acp list` | Mencetak enam agent, gunanya, dan nama tool-nya. | Tidak ada |
| `zul acp check NAMA` | Memuat tool satu agent, lalu mencetak tool yang siap dan yang gagal. Perintah ini tidak butuh editor. | Tidak ada |
| `zul acp serve NAMA` | Menjalankan agent dengan engine API lewat stdin dan stdout. Perintah ini dijalankan oleh editor, bukan olehmu. | `acp`, `llm` |
| `zul acp serve NAMA -- PERINTAH` | Menjalankan agent dengan engine code assistant. `PERINTAH` adalah perintah code assistant ACP beserta argumennya. | `acp`, `mcp` |
| `zul acp tools NAMA` | Menjalankan MCP server berisi tool satu agent. Perintah ini dijalankan oleh code assistant yang diteruskan `zul acp serve`. | `mcp` |
| `zul acp config NAMA` | Mencetak config `agent_servers` untuk `settings.json` Zed. | Tidak ada |

`NAMA` adalah `kode`, `dokumen`, `data`, `media`, `belajar`, atau `riset`.

Tool dari skill pool adalah tool LangChain, jadi semua agent selain `kode` juga butuh extra `llm`, termasuk di `zul acp check` dan `zul acp tools`. Cara paling mudah adalah memasang ketiganya sekaligus: `zul[acp,llm,mcp]`.

Skill pool di `framework/agentic/` tidak ikut package. Agent selain `kode` hanya bisa memuat tool-nya jika Zul dijalankan dari checkout repository, misalnya lewat config dari `zul acp config NAMA --repo PATH`.

`zul acp serve` dan `zul acp tools` tidak mencetak apa pun ke stdout, karena stdout dipakai protokol. Selama agent berjalan, `print()` dari tool dan output program yang dijalankan tool masuk ke stderr.

Tool berjalan di folder proyek yang dibuka di editor, jadi kedua perintah itu tidak mengambil program dari folder tersebut. Keduanya mengisi `NoDefaultCurrentDirectoryInExePath=1` dan mengganti `shutil.which` dengan `find_program`, yang hanya mencari di folder `PATH` yang absolut. Tanpa itu, di Windows, proyek yang berisi `node.exe` atau `ffmpeg.exe` bisa menjalankan programnya sendiri saat sebuah tool memanggil `node` atau `ffmpeg`.

### Opsi `zul acp serve`

| Argumen atau opsi | Environment variable | Default | Keterangan |
|---|---|---|---|
| `NAMA` | Tidak ada | Wajib | Nama agent. |
| `PERINTAH` | Tidak ada | Tidak ada | Perintah code assistant ACP, ditulis setelah `--`, misalnya `-- gemini --acp`. Jika diisi, engine code assistant yang dipakai, dan opsi model di bawah diabaikan. |
| `--model` | `LLM_MODEL` | Tidak ada | Nama model untuk engine API. |
| `--base-url` | `LLM_BASE_URL` | Tidak ada | Alamat endpoint yang kompatibel dengan OpenAI, misalnya `http://localhost:11434/v1` untuk Ollama. |
| `--temperature` | `LLM_TEMPERATURE` | Tidak ada | Temperature model. Jika kosong, Zul tidak mengirim temperature, dan model memakai nilai bawaannya. |
| Tidak ada | `LLM_API_KEY` | Kosong | API key endpoint. Nilai ini hanya dibaca dari environment variable. |

Tanpa `PERINTAH`, `--model` dan `--base-url` wajib diisi, langsung atau lewat environment variable-nya.

### Opsi `zul acp config`

| Argumen atau opsi | Default | Keterangan |
|---|---|---|
| `NAMA` | Wajib | Nama agent. |
| `PERINTAH` | Tidak ada | Perintah code assistant ACP, ditulis setelah `--`. Perintah ini ikut ditulis di `"args"`. |
| `--repo` | Tidak ada | Path checkout repository Zul. Jika diisi, agent dijalankan dengan `uv --directory PATH run --no-dev --extra acp --extra llm --extra mcp zul acp serve NAMA`, bukan dengan `zul acp serve NAMA`. |

Keluarannya adalah JSON dengan kunci `"agent_servers"`. Nama agent di editor adalah judul agent, misalnya `Zul Data`. Keluaran `zul acp config data` adalah sebagai berikut:

```json
{
  "agent_servers": {
    "Zul Data": {
      "type": "custom",
      "command": "zul",
      "args": [
        "acp",
        "serve",
        "data"
      ],
      "env": {
        "LLM_BASE_URL": "http://localhost:11434/v1",
        "LLM_MODEL": "NAMA_MODEL",
        "LLM_API_KEY": ""
      }
    }
  }
}
```

Config untuk engine API berisi `"env"` dengan tiga environment variable engine API. Ganti `NAMA_MODEL` dengan nama model, dan isi `LLM_API_KEY` jika endpoint-nya meminta API key. Config untuk engine code assistant tidak berisi `"env"`.

### Keluaran `zul acp check`

Baris pertama menyebut jumlah tool yang siap. Setiap tool yang siap ditulis dengan jenis ACP-nya, dan dengan `minta izin` atau `langsung`. Tool yang gagal dimuat ditulis dengan `GAGAL` dan alasannya. Keluaran `zul acp check belajar` di environment tanpa `youtube-transcript-api` adalah sebagai berikut:

```text
Agent belajar: 3 dari 4 tool siap.
  ok     create_silabus (edit, minta izin)
  ok     create_materi (edit, minta izin)
  ok     create_mind_map (edit, minta izin)
  GAGAL  get_youtube_transcript: library youtube_transcript_api belum ter-install
```

Tabel berikut mencantumkan alasan yang mungkin muncul setelah `GAGAL`:

| Alasan | Penyebab |
|---|---|
| `library NAMA belum ter-install` | Library yang diimpor skill belum ada di environment. |
| `butuh langchain-core (extra llm)` | `langchain-core` belum ter-install, jadi skill tidak membuat tool LangChain-nya. |
| `skill pool tidak ada di instalasi ini; jalankan Zul dari checkout repository-nya` | Zul ter-install sebagai package, tanpa folder `framework/agentic/`. |
| `JENIS: PESAN` | Galat lain saat modul skill diimpor, dengan nama jenis exception dan pesannya. |

`zul acp serve` dan `zul acp tools` melewati tool yang gagal dimuat dan tetap berjalan dengan tool lainnya. Setiap tool yang dilewati ditulis ke stderr dengan awalan `Tool dilewati:`.

### Kode keluar

| Kode | Arti | Perintah |
|---|---|---|
| `0` | Berhasil. | Semua |
| `1` | Ada tool yang gagal dimuat. | `check` |
| `1` | Extra yang dibutuhkan belum ter-install. Pesannya diawali `Agent ACP butuh extra acp, llm, dan mcp`. | `serve`, `tools` |
| `2` | Nama agent tidak dikenal. Pesannya `Agent 'NAMA' tidak ada. Pilih salah satu: kode, dokumen, data, media, belajar, riset.` | `check`, `serve`, `tools`, `config` |
| `2` | Engine API dijalankan tanpa model atau alamat endpoint. Pesannya diawali `Engine API butuh --model dan --base-url`. | `serve` |

## Agent

Tabel berikut mencantumkan keenam agent:

| Agent | Nama di editor | Pekerjaan |
|---|---|---|
| `kode` | Zul Kode | Membaca modul, dokumentasi, dan aturan gaya Zul, lalu memeriksa kode dan struktur proyek. |
| `dokumen` | Zul Dokumen | Menyusun laporan HTML, dokumen induk, infografis satu lembar, dan presentasi PPTX. |
| `data` | Zul Data | Menghitung, mengambil harga emas, indeks, saham IDX, dan crypto, menghitung pindah aset, lalu menggambar grafik crypto. |
| `media` | Zul Media | Menyiapkan footage video Clip dan Photo Dump, dan mengubah foto HEIC menjadi JPG. |
| `belajar` | Zul Belajar | Menyusun silabus, materi pelajaran, dan mind map, dan mengambil transcript video YouTube. |
| `riset` | Zul Riset | Menyiapkan dokumen untuk vector database, lalu menyusun deck proposal riset dan poster riset. |

Setiap agent punya instruksi sendiri, yang dikirim ke model sebelum percakapan dimulai. Instruksinya ada di `AGENTS` di `zul.agents.catalog`.

### Tool per agent

Kolom **Jenis** adalah jenis tool di ACP. Tool berjenis `edit`, `delete`, `move`, atau `execute` meminta izin sebelum dijalankan. Kolom **Modul** menyebut modul di paket `zul`, atau modul di `framework/agentic/` untuk tool dari skill pool.

| Agent | Tool | Jenis | Izin | Modul |
|---|---|---|---|---|
| `kode` | `conventions` | `read` | Langsung | `zul.assistant.knowledge` |
| `kode` | `list_modules` | `read` | Langsung | `zul.assistant.knowledge` |
| `kode` | `module_guide` | `read` | Langsung | `zul.assistant.knowledge` |
| `kode` | `read_source` | `read` | Langsung | `zul.assistant.knowledge` |
| `kode` | `list_docs` | `read` | Langsung | `zul.assistant.knowledge` |
| `kode` | `read_doc` | `read` | Langsung | `zul.assistant.knowledge` |
| `kode` | `search_docs` | `search` | Langsung | `zul.assistant.knowledge` |
| `kode` | `find_examples` | `search` | Langsung | `zul.assistant.knowledge` |
| `kode` | `list_projects` | `read` | Langsung | `zul.assistant.knowledge` |
| `kode` | `read_project` | `read` | Langsung | `zul.assistant.knowledge` |
| `kode` | `check_code` | `read` | Langsung | `zul.assistant.knowledge` |
| `kode` | `layout_rules` | `read` | Langsung | `zul.assistant.layout` |
| `kode` | `check_layout` | `read` | Langsung | `zul.assistant.layout` |
| `dokumen` | `periksa_laporan_tool` | `read` | Langsung | `utilities.laporan_html.laporan_html_skill` |
| `dokumen` | `buat_laporan_tool` | `edit` | Minta izin | `utilities.laporan_html.laporan_html_skill` |
| `dokumen` | `periksa_dokumen_induk_tool` | `read` | Langsung | `utilities.dokumen_induk.dokumen_induk_skill` |
| `dokumen` | `buat_dokumen_induk_tool` | `edit` | Minta izin | `utilities.dokumen_induk.dokumen_induk_skill` |
| `dokumen` | `periksa_infografis_tool` | `read` | Langsung | `skills.infografis_satu_lembar.infografis_satu_lembar_skill` |
| `dokumen` | `buat_infografis_tool` | `edit` | Minta izin | `skills.infografis_satu_lembar.infografis_satu_lembar_skill` |
| `dokumen` | `create_pptx_js` | `edit` | Minta izin | `skills.pptx_claude.scripts.langchain_tool` |
| `data` | `math_calculator` | `other` | Langsung | `utilities.calculator.math_skill` |
| `data` | `get_market_price` | `fetch` | Langsung | `utilities.market_price.market_price_skill` |
| `data` | `get_price_history` | `fetch` | Langsung | `utilities.market_price.market_price_skill` |
| `data` | `calculate_asset_move` | `fetch` | Langsung | `utilities.market_price.market_price_skill` |
| `data` | `get_crypto_snapshot` | `fetch` | Langsung | `utilities.crypto_snapshot.crypto_snapshot_skill` |
| `data` | `get_crypto_chart` | `edit` | Minta izin | `utilities.crypto_chart.crypto_chart_skill` |
| `media` | `pratinjau_clip_tool` | `edit` | Minta izin | `skills.clip.clip_skill` |
| `media` | `siapkan_footage_clip_tool` | `edit` | Minta izin | `skills.clip.clip_skill` |
| `media` | `pratinjau_dump_tool` | `edit` | Minta izin | `skills.photo_dump.photo_dump_skill` |
| `media` | `siapkan_dump_tool` | `edit` | Minta izin | `skills.photo_dump.photo_dump_skill` |
| `media` | `konversi_heic_tool` | `edit` | Minta izin | `utilities.heic_ke_jpg.heic_ke_jpg_skill` |
| `belajar` | `create_silabus` | `edit` | Minta izin | `skills.silabus_belajar.silabus_belajar_skill` |
| `belajar` | `create_materi` | `edit` | Minta izin | `skills.materi_belajar.materi_belajar_skill` |
| `belajar` | `create_mind_map` | `edit` | Minta izin | `skills.mind_map.scripts.langchain_tool` |
| `belajar` | `get_youtube_transcript` | `fetch` | Langsung | `utilities.youtube_transcript.youtube_transcript_skill` |
| `riset` | `contextualize_document` | `edit` | Minta izin | `skills.contextual_retrieval.contextual_retrieval_skill` |
| `riset` | `create_research_pptx` | `edit` | Minta izin | `skills.pptx_research.scripts.langchain_tool` |
| `riset` | `create_research_poster` | `edit` | Minta izin | `skills.resaerch_poster.scripts.langchain_tool` |

Engine API menambahkan tiga tool file ke setiap agent. Rinciannya ada di [Tool file engine API](#tool-file-engine-api).

Beberapa skill di pool memisahkan modulnya ke folder `scripts/` dan mengimpornya dengan nama pendek, misalnya `spec_normalizer`. Nama yang sama dipakai di lebih dari satu skill. Setelah setiap skill dimuat, pemuat tool menghapus modul bernama pendek dari pool itu dari `sys.modules`, supaya skill berikutnya memuat modulnya sendiri.

### Tool yang tidak dibagikan

Tool berikut ada di skill pool, tetapi tidak dimasukkan ke agent mana pun, karena membutuhkan aplikasi chat agentic (folder `app/`, upload, dan MinIO) dan tidak bisa dimuat di luar aplikasi itu: `web_search`, `view_image`, `read_xlsx`, `create_xlsx`, `analyze_data`, `generate_chart`, `read_docx`, `create_docx`, dan `dispatch_research_subagents`.

## Engine API

Engine API berjalan di proses `zul acp serve NAMA`. Setiap sesi dari editor punya folder kerja dan riwayat percakapannya sendiri. Riwayat hanya disimpan di memori, jadi hilang saat editor menghentikan proses agent.

Model menerima instruksi agent, path folder kerja sesi, dan aturan pemakaian tool sebagai system prompt. Prompt dari editor diubah menjadi teks: teks biasa dikirim apa adanya, tautan file ditulis sebagai `[nama](uri)`, dan isi file yang disertakan editor ditulis setelah baris `Isi URI:`.

Satu prompt diproses seperti ini:

1. Zul mengirim riwayat percakapan dan daftar tool ke model. Teks jawaban model langsung tampil di editor sepotong demi sepotong.
2. Jika model meminta tool, setiap tool ditampilkan di editor, dijalankan satu per satu, lalu ditutup dengan hasilnya. Hasil tool dikirim kembali ke model.
3. Langkah 1 dan 2 diulang sampai model menjawab tanpa meminta tool. Paling banyak `MAX_STEPS` kali, yaitu 20, per prompt.

Tabel berikut mencantumkan alasan berhenti yang dikirim ke editor:

| Alasan berhenti | Arti |
|---|---|
| `end_turn` | Model selesai menjawab. |
| `max_turn_requests` | Model sudah dipanggil `MAX_STEPS` kali dan masih meminta tool. |
| `cancelled` | Kamu membatalkan prompt dari editor. |

### Izin

Tool berjenis `edit`, `delete`, `move`, atau `execute` meminta izin sebelum dijalankan, dengan tiga pilihan:

| Pilihan | Akibatnya |
|---|---|
| Izinkan sekali | Tool dijalankan sekali ini. |
| Izinkan selama sesi ini | Tool itu dijalankan tanpa bertanya lagi sampai sesi selesai. |
| Tolak | Tool tidak dijalankan, dan model diberi tahu bahwa kamu menolaknya. |

### Hasil tool yang gagal

Tool yang gagal tidak menghentikan prompt. Model menerima pesan berikut sebagai hasil tool, dan tool itu ditandai gagal di editor:

| Kejadian | Pesan untuk model |
|---|---|
| Tool melempar exception. | `GAGAL: JENIS: PESAN` |
| Model memanggil tool yang tidak ada. | `GAGAL: tool 'NAMA' tidak ada. Tool yang ada: …` |
| Argumen dari model bukan JSON yang sah. | `GAGAL: argumen tool bukan JSON yang sah` |
| Kamu menolak izin. | `Pengguna menolak menjalankan tool ini. Jangan memanggilnya lagi dengan argumen yang sama; tanyakan apa yang pengguna inginkan.` |

Galat dari model sendiri, misalnya endpoint yang tidak bisa dihubungi, menghentikan prompt dan tampil sebagai galat di editor. Sesinya tetap bisa dipakai untuk prompt berikutnya.

### Folder kerja

Tool dijalankan dengan folder kerja proses dipindah ke folder kerja sesi, lalu dikembalikan setelah tool selesai. Karena itu, skill yang menulis ke path relatif menulis ke folder sesi. Satu proses agent menjalankan satu tool dalam satu waktu.

### Membatalkan prompt

Saat kamu membatalkan prompt, Zul berhenti memanggil model dan mengirim alasan berhenti `cancelled`. Tool yang sedang berjalan tetap diselesaikan dulu, lalu hasilnya dibuang. Tool yang belum mendapat hasil dicatat di riwayat dengan hasil `Dibatalkan pengguna sebelum selesai.`, jadi sesi itu tetap bisa dilanjutkan.

### Tool file engine API

Engine API menambahkan tiga tool ini ke setiap agent. Ketiganya hanya bekerja di dalam folder kerja sesi: path yang keluar dari folder itu, termasuk lewat `..`, ditolak dengan pesan `PATH berada di luar folder kerja FOLDER.`

| Tool | Jenis | Argumen | Hasil |
|---|---|---|---|
| `list_files` | `read` | `folder: str = "."` | Isi satu folder, satu nama per baris: folder lebih dulu, lalu file, masing-masing urut abjad. Nama folder diakhiri `/`. Folder kosong menghasilkan `(folder kosong)`. |
| `read_file` | `read` | `path: str` | Isi file teks UTF-8. Isi yang lebih panjang dari `READ_LIMIT` (100.000 karakter) dipotong, dan diakhiri `[dipotong: file ini N karakter]`. |
| `write_file` | `edit` | `path: str`, `content: str` | Menulis file teks UTF-8, menimpa file yang sudah ada, dan membuat folder induknya jika belum ada. Hasilnya `Tertulis N karakter ke PATH.`, dengan path lengkap file itu. |

Di engine code assistant, ketiga tool ini tidak ada. Code assistant memakai tool file miliknya sendiri.

## Engine code assistant

Dengan `zul acp serve NAMA -- PERINTAH`, Zul menjadi perantara antara editor dan code assistant:

1. Saat editor membuat sesi, Zul menjalankan `PERINTAH` di folder kerja sesi dengan semua environment variable milik `zul acp serve`, karena code assistant membaca API key atau login-nya sendiri. Satu sesi menjalankan satu proses code assistant. Variabel itu termasuk `NoDefaultCurrentDirectoryInExePath=1`, jadi di Windows, `cmd.exe` yang dijalankan code assistant juga tidak mencari program di folder proyek. Skrip di folder proyek dijalankan dengan path-nya, misalnya `.\gradlew`.
2. Zul membuat sesi di code assistant dengan satu MCP server bernama `zul-NAMA`. Server itu dijalankan dengan `python -P -m zul acp tools NAMA`, memakai Python yang sama dengan `zul acp serve`. Opsi `-P` membuat Python tidak mengimpor modul dari folder kerja sesi, misalnya folder `zul/` milik proyek.
3. Prompt pertama di setiap sesi diawali instruksi agent, ditambah kalimat bahwa tool Zul ada di MCP server `zul-NAMA` dan bahwa code assistant memakai tool file miliknya sendiri.
4. Teks jawaban, tool call, dan permintaan izin dari code assistant diteruskan ke editor tanpa diubah. Pembatalan dari editor diteruskan ke code assistant.

`PERINTAH` dicari dengan `find_program`, jadi hanya di folder `PATH` yang absolut. Jika tidak ditemukan, sesi gagal dibuat dengan pesan `Perintah 'NAMA' tidak ada di PATH.`

Di MCP server `zul-NAMA`, tool yang tidak meminta izin di engine API ditandai `readOnlyHint`. Exception dari tool dikembalikan sebagai hasil tool dengan `isError`, seperti di [MCP server](mcp.md#jawaban-galat).

## Python API

Modul berikut bisa dipakai langsung dari Python, misalnya untuk membuat agent ACP sendiri.

| Nama | Modul | Keterangan |
|---|---|---|
| `Agent` | `zul.agents.catalog` | Dataclass satu agent: `name`, `title`, `description`, `instructions`, dan `tools` berisi pasangan `"modul:atribut"` dan jenis ACP. |
| `AGENTS`, `NAMES` | `zul.agents.catalog` | Keenam agent, dan nama-namanya. |
| `get(name)` | `zul.agents.catalog` | Agent bernama `name`. Melempar `KeyError` berisi nama agent yang ada. |
| `asks_permission(kind)` | `zul.agents.catalog` | `True` jika tool berjenis `kind` harus meminta izin. |
| `load(agent)` | `zul.agents.tools` | Memuat tool agent. Mengembalikan daftar `Tool` yang siap dan daftar alasan tool yang gagal. |
| `call(tool, arguments)` | `zul.agents.tools` | Coroutine yang menjalankan tool dengan dict argumen dan mengembalikan hasilnya sebagai teks. |
| `as_function(tool)` | `zul.agents.tools` | Fungsi dengan signature argumen tool, untuk didaftarkan ke MCP server. |
| `find_program(cmd, mode, path)` | `zul.agents.tools` | Seperti `shutil.which`, tetapi hanya mencari di folder `PATH` yang absolut, tanpa folder kerja. Mengembalikan path program atau `None`. |
| `limit_programs_to_path()` | `zul.agents.tools` | Mengisi `NoDefaultCurrentDirectoryInExePath=1` dan mengganti `shutil.which` dengan `find_program` untuk seluruh proses. Dipanggil `zul acp serve` dan `zul acp tools` sebelum tool berjalan. |
| `ApiAgent(agent, loaded, turn)` | `zul.agents.runner` | Handler engine API untuk `serve`. `turn` adalah coroutine satu giliran model, misalnya `stream_turn` dengan model yang sudah diisi. |
| `serve(handler, name, title, version)` | `zul.adapters.acp` | Menjalankan handler sebagai agent ACP lewat stdin dan stdout. |
| `serve_relay(command, instructions, mcp_servers, name, title, version)` | `zul.adapters.acp` | Menjalankan perantara ke agent ACP lain. |
| `stream_turn(model, messages, tools, on_text)` | `zul.adapters.langchain_openai` | Satu giliran model dengan tool. Teks dikirim ke `on_text`, dan hasilnya dict berisi `content` dan `tool_calls`. |
| `tools_server(agent)` | `zul.commands.acp` | MCP server berisi tool agent, yang dijalankan `zul acp tools`. |

Handler untuk `serve` adalah objek dengan tiga coroutine:

| Method | Keterangan |
|---|---|
| `new_session(cwd)` | Membuat sesi untuk folder `cwd`, lalu mengembalikan id sesi. |
| `prompt(session_id, text, editor)` | Menjawab satu prompt lewat `editor`, lalu mengembalikan alasan berhenti. |
| `cancel(session_id)` | Membatalkan prompt yang sedang berjalan di sesi itu. |

`editor` punya empat coroutine: `say(text)` untuk teks jawaban, `tool_started(call_id, title, kind, arguments)` untuk menampilkan tool, `ask(call_id, title, kind, arguments)` untuk meminta izin, dan `tool_finished(call_id, output, failed)` untuk menutup tool dengan hasilnya. `ask` mengembalikan `"allow_once"`, `"allow_always"`, atau `"reject"`.

## Halaman terkait

- [Panduan: Menjalankan agent Zul di editor](../panduan/menjalankan-agent-lewat-acp.md)
- [Referensi: Perintah zul](cli.md)
- [Referensi: MCP server](mcp.md)
- [Panduan: Menghubungkan code assistant](../panduan/menghubungkan-code-assistant.md)
