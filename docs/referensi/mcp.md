# MCP server

MCP server Zul memberi code assistant akses baca ke modul, source code, dokumentasi, dan aturan gaya Zul lewat Model Context Protocol. Server berjalan lewat stdin dan stdout, dan dijalankan oleh code assistant dengan `zul mcp serve`. Server butuh extra `mcp`, yang meng-install SDK MCP resmi (`mcp`, berlisensi MIT).

Kode server ada di `framework/src/zul/assistant/`. `zul.assistant.server` merakit server lewat adapter `zul.adapters.mcp`, dan isi setiap tool ada di `zul.assistant.knowledge`, yang hanya memakai library standar Python.

## Perintah

Perintah `zul mcp` punya tiga subperintah:

| Perintah | Kegunaan | Butuh extra `mcp` |
|---|---|---|
| `zul mcp serve` | Menjalankan server lewat stdin dan stdout sampai client menutup koneksi. Perintah ini dijalankan oleh code assistant, bukan olehmu. | Ya |
| `zul mcp check` | Menjalankan server dengan client MCP di proses yang sama, lalu mencetak jumlah dan nama tool, resource, dan prompt, beserta satu hasil `search_docs`. | Ya |
| `zul mcp config CLIENT` | Mencetak config untuk sebuah client. | Tidak |

`zul mcp serve` tidak mencetak apa pun ke stdout, karena stdout dipakai protokol MCP.

### Opsi `zul mcp config`

| Argumen atau opsi | Tipe | Default | Keterangan |
|---|---|---|---|
| `CLIENT` | teks | Wajib | `claude-code`, `cursor`, `vscode`, atau `claude-desktop`. |
| `--repo` | path | Tidak ada | Path checkout repository Zul. Jika diisi, server dijalankan dengan `uv --directory PATH run --no-dev --extra mcp zul mcp serve`, bukan dengan `zul mcp serve`. |

Bentuk keluarannya per client:

| Client | Keluaran |
|---|---|
| `claude-code` | Perintah `claude mcp add --scope user zul -- …`, lalu isi `.mcp.json` dengan kunci `"mcpServers"`. |
| `cursor`, `claude-desktop` | JSON dengan kunci `"mcpServers"`. |
| `vscode` | JSON dengan kunci `"servers"` dan `"type": "stdio"` di setiap server. |

### Kode keluar

| Kode | Arti | Perintah |
|---|---|---|
| `0` | Berhasil. | Semua |
| `1` | Extra `mcp` belum ter-install. Pesannya diawali `MCP server butuh extra mcp`. | `serve`, `check` |
| `1` | Panggilan contoh `search_docs` gagal. | `check` |
| `2` | Client tidak dikenal. Pesannya `Client 'NAMA' tidak dikenal. Pilih: …`. | `config` |

## Tool

Semua tool hanya membaca: tidak ada yang menulis file atau menjalankan kode. Setiap tool ditandai `readOnlyHint`, tanda di protokol MCP bahwa tool itu tidak mengubah apa pun. Setiap tool mengembalikan teks Markdown.

| Tool | Argumen | Mengembalikan |
|---|---|---|
| `list_modules` | `package: str = ""`, `extra: str = ""` | Modul Zul per paket, dengan baris pertama docstring dan extra yang dibutuhkan. `package` (misalnya `computer_vision`) dan `extra` (misalnya `vision`) mempersempit daftarnya. |
| `module_guide` | `module: str` | Docstring modul, lalu signature dan docstring setiap fungsi dan kelas publik. Property ditulis sebagai `nama` (property). |
| `read_source` | `module: str`, `name: str = ""` | Tanpa `name`: seluruh source code modul, beserta path file-nya. Dengan `name`: satu fungsi atau kelas, atau satu method (`Kelas.method`), beserta dekorator dan nomor barisnya. |
| `list_docs` | Tidak ada | Semua halaman dokumentasi per bagian, dengan judulnya. |
| `read_doc` | `page: str` | Isi lengkap satu halaman, misalnya `panduan/menggambar-di-frame`. |
| `search_docs` | `query: str`, `limit: int = 8` | Bagian dokumentasi dan docstring modul yang paling cocok, dengan potongan isinya. Paling banyak `limit` bagian, dan paling banyak dua bagian dari halaman yang sama. |
| `find_examples` | `topic: str`, `limit: int = 5` | Blok kode Python dari dokumentasi yang cocok dengan topik. |
| `list_projects` | Tidak ada | Boilerplate aplikasi di `framework/project/`, dengan paragraf pertama README-nya, lalu catatan bahwa skill pool tidak ikut paket. |
| `read_project` | `project: str`, `path: str = ""` | Tanpa `path`: README dan daftar file boilerplate. Dengan `path`: isi satu file, misalnya `src/cctv/pipeline.py`. |
| `conventions` | Tidak ada | Aturan menulis kode di dalam Zul. |
| `check_code` | `code: str`, `inside_zul: bool = True` | Daftar masalah bernomor, atau `Tidak ada masalah` jika kode lolos. Keduanya diakhiri kalimat `Diperiksa: …` yang menyebut pemeriksaan yang dijalankan. |
| `layout_rules` | Tidak ada | Aturan struktur proyek berinduk: halaman [Struktur proyek berinduk](../konsep/struktur-proyek-berinduk.md). |
| `check_layout` | `path: str = "."` | Rencana merapikan folder proyek menjadi induk `backend`, `frontend`, `mobile`, dan `assets`. |

`module` boleh ditulis lengkap, seperti `zul.computer_vision.zones`, atau tanpa awalan `zul`, seperti `computer_vision.zones`.

`limit` di `search_docs` dan `find_examples` harus 1 atau lebih. Nilai di atas 20 dipakai sebagai 20, dan hasil `search_docs` menyebutnya.

`search_docs` memotong setiap halaman per judul bagian, lalu menilai setiap bagian dan docstring modul dengan BM25. Kata yang jarang muncul di dokumentasi bernilai lebih tinggi daripada kata yang ada di mana-mana, dan bagian yang panjang tidak menang hanya karena panjang. Kata umum seperti `yang`, `di`, dan `sebuah` dibuang, dan imbuhan dilepas dengan aturan sederhana, supaya `menghitung` dan `penghitung` sama-sama cocok dengan `hitung`. Kata di judul bagian dihitung tiga kali, dan nama serta judul halaman dua kali. Karena itu `query` boleh berupa pertanyaan lengkap, seperti "menghitung orang yang melewati sebuah garis di video". Test Zul mengukur peringkatnya dengan 20 pertanyaan dan `retrieval_hit_stats` dari `zul.evaluation.hits`.

Contoh dari `find_examples` yang berjudul file, misalnya `garis_penghitung.py`, juga dijalankan oleh test Zul, jadi contoh itu berjalan dengan versi Zul yang ter-install.

### Jawaban galat

Permintaan yang tidak bisa dijawab dikirim sebagai galat, bukan sebagai hasil biasa, supaya client dan model tahu panggilan itu gagal:

| Kejadian | Jawaban |
|---|---|
| Modul, fungsi, halaman, boilerplate, atau file yang tidak ada. Untuk modul dan halaman, pesannya menyebut sampai tiga nama yang mirip. | Hasil tool dengan `isError`. Pesannya diawali `Error executing tool NAMA:` dari SDK MCP, lalu alasan dan cara memperbaikinya. |
| `query` atau `topic` tanpa kata kunci, `limit` di bawah 1, paket atau extra yang tidak dikenal, dan folder `check_layout` yang ditolak atau tidak ada. | Hasil tool dengan `isError`. |
| Resource `zul://docs/...` atau `zul://source/...` yang tidak ada. | Galat JSON-RPC `-32602` (invalid params). |
| Prompt yang tidak ada, atau prompt tanpa argumen wajibnya. | Galat JSON-RPC `-32602`, dengan nama prompt yang tersedia atau argumen yang belum diisi. |

Pencarian tanpa hasil bukan galat: `search_docs` menjawab `Tidak ada yang cocok`, dan `find_examples` menjawab `Tidak ada contoh`. Kode yang diperiksa `check_code` dan ternyata salah sintaks juga bukan galat, karena itu memang hasil pemeriksaannya.

### Isi `conventions`

`conventions` merangkai aturan dari sumber yang sama dengan yang dibaca kontributor, jadi aturannya tidak perlu disalin ulang saat halaman sumbernya berubah:

- Aturan fungsi kecil: setiap modul mengerjakan satu hal yang bisa dirangkai, tanpa kelas untuk satu kasus.
- Docstring `zul.adapters`: library pihak ketiga hanya diimpor di `zul/adapters/`, beserta daftar library yang boleh diimpor langsung.
- Bagian **Mengikuti gaya kode**, **Menulis komentar dan docstring**, **Mengikuti gaya penulisan**, **Yang boleh dan tidak boleh**, dan **Berkontribusi dengan bantuan AI** dari [Berkontribusi](../panduan/berkontribusi.md). Dengan begitu, assistant yang menulis kode untuk Zul membaca batas yang sama dengan yang dipakai reviewer.
- Aturan lisensi: tidak ada library berlisensi AGPL atau GPL.

### Pemeriksaan `check_code`

| Pemeriksaan | Berlaku untuk |
|---|---|
| Sintaks Python. Jika salah, hanya pesan ini yang dikembalikan, dengan nomor barisnya. | Semua kode |
| Paragraf komentar yang belum berbentuk anak tangga, beserta lipatan baris yang menggantikannya jika ada. | Semua kode |
| Docstring modul tanpa bagian `Gunanya:` atau `Cara pakai:`. | `inside_zul=True` |
| Library pihak ketiga yang diimpor langsung. Jika sudah ada adapter yang mengimpornya, adapter itu disebut, misalnya `zul.adapters.opencv` untuk `cv2`. | `inside_zul=True` |

Kalimat `Diperiksa: …` di akhir setiap jawaban menyebut pemeriksaan yang dijalankan. Dengan `inside_zul=False`, kalimat itu juga menyebut bahwa docstring modul dan impor library hanya diperiksa dengan `inside_zul=true`, supaya `Tidak ada masalah` tidak terbaca seolah keduanya sudah lolos.

### Pemeriksaan `check_layout`

`check_layout` memeriksa folder proyek di `path` dan mengembalikan teks Markdown dengan bagian yang berisi temuan saja:

| Bagian | Isi |
|---|---|
| Perlu dipindahkan | File atau folder di root yang jelas milik satu induk, beserta alasannya dan perintahnya: `git mv` untuk yang dilacak git, dan `mv` untuk yang belum, dengan catatan `Belum dilacak git`. Di atas daftar ada perintah `mkdir` untuk folder tujuan yang belum ada, berurutan dari yang paling luar, dan catatan jika folder itu tidak berada di repository git. |
| Perlu keputusan pemilik proyek | Folder yang cocok dengan lebih dari satu induk, yang tidak punya tanda, yang tujuannya sudah ada, atau yang berupa symlink. |
| Impor yang melompati batas induk | Impor berpath relatif antarinduk, dan `import backend`, `import frontend`, atau `import mobile` di Python, dengan nama file dan nomor barisnya. |
| Kekurangan di tiap induk | Induk tanpa `README.md` atau manifest dependency, file `.env` yang belum diabaikan `.gitignore` atau tanpa `.env.example`, dan file kode di dalam `assets`. |

Jika tidak ada temuan, jawabannya `Struktur sudah sesuai`. Tool ini tidak memindahkan atau mengubah file; yang memindahkannya adalah code assistant setelah pemilik proyek setuju. Isi `.env` tidak pernah dibaca.

File dan folder dihitung dilacak git jika muncul di `git ls-files`; folder cukup berisi satu file yang dilacak, karena `git mv` memindahkan folder itu utuh. `git ls-files` hanya membaca index git, dan dijalankan dengan fsmonitor dimatikan. Program `git` dicari hanya di folder PATH yang absolut dan berada di luar folder yang diperiksa, bukan di folder kerja. File di folder yang diabaikan `.gitignore` dihitung belum dilacak.

`path` harus berada di dalam folder kerja server atau di dalam salah satu folder di environment variable `ZUL_PROJECT_ROOTS` (dipisah `;` di Windows, `:` di Linux dan macOS). Folder lain, root drive, folder home, dan folder yang tidak ada dijawab sebagai galat. Path di pesannya tampil seperti yang diketik, termasuk path Windows seperti `C:\proyek\toko`. Nama file yang berisi karakter khusus tidak dibuatkan perintah dan ditampilkan ber-escape; semua perintah memakai `--`. Contoh config yang mendaftarkan folder:

```json
{
  "mcpServers": {
    "zul": {
      "command": "zul",
      "args": ["mcp", "serve"],
      "env": { "ZUL_PROJECT_ROOTS": "C:\\proyek\\toko;C:\\proyek\\blog" }
    }
  }
}
```

Aturan dan cara mengenali induk dijelaskan di [Struktur proyek berinduk](../konsep/struktur-proyek-berinduk.md).

## Resource

Resource berisi teks yang sama dengan tool, untuk client yang melampirkan konteks lewat resource. Di Claude Code, sebut resource dengan `@zul:URI`, misalnya `@zul:zul://conventions`. Semua resource bertipe `text/markdown`.

| URI | Isi | Sama dengan |
|---|---|---|
| `zul://conventions` | Aturan gaya Zul. | `conventions` |
| `zul://modules` | Daftar semua modul. | `list_modules` |
| `zul://layout` | Aturan struktur proyek berinduk. | `layout_rules` |
| `zul://docs/{section}/{page}` | Satu halaman dokumentasi, misalnya `zul://docs/panduan/mengukur-durasi`. | `read_doc` |
| `zul://source/{module}` | Source code satu modul, misalnya `zul://source/zul.computer_vision.zones`. | `read_source` |

## Prompt

Prompt berisi urutan tool yang perlu dipanggil untuk sebuah pekerjaan. Di Claude Code, prompt tampil sebagai perintah `/mcp__zul__NAMA`.

| Prompt | Argumen | Urutan kerja |
|---|---|---|
| `pakai_zul` | `tugas` | `search_docs`, `find_examples`, dan `module_guide`, lalu menulis kode yang merangkai fungsi Zul dan menyebut extra yang perlu di-install. |
| `evaluasi_retrieval` | `tujuan` | `read_doc` panduan evaluasi dan `module_guide` modul `zul.evaluation`, lalu script dengan urutan `load_qa_dataset`, retriever, `run_rag`, `retrieval_hit_stats`, `evaluate_rag`, dan `save_report`. Kunci dibaca dari environment variable, dan ragas tidak diimpor langsung. |
| `tulis_modul_zul` | `topik` | `conventions`, `list_modules`, dan `read_source` modul yang mirip. Library baru diperiksa lisensinya dan diletakkan di adapter. Modul dan test-nya ditulis, lalu setiap file baru diperiksa dengan `check_code`. |
| `rapikan_arsitektur` | `path` | `layout_rules`, lalu `check_layout`. Rencananya ditunjukkan ke pemilik proyek, dan folder yang perlu keputusan ditanyakan. Setelah disetujui, folder tujuan dibuat, lalu `git mv` (atau `mv` untuk file yang belum dilacak git) dijalankan satu per satu, path di Dockerfile, docker-compose, CI, dan README diperbarui, test dijalankan di setiap induk, dan `check_layout` dipanggil lagi sampai bersih. |
| `pasang_zul` | `kebutuhan` (opsional) | Tidak memanggil tool. Isinya sama dengan blok "Prompt untuk ditempel" di [Memasang Zul lewat code assistant](../panduan/memasang-zul-dengan-code-assistant.md): assistant bertanya dulu apa yang kamu butuhkan (MCP, OCR, evaluasi, dan lainnya), meminta persetujuan atas rencananya, memasang hanya extra yang dipilih, lalu memeriksa setiap extra. |
| `buat_laporan` | `topik` (opsional) | Tidak memanggil tool. Isinya sama dengan blok "Prompt untuk ditempel" di [Membuat laporan HTML satu file](../panduan/membuat-laporan-html.md): format dan aturan laporan, lalu langkah mengisi `report.json` dan membangun `report.html` dengan utility `laporan_html` di checkout repository Zul. |
| `buat_dokumen_induk` | `sistem` (opsional) | Tidak memanggil tool. Isinya sama dengan blok "Prompt untuk ditempel" di [Membuat dokumen induk sistem](../panduan/membuat-dokumen-induk.md): format dan aturan dokumen induk, lalu langkah mengisi `handbook.json` dan membangun halaman HTML bernomor dengan utility `dokumen_induk` di checkout repository Zul. |

## Sumber dokumentasi

Tool dokumentasi membaca file Markdown dari folder pertama yang ditemukan:

1. `zul/_docs` di dalam paket yang ter-install. Saat wheel dibuat, folder `docs/tutorial`, `docs/panduan`, `docs/referensi`, dan `docs/konsep` disalin ke sana oleh `[tool.hatch.build.targets.wheel.force-include]` di `pyproject.toml`.
2. Folder `docs` di root repository, saat Zul dipakai dari checkout repository, termasuk instalasi editable.

Jika keduanya tidak ada, tool dokumentasi menjawab bahwa dokumentasi tidak ikut ter-install dan menyebut alamat situsnya. Tool modul tetap berjalan, karena membaca source code paket.

`list_projects` dan `read_project` membaca boilerplate dengan urutan yang sama: `zul/_project` di dalam paket yang ter-install, lalu folder `framework/project` di checkout repository. `read_project` hanya membaca file di dalam folder boilerplate yang diminta; path yang keluar dari folder itu dijawab dengan galat yang sama seperti file yang tidak ada. Folder `outputs/`, `videos/`, `models/`, dan `__pycache__/` tidak ikut didaftar.

## Python API

Server bisa dirakit dan diuji dari Python. Fungsi berikut ada di `zul.assistant.server` dan butuh extra `mcp`:

| Fungsi | Mengembalikan |
|---|---|
| `build_server()` | Server dengan semua tool, resource, dan prompt terdaftar. |
| `serve()` | `None`. Menjalankan server lewat stdin dan stdout sampai client menutup koneksi. |
| `check()` | `dict` dengan kunci `tools`, `resources`, dan `prompts` (masing-masing `list[str]`), `sample` (teks hasil `search_docs`), dan `sample_failed` (`bool`). |

Fungsi tool di `zul.assistant.knowledge` dan `zul.assistant.layout`, serta prompt di `zul.assistant.prompts`, adalah fungsi Python biasa yang mengembalikan `str`. Permintaan yang tidak bisa dijawab melempar `zul.assistant.knowledge.RequestError`, dengan pesan yang sama dengan jawaban galat di MCP. Semuanya bisa dipanggil tanpa extra `mcp`:

```python
from zul.assistant.knowledge import check_code

print(check_code("import cv2\n"))
```

Kode itu mencetak tiga masalah bernomor, lalu pemeriksaan yang dijalankan:

```text
1. Docstring modul belum punya bagian `Gunanya:`.

2. Docstring modul belum punya bagian `Cara pakai:`.

3. `cv2` diimpor langsung. Di dalam Zul, library pihak ketiga hanya diimpor di adapter. Pakai fungsi dari `zul.adapters.opencv`, yang sudah membungkusnya.

Diperiksa: sintaks dan paragraf komentar anak tangga, serta docstring modul (`Gunanya:` dan `Cara pakai:`) dan library pihak ketiga yang diimpor di luar adapter.
```

Adapter `zul.adapters.mcp` membungkus SDK MCP dengan fungsi `create_server`, `add_tool`, `add_resource`, `add_prompt`, `run_stdio`, dan `self_check`. Nama fungsi menjadi nama tool, docstring menjadi deskripsinya, dan type hint menjadi skema argumennya. `add_tool` juga menerima `name` untuk nama tool yang berbeda dari nama fungsinya, dan fungsi async tetap dijalankan sebagai coroutine. `add_tool` dan `add_resource` menerima `failures`, daftar exception yang dikirim sebagai jawaban galat; `zul.assistant.server` mengisinya dengan `RequestError`. Server dari `create_server` memeriksa nama dan argumen wajib prompt sebelum SDK merendernya, karena SDK mengirim kegagalan prompt lewat stdio dengan kode `0`.

## Halaman terkait

- [Tutorial: Menghubungkan Zul ke code assistant](../tutorial/code-assistant.md)
- [Panduan: Menghubungkan code assistant lain](../panduan/menghubungkan-code-assistant.md)
- [Perintah zul](cli.md)
- [Agent ACP](acp.md), untuk memakai tool Zul per agent dari editor
- [Lapisan adapter](../konsep/lapisan-adapter.md)
