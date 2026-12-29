---
date:
  created: 2026-12-30
categories:
  - "Keamanan"
authors:
  - kurnia
draft: true
---

# Empat pola dari dua belas perbaikan keamanan

Dari 15 Oktober sampai 25 Desember 2026, 12 commit di Zul menutup lubang keamanan di skill, utility, dan tool Zul. Sepuluh di antaranya menutup lubang di alat yang sudah ada di main, jadi lubangnya sempat terbuka di repository publik. Dua sisanya, `36671eb` dan `3a84fdd`, sempat ditutup sebelum alatnya pertama kali di-push. Saat saya kelompokkan, lubangnya hanya memakai empat jalan. Sekarang empat jalan itu saya periksa sebelum push pertama, dengan satu test input jahat untuk setiap jalan.

<!-- more -->

## Yang saya pelajari

### Dua belas commit, empat pola

| Pola | Commit | Contohnya |
|---|---|---|
| Tulisan, salinan, atau hapus di luar folder | `36671eb`, `3a84fdd`, `91b08b0`, `cd03c3e` | `music` di `plan.json` berisi `../.env`, lalu file itu ikut tersalin ke `public/music/` |
| Program atau library dari folder kerja | `a4404f5`, `e9b1b7a`, `c7fdea5`, `65a36e5` | `git.exe` di folder teratas repository jalan saat `check_layout` memanggil `git` dengan nama saja |
| Teks yang menjadi kode | `43d4163`, `3a84fdd`, `a20c1fa`, `36671eb`, `6b86179` | Ekspresi `__import__('os').system(...)` jalan sebagai kode Python di kalkulator matematika |
| Key ke alamat yang salah | `979e635` | `READER_API_KEY` dari environment terkirim ke alamat dari `.env` di folder lain |

Dua commit masuk ke dua pola sekaligus. `3a84fdd` memeriksa angka crop dan membatasi folder tulis skill `clip`. `36671eb` membatasi gambar laporan ke foldernya dan meng-escape satuan grafik.

### Pola 1: path dari luar menentukan file yang ditulis

Path yang datang dari `plan.json`, `report.json`, atau jawaban model bisa berisi `..`, path absolut, drive lain, atau symlink. Builder laporan sekarang membaca gambar lewat fungsi ini:

```python
def _image_path(folder: Path, name: str) -> Path | None:
    """Path gambar di dalam folder laporan, atau None jika path itu keluar darinya."""
    if PureWindowsPath(name).anchor or PurePosixPath(name).is_absolute():
        return None
    base = folder.resolve()
    path = (base / name).resolve()
    return path if path.is_relative_to(base) else None
```

`resolve()` menghapus `..` dan mengikuti symlink lebih dulu, jadi `is_relative_to()` menilai tempat file yang sebenarnya. Untuk salinan, jenis file juga diperiksa: `music` di rencana `clip` sekarang harus file audio atau video, jadi `../.env` ditolak walaupun letaknya lolos.

Path yang ditulis di kode pemanggil sendiri tidak dibatasi. `konversi_heic` yang dipanggil dari Python tetap bebas memilih folder, sedangkan tool-nya untuk model hanya menulis di dalam `HEIC_ROOT`.

### Pola 2: nama program dicari di folder kerja

Di Windows, `shutil.which` dan nama program saja di `subprocess` mencari di folder kerja sebelum PATH. `ffmpeg.exe` atau `node.exe` yang kebetulan ada di folder tempat skrip dijalankan akan dipakai, bukan program yang ter-install. Skill di Zul sekarang punya pencari program sendiri, misalnya `find_program` di skill `clip`. Pencari itu melewati folder kerja dan folder PATH yang relatif, lalu program dijalankan lewat path lengkapnya.

Library punya lubang yang sama. `python -m` mengimpor folder `zul/` di folder kerja sebelum paket yang ter-install, jadi server tool untuk code assistant sekarang jalan dengan `python -P`. `pptx_claude` dulu mencari `node_modules/pptxgenjs` di folder kerja, dan `require()` menjalankan kode dari sana.

Bug ini bisa tersembunyi saat diuji. Shell milik code assistant memasang variabel `NoDefaultCurrentDirectoryInExePath`, jadi di sana nama program saja tidak dicari di folder kerja. Di terminal biasa pencarian itu tetap jalan. Karena itu test-nya memeriksa path yang dipilih pencari program, bukan bergantung pada shell tempat test jalan.

### Pola 3: teks dibaca sebagai kode

Bentuknya macam-macam, tetapi jalannya sama: teks dari luar masuk ke bahasa milik program lain.

- `parse_expr` dari sympy memakai namespace bawaan yang berisi builtins Python. Ekspresi dari model seperti `__import__('os').system(...)` jalan sebagai kode. Parser-nya sekarang hanya melihat daftar nama matematika sympy, dan teks berisi tanda kutip, garis bawah, kurung siku, atau titik sebelum nama ditolak.
- Angka `crop_x` di `plan.json` ditempel ke filtergraph ffmpeg, dan teks berkutip bisa menambah filter sendiri.
- Kunci seperti `core.sshCommand` di `.git/config` repository salinan menjalankan program saat `git fetch`.
- Satuan grafik ditempel ke HTML, dan nama file atau folder ditempel ke laporan `check_layout` beserta perintah `git mv`-nya, tanpa escaping.

Penjaganya: tanpa `eval`, `exec`, atau `parse_expr` dengan namespace bawaan; angka dibaca sebagai angka dalam rentangnya; git dijalankan dengan opsi `-c` yang aman; dan setiap teks di-escape sebelum masuk HTML atau perintah shell.

### Pola 4: key dan alamat dari sumber berbeda

`VisionReader` membaca `READER_BASE_URL` dan `READER_API_KEY` satu per satu, dan `.env` dicari dari folder kerja ke atas. `.env` di folder lain bisa menunjuk alamatnya sendiri, sementara key aslinya datang dari environment, lalu key itu terkirim ke sana. Sekarang keduanya harus datang dari sumber yang sama:

```python
if self.api_key and self.base_url and "argument" not in (url_source, key_source) and url_source != key_source:
    raise MaterialError(
        f"READER_BASE_URL comes from {url_source} but READER_API_KEY from {key_source}.  "
        "The key is sent to that address, so set both in the same .env, or both in the environment.")
```

Alamat yang diberikan sebagai argumen tetap dipercaya, karena itu pilihan pemanggil sendiri. Lubang ini tidak terlihat dari satu baris kode. Setiap nilai terlihat wajar kalau dibaca sendiri-sendiri.

### Daftar periksa sebelum push pertama

Setiap baris diff yang menerima isi dari orang lain, model, atau folder kerja saya tanya dengan empat pertanyaan ini:

| Pertanyaan | Penjaga | Input jahat di test |
|---|---|---|
| Ada path dari luar yang dibaca, ditulis, disalin, atau dihapus? | `resolve()` lalu `is_relative_to()`, dan cek jenis file sebelum menyalin | `../.env`, path absolut, symlink |
| Ada program atau library yang dicari dengan nama? | Cari di folder PATH yang absolut saja, jalankan lewat path lengkap, `python -P` | `node.exe` palsu di folder kerja |
| Ada teks yang dijalankan, atau ditempel ke HTML, shell, filtergraph, atau config? | Tanpa `eval`, angka dalam rentangnya, escaping | `__import__('os')`, `<script>`, angka berisi kutip dan koma |
| Ada key yang dikirim? | Alamat dan key dari sumber yang sama | `.env` berisi alamat lain di folder kerja |

Setiap penjaga mendapat test yang menanam input jahatnya. Test itu harus gagal di kode lama. Pesan commit perbaikan di atas mencatatnya, misalnya `c7fdea5`: 17 test baru menanam program palsu di folder kerja dan di folder PATH yang relatif, dan semuanya gagal di kode sebelumnya.

### Review sesudah perbaikan masih menemukan celah

Perbaikan pertama sering belum menutup semua jalan. Review keamanan atas `c7fdea5` menemukan celah tepat di sebelahnya: pencarian `node_modules` di `pptx_claude`, yang ditutup di `65a36e5`. Review atas pekerjaan `clip` yang sudah di-push menemukan tiga celah lagi, termasuk dua jalan yang terlewat oleh `3a84fdd`, dan semuanya ditutup di `91b08b0`. Jadi setelah menutup satu jalan, saya memeriksa semua tempat lain yang memakai input yang sama, baik di perintah maupun di operasi file.

## Yang masih belum saya pahami

- Ruff punya aturan dari flake8-bandit, misalnya `S607` untuk program yang dijalankan dengan path tidak lengkap dan `S307` untuk `eval`. Berapa banyak dari dua belas lubang ini yang akan tertangkap kalau aturan `S` dinyalakan di CI?
- Pola 4 tidak bisa dicari dengan linter, karena setiap baris kodenya terlihat benar. Bagaimana cara menguji semua kombinasi sumber pengaturan tanpa menulis test untuk setiap variabel?

## Sumber

- Commit di repository Zul: [979e635](https://github.com/kazuma313/zul_utilities/commit/979e635), [cd03c3e](https://github.com/kazuma313/zul_utilities/commit/cd03c3e), [6b86179](https://github.com/kazuma313/zul_utilities/commit/6b86179), [a4404f5](https://github.com/kazuma313/zul_utilities/commit/a4404f5), [36671eb](https://github.com/kazuma313/zul_utilities/commit/36671eb), [3a84fdd](https://github.com/kazuma313/zul_utilities/commit/3a84fdd), [a20c1fa](https://github.com/kazuma313/zul_utilities/commit/a20c1fa), [91b08b0](https://github.com/kazuma313/zul_utilities/commit/91b08b0), [e9b1b7a](https://github.com/kazuma313/zul_utilities/commit/e9b1b7a), [c7fdea5](https://github.com/kazuma313/zul_utilities/commit/c7fdea5), [65a36e5](https://github.com/kazuma313/zul_utilities/commit/65a36e5), [43d4163](https://github.com/kazuma313/zul_utilities/commit/43d4163)
- Python, [pathlib](https://docs.python.org/3/library/pathlib.html) (`Path.resolve`, `Path.is_relative_to`)
- Python, [subprocess](https://docs.python.org/3/library/subprocess.html) dan [shutil](https://docs.python.org/3/library/shutil.html) (`shutil.which`)
- SymPy, [Parsing](https://docs.sympy.org/latest/modules/parsing.html) (`parse_expr`)
- Ruff, [start-process-with-partial-path (S607)](https://docs.astral.sh/ruff/rules/start-process-with-partial-path/)
- Materi `belajar/alat-yang-aman/` di repository ini, terutama modul 7
