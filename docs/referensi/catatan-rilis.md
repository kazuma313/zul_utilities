# Catatan rilis

Setiap perubahan Zul yang terasa oleh pemakai dicatat di sini, mulai dari versi terbaru. Formatnya mengikuti [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), dan nomor versinya mengikuti [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Selama nomor versinya masih 0.x, aturannya seperti ini:

- Perubahan yang bisa merusak kode yang sudah ada hanya masuk saat angka kedua naik, misalnya dari 0.1 ke 0.2. Perubahan itu ditandai **Merusak**.
- Fungsi yang diganti namanya tetap bisa dipanggil dengan nama lama, disertai peringatan, sampai versi minor berikutnya.
- Kenaikan angka ketiga, misalnya 0.2.1, hanya berisi perbaikan.

Setiap versi punya tag git berupa huruf `v` dan nomor versinya. Untuk memasang versi tertentu, tambahkan `@` dan nama tag di akhir alamat repository:

```shell
pip install "zul @ git+https://github.com/kazuma313/zul_utilities.git@v0.2.0"
```

## [Belum dirilis]

### Diubah

- Utility `laporan_html` 1.3.0 menyusun laporan dengan tampilan deck presentasi. Halaman dibuka dengan sampul gelap berisi judul, chip, dan daftar isi. Di mode terang, isinya berada di kartu putih di atas latar lavender muda, dan di PDF latarnya putih. Isi dan urutan laporan tidak berubah. Lihat [Membuat laporan HTML satu file](../panduan/membuat-laporan-html.md).
- Utility `dokumen_induk` 1.3.0 memakai tampilan deck yang sama. Setiap halaman, termasuk `index.html`, `glossary.html`, dan halaman gambar, dibuka dengan sampul gelap berisi judul, chip, dan kartu Contents. Isi dan urutan halaman tidak berubah. Lihat [Membuat dokumen induk sistem](../panduan/membuat-dokumen-induk.md).
- Utility `laporan_html` 1.4.0 mencetak PDF di kertas A4. Setiap halaman sesudah sampul memuat judul laporan dan nomor halaman, dan judul bagian menjadi bookmark. Tabel panjang menyambung ke halaman berikutnya dengan judul kolom yang berulang, jadi halaman yang setengah kosong berkurang. `Lihat tabel` dan `Lihat sebagai teks` tidak lagi ikut dicetak. Tampilan `report.html` di layar tidak berubah.

### Diperbaiki

- Saat halaman `dokumen_induk` dicetak, navigasi atas dan tombol halaman sebelumnya dan berikutnya tidak ikut tercetak lagi. Di versi 1.2.1 keduanya ikut tercetak karena gayanya ditulis setelah aturan cetak.

## [0.2.0] - 2026-12-26

### Ditambahkan

- Perintah `zul acp` menjalankan enam agent Zul di editor yang mendukung Agent Client Protocol: `kode`, `dokumen`, `data`, `media`, `belajar`, dan `riset`. Subperintahnya adalah `list`, `check`, `serve`, `tools`, dan `config`. Lihat [Menjalankan agent Zul di editor](../panduan/menjalankan-agent-lewat-acp.md).
- `python -m zul` menjalankan perintah yang sama dengan `zul`.
- MCP server punya tool `layout_rules` dan `check_layout` untuk menata proyek ke dalam folder induk `backend`, `frontend`, `mobile`, dan `assets`. `check_layout` hanya membaca dan mengembalikan rencana `git mv`. Lihat [Merapikan struktur proyek](../panduan/merapikan-struktur-proyek.md).
- MCP server punya prompt `rapikan_arsitektur`, `pasang_zul`, `buat_laporan`, dan `buat_dokumen_induk`.
- Tool MCP `list_modules` bisa menyaring modul per `package` dan `extra`, dan `read_source` bisa mengembalikan satu fungsi atau kelas lewat `name`.
- `zul.adapters.langchain_openai` punya `stream_turn`, yang menjalankan satu giliran model dengan tool dan mengirim teksnya sedikit demi sedikit ke callback. `create_chat_model` menerima `temperature=None` untuk memakai nilai bawaan model.
- `add_tool` di `zul.adapters.mcp` menerima `name` untuk mendaftarkan fungsi dengan nama lain.
- `measure_latency` mengisi field baru `LatencyStats.empty_calls`, `size_min`, dan `size_max`. Retriever yang cepat karena indeksnya kosong sekarang terlihat dari `empty_calls`.
- Skill pool di `framework/agentic` mendapat skill `infografis_satu_lembar`, `clip`, dan `photo_dump`, serta utility `market_price`, `laporan_html`, `dokumen_induk`, dan `heic_ke_jpg`. Skill pool tidak ikut ter-install bersama paket `zul`.

### Diubah

- **Merusak:** `load_model` di `zul.adapters.rfdetr` melempar `RuntimeError` jika `device` diawali `cuda` tetapi PyTorch tidak menemukan GPU. Sebelumnya model tetap berjalan di CPU, jauh lebih lambat. Pakai `device="cpu"` untuk CPU, atau `device=None` supaya RF-DETR memilih sendiri. Di boilerplate computer vision, `DEVICE` di `configs/base.yaml` sekarang `cuda` dan `DEVICE` yang kosong ditolak. Di mesin tanpa GPU NVIDIA, tambahkan `--device cpu` ke `cctv run`.
- **Merusak:** alamat bawaan layanan LLM sekarang `https://llm.example.invalid`, alamat contoh yang tidak bisa dihubungi. Ini berlaku untuk `LLMConfig.base_url` di `zul.utilities.embedding_service` dan `zul.utilities.script_helper.ai_models`, dan untuk `DEFAULT_VLM_URL` di `zul.utilities.OCR.docling_OCR`. Isi alamat layananmu lewat `LLM_BASE_URL` dan `DOCLING_VLM_URL`, atau lewat parameter `base_url` di `LLMConfig`.
- MCP server menjawab permintaan yang gagal sebagai error MCP, bukan sebagai hasil biasa. Tool menjawab dengan `isError`, sedangkan resource yang gagal dan prompt yang tidak ada atau kurang argumen wajib menjawab dengan error -32602.
- Tool MCP `search_docs` mengurutkan hasil dengan BM25, jadi kata yang sering muncul tidak lagi mengalahkan kata yang penting.

### Keamanan

- Skill pool `mind_map`, `pptx_claude`, `pptx_research`, `resaerch_poster`, `materi_belajar`, dan `silabus_belajar` hanya mencari program di folder PATH yang absolut, lalu menjalankannya lewat path lengkap. Di Windows, file program seperti `node.exe` atau `soffice.exe` yang ada di folder kerja tidak lagi ikut dijalankan. `pptx_claude` juga tidak lagi memuat `node_modules` dari folder kerja; install `pptxgenjs` di folder skill atau set `PPTX_NODE_DIR`.

## [0.1.0] - 2026-10-18

### Ditambahkan

- Rilis bertag pertama. Isinya paket `zul` dengan adapter library, evaluasi retrieval, boilerplate computer vision, perintah `zul`, dan MCP server untuk code assistant.

[Belum dirilis]: https://github.com/kazuma313/zul_utilities/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/kazuma313/zul_utilities/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/kazuma313/zul_utilities/releases/tag/v0.1.0
