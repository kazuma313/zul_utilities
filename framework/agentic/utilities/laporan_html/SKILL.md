---
name: laporan-html
description: Membuat laporan teknis sebagai satu file report.html, dan report.pdf bila diminta, dengan tampilan deck presentasi (sampul gelap berisi judul, chip, dan daftar isi; isi di kartu putih di atas latar lavender) dan urutan tetap - judul yang berisi jawaban, kotak jawaban untuk pimpinan atau pemilik produk, bagian bernomor, detail untuk tim teknis, lalu lampiran Istilah dan Referensi. Grafik batang dan garis, diagram alur, tabel, dan gambar tertanam di satu file, dengan warna yang aman untuk pembaca buta warna dan mengikuti mode terang atau gelap. Pakai setiap kali pengguna meminta report atau laporan hasil uji, A/B test, benchmark, perbandingan model atau pengaturan, analisa insiden, atau ringkasan pekerjaan, juga bila pengguna hanya berkata "buat report", "laporannya mana", atau "jadikan HTML". Model hanya mengisi report.json; skrip memeriksa isinya dengan pesan perbaikan, lalu menyusun halamannya. Hanya library standar Python; PDF butuh Edge atau Chrome.
---

# Laporan HTML satu file

Kamu tidak menulis HTML. Kamu mengisi `report.json`, lalu `scripts/build_report.py` memeriksa isinya dan menyusun `report.html` dengan format yang selalu sama. Tidak ada model AI di dalam skrip ini.

## Cara pengguna meminta laporan

Aturan ini berasal dari permintaan pengguna sendiri. Ikuti semuanya setiap kali membuat laporan, walaupun pengguna hanya berkata "buat report".

1. **Laporan selalu HTML.** Hasilnya satu file `report.html`, bukan hanya Markdown, JSON, log, atau tabel di chat. Sebutkan path lengkapnya di kalimat pertama jawabanmu. Tambahkan `report.pdf` bila laporan akan diteruskan ke orang lain.
2. **Jawaban di atas.** Judul berisi jawabannya ("Model B paling cocok untuk production"), bukan nama topiknya ("Hasil perbandingan model"). Kotak jawaban menyebut pilihan terbaik dalam satu kalimat, lalu 2 sampai 5 poin: untungnya, harganya (apa yang dikorbankan), dan statusnya (sudah dipasang atau menunggu keputusan). Pembaca tingkat atas harus tahu jawabannya tanpa membaca detail.
3. **Detail di bawah.** Bagian bernomor untuk pembaca umum lebih dulu, misalnya tabel perbandingan dan yang perlu diputuskan. Setelah itu detail untuk tim teknis, lalu lampiran.
4. **Kalimat pendek dan langsung.** Satu ide per kalimat. Tulis kalimat utuh dengan sudut pandang "saya" ("saya ukur", "belum saya periksa"), bukan potongan kata atau butir berlabel tebal. Jangan memakai em dash. Jangan berputar-putar dan jangan mengulang poin.
5. **Istilah teknis tetap bahasa Inggris**, misalnya cache, query, endpoint, engine, batch size, fallback, threshold, precision, dan recall. Setiap istilah di `istilah` diberi `arti` dalam satu kalimat, `perumpamaan` sehari-hari, dan `contoh` dari sistem atau data di laporan itu. Tambahkan istilah baru di pekerjaan yang sama dengan kalimat yang memakainya.
6. **Setiap angka disebut asalnya**: file, data, alat ukur, atau siapa yang memilih angkanya. Pakai blok `catatan` ("**Asal angka:** ...") dan isian `keterangan` grafik. Jangan mengarang angka. Hitung dengan skrip. Angka dari sistem yang sedang berjalan dibaca ulang sebelum disebut angka sekarang, lalu tabelnya diberi `live` berisi `sumber` (nama sistem dan satu instance) dan `dibaca` (`YYYY-MM-DD HH:MM`). Di dashboard, pilih satu instance saja, karena angka dari beberapa instance yang tercampur tidak menggambarkan satu pun.
7. **Masalah dan trade-off ditulis dalam tabel** dengan kolom Masalah, Yang terjadi, Dampak, dan Solusi.
8. **Tabel dibuat sederhana.** Satu pertanyaan per tabel, paling banyak 4 kolom, dan satu jenis angka per kolom dengan format yang sama. Sebut data yang dipakai di kalimat sebelum tabel, dan tulis detailnya sebagai kalimat di bawah tabel.
9. **Setiap angka ditulis dengan satuannya**, juga di sel tabel: `"820 ms"`, `"12 orang"`, `"59 dari 100"`. Skor 0 sampai 1 ditulis sebagai persen. Kolom nomor urut diberi judul `#`.
10. **Perbandingan dan tren memakai grafik.** Setiap alur memakai blok `alur`: komponen sebagai kotak, panah untuk jalur data, dan titik gagal atau yang berubah ditandai.
11. **Untuk pembaca pemula**, mulai dari analogi sehari-hari. Jangan memakai istilah statistik tanpa gambaran. Rumus dan angka mentah ditaruh di lampiran.
12. **Referensi di akhir.** Semua file, link, dan path yang disebut diulang di `referensi`, dan diulang juga di akhir jawaban chat.
13. **Bahan laporan disimpan bersama laporannya**: `report.json`, data yang dipakai (misalnya `data/`), dan skrip yang menghitung angkanya. Dengan begitu laporan bisa dibangun ulang.
14. **Jangan menulis password, token, atau kunci API** di laporan.

## Langkah

1. Kumpulkan angkanya dengan skrip atau alat ukur.
2. Buat folder laporan, misalnya `reports/2026-12-13-cache-katalog/`. Simpan data dan skrip penghitungnya di sana.
3. Salin `contoh/kosong.json` ke folder itu sebagai `report.json`, lalu isi. Contoh lengkapnya ada di `contoh/report.json` (data fiktif).
4. Periksa isinya. Perbaiki semua baris `GAGAL` dan baca baris `PERINGATAN`:

    ```
    python scripts/build_report.py PATH/report.json --periksa
    ```

5. Bangun laporannya. Tambahkan `--pdf` untuk `report.pdf`:

    ```
    python scripts/build_report.py PATH/report.json
    python scripts/build_report.py PATH/report.json --pdf
    ```

6. Jawab di chat: path `report.html` di kalimat pertama, jawabannya dalam 2 sampai 3 kalimat, lalu daftar semua file dan link di akhir.

Path `scripts/` di atas relatif terhadap folder utility ini, `framework/agentic/utilities/laporan_html/` di checkout repository Zul. Jika kamu bekerja di proyek lain dan tidak menemukan checkout itu, tanyakan lokasinya kepada pengguna.

## Isi report.json

| Isian | Wajib | Isi |
|---|---|---|
| `judul` | ya | Jawabannya sebagai judul. |
| `tentang` | tidak | Apa yang diukur atau dibandingkan. |
| `tanggal` | disarankan | `YYYY-MM-DD`, ditampilkan sebagai "13 Desember 2026". |
| `untuk` | tidak | Pembaca bagian atas, misalnya "pemilik produk". |
| `detail_untuk` | tidak | Pembaca bagian detail. Bawaannya "tim teknis". |
| `jawaban` | ya | `{"utama": "satu kalimat", "poin": ["...", "..."]}` |
| `bagian` | ya | Bagian bernomor untuk pembaca umum: `[{"judul": "...", "isi": [blok, ...]}]` |
| `detail` | tidak | Bagian untuk tim teknis, bentuknya sama dengan `bagian`. |
| `lampiran` | tidak | Bagian lampiran setelah Istilah, bentuknya sama. |
| `istilah` | disarankan | `[{"istilah": "...", "arti": "...", "perumpamaan": "...", "contoh": "..."}]`, menjadi Lampiran A. Perumpamaan dan contoh tampil di bawah arti. |
| `referensi` | tidak | `[{"teks": "...", "lokasi": "path atau URL"}]`, menjadi lampiran terakhir. |

Setiap blok di `isi` berisi tepat satu kunci:

| Blok | Bentuk |
|---|---|
| `paragraf` | ``{"paragraf": "Teks. **tebal** dan `kode` boleh."}`` |
| `poin` | `{"poin": ["kalimat", "kalimat"]}` |
| `catatan` | ``{"catatan": "**Asal angka:** load test 10 menit, file `data/hasil.csv`."}`` |
| `tabel` | `{"tabel": {"kolom": ["Pengaturan", "p95"], "baris": [["Redis 5 menit", "95 ms"], ["Tanpa cache", null]]}}`. Kolom yang isinya angka otomatis rata kanan. Untuk angka dari sistem yang sedang berjalan, tambahkan `"live": {"sumber": "dashboard monitoring, instance katalog-1", "dibaca": "2026-12-13 09:40"}`; halaman menulis sumber dan jamnya di bawah tabel. |
| `grafik` | `{"grafik": {"jenis": "batang" atau "garis", "judul": "...", "keterangan": "asal angka", "satuan": "ms", "judul_label": "Pengaturan", "label": ["A", "B"], "seri": [{"nama": "p95", "nilai": [820, 95]}]}}`. Tandai versi yang sedang dipakai dengan `"pembanding": true` supaya abu-abu. |
| `alur` | `{"alur": {"judul": "...", "langkah": [{"nama": "API", "isi": "menyusun daftar", "tanda": "berubah"}], "panah": ["cek cache"]}}`. `tanda` boleh `gagal` atau `berubah`. |
| `gambar` | `{"gambar": {"file": "gambar/layar.png", "alt": "isi gambar dalam satu kalimat", "keterangan": "..."}}`. Path relatif terhadap `report.json` dan harus berada di dalam foldernya. |

## Batas yang diperiksa

| Hal | Batas | Jika dilanggar |
|---|---|---|
| `jawaban.poin` | 2 sampai 5 poin | peringatan |
| Panjang kalimat di jawaban, paragraf, poin, catatan | 30 kata | peringatan |
| Em dash atau en dash di teks mana pun | tidak boleh | peringatan |
| Seri grafik | 3 seri berwarna ditambah 1 pembanding | GAGAL |
| `satuan` grafik | teks, paling banyak 12 huruf | GAGAL |
| Jumlah nilai per seri | sama dengan jumlah label | GAGAL |
| Batang per grafik | 12 | peringatan |
| Label batang | 32 huruf | peringatan |
| Grafik garis | minimal 2 label | GAGAL |
| Komponen alur | 2 sampai 5 | GAGAL |
| Nama, isi, dan teks panah alur | 20, 44, dan 14 huruf | GAGAL |
| Gambar | png, jpg, gif, webp, atau svg; ada `alt`; di dalam folder `report.json` | GAGAL; di atas 5 MB peringatan |
| `istilah` kosong | | peringatan |
| `perumpamaan` atau `contoh` sebuah istilah kosong | | peringatan |
| `keterangan` grafik kosong | | peringatan |
| Kolom tabel | 4 | peringatan |
| Sel tabel yang hanya berisi angka | tulis satuannya; kolom berjudul `#` atau `No` tidak diperiksa | peringatan |
| Satuan dalam satu kolom tabel | satu jenis, misalnya `ms` saja | peringatan |
| `live` tabel | `sumber` terisi dan `dibaca` berformat `YYYY-MM-DD HH:MM` | GAGAL |

Tampilan halamannya bergaya deck presentasi, dan isinya tidak berubah karena tampilan ini:

- Sampul gelap di bagian atas berisi pembaca bagian atas (`untuk`), judul, `tentang`, dan chip. Chip berisi tanggal, jumlah bagian, pembaca detail, serta jumlah tabel, grafik, diagram alur, dan gambar. Kartu Daftar isi di sampul menaut ke setiap judul bagian.
- Di mode terang, isi halaman berada di latar lavender muda, dengan kotak jawaban, tabel, grafik, dan alur di kartu putih.
- Di mode gelap hanya sampulnya yang bergaya deck.
- Judul kolom tabel ditulis dengan huruf aslinya, supaya satuan seperti `ms` tetap terbaca benar.

PDF memakai kertas A4 berlatar putih, warna mode terang, dan kartu tanpa bayangan:

- Sampul mengisi halaman pertama. Setiap halaman sesudahnya memuat judul laporan dan nomor halaman di tepi bawah.
- Judul bagian menjadi bookmark PDF.
- Tabel yang tidak muat di satu halaman menyambung ke halaman berikutnya, dan judul kolomnya berulang.
- `Lihat tabel` di bawah grafik dan `Lihat sebagai teks` di bawah alur tidak ikut dicetak. Jika pembaca PDF butuh semua angka sebuah grafik, tambahkan blok `tabel`.

Di bawah kotak jawaban, halaman menampilkan jalur baca bernomor yang diambil dari judul setiap bagian, lalu tautan ke detail dan lampiran. Karena itu, tulis judul bagian yang pendek.

Untuk alur yang lebih besar dari 5 komponen, gambar diagramnya sendiri (misalnya SVG) dan pakai blok `gambar`.

Grafik dan alur menyesuaikan lebar layar sendiri, dari ponsel 240 px sampai desktop, tanpa menyembunyikan label. Di layar sempit, label sumbu yang berdekatan pindah ke baris berikutnya. Karena itu, pakai label pendek di grafik garis bila artinya tetap jelas, misalnya `Jan` untuk `Januari`.

## Hasil skrip

Setiap baris diawali `PERINGATAN`, `GAGAL`, `LOLOS`, atau `OK` diikuti path file. Kode keluar 0 berarti berhasil, 1 berarti isinya perlu diperbaiki atau PDF gagal dibuat, dan 2 berarti `report.json` tidak bisa dibaca. PDF dicari dari `CHROME_PATH`, lalu dari PATH, lalu dari lokasi instalasi Edge dan Chrome yang biasa.

## Dari Python atau agent

```python
from utilities.laporan_html.laporan_html_skill import buat_laporan, periksa_laporan

print(periksa_laporan(isi_json))                     # LOLOS atau GAGAL beserta perbaikannya
print(buat_laporan(isi_json, "uji-cache", pdf=True))  # hasil/uji-cache/report.html dan .pdf
```

`periksa_laporan_tool` dan `buat_laporan_tool` adalah fungsi yang sama sebagai tool LangChain. Keduanya `None` bila langchain-core tidak ter-install.
