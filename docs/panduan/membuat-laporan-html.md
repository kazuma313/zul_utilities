# Membuat laporan HTML satu file

Utility `laporan_html` menyusun laporan teknis sebagai satu file `report.html`, dan `report.pdf` bila diminta. Urutan halamannya selalu sama: judul yang berisi jawaban, kotak jawaban untuk pimpinan atau pemilik produk, jalur baca bernomor, bagian bernomor, detail untuk tim teknis, lalu lampiran Istilah dan Referensi. Tampilannya bergaya deck presentasi. Halaman dibuka dengan sampul gelap berisi judul, chip, dan daftar isi, lalu isinya tampil di kartu putih di atas latar lavender muda. Grafik, diagram alur, tabel, dan gambar ikut tertanam di file itu, jadi laporannya bisa dikirim tanpa folder pendamping.

Utility ini tidak memakai model AI. Code assistant atau kamu sendiri mengisi `report.json`, lalu skrip memeriksa isinya dan menyusun halamannya.

**Sebelum mulai:** Python 3.9 atau lebih baru, dan kamu berada di root repository Zul. Utility ini ada di `framework/agentic/utilities/laporan_html/` dan tidak ikut paket yang di-install lewat `pip install zul`. Tidak ada package yang perlu di-install, karena skripnya hanya memakai standard library Python. Untuk PDF, Microsoft Edge atau Google Chrome harus terpasang.

## Prompt untuk ditempel

Tempel teks ini ke code assistant setiap kali kamu meminta laporan. Teks ini berisi format laporan dan aturan menulisnya, jadi kamu tidak perlu mengulang aturannya satu per satu.

```text
Buatkan laporan dengan format laporan Zul, yaitu utility laporan_html di repository Zul (https://github.com/kazuma313/zul_utilities, folder framework/agentic/utilities/laporan_html). Baca SKILL.md di folder itu lebih dulu. Jika kamu tidak menemukan checkout Zul di komputer ini, tanyakan lokasinya kepadaku.

Aturan laporanku:
1. Hasilnya satu file report.html, bukan hanya Markdown, JSON, log, atau tabel di chat. Sebutkan path lengkapnya di kalimat pertama jawabanmu. Buat juga report.pdf jika laporan ini akan kuteruskan ke orang lain.
2. Judul berisi jawabannya, bukan nama topiknya. Kotak jawaban menyebut pilihan terbaik dalam satu kalimat, lalu 2 sampai 5 poin: untungnya, harganya, dan statusnya. Pembaca tingkat atas harus tahu jawabannya tanpa membaca detail.
3. Urutannya: jawaban, bagian bernomor untuk pembaca umum (tabel perbandingan dan yang perlu diputuskan), detail untuk tim teknis, lalu lampiran. Lampiran A selalu Istilah, dan bagian terakhirnya Referensi.
4. Kalimat pendek dan langsung, satu ide per kalimat. Tulis kalimat utuh dengan sudut pandang "saya", tanpa em dash. Jangan berputar-putar dan jangan mengulang poin.
5. Istilah teknis tetap bahasa Inggris, misalnya cache, query, endpoint, threshold, precision, dan recall. Setiap istilah di Lampiran Istilah diberi arti dalam satu kalimat, perumpamaan sehari-hari, dan contoh dari sistem atau data di laporan ini.
6. Setiap angka disebut asalnya: file, data, alat ukur, atau siapa yang memilihnya. Jangan mengarang angka. Hitung dengan skrip. Angka dari sistem yang sedang berjalan dibaca ulang sebelum disebut angka sekarang, lalu tulis nama sumbernya (satu instance saja) dan jam angka itu dibaca.
7. Masalah dan trade-off ditulis dalam tabel dengan kolom Masalah, Yang terjadi, Dampak, dan Solusi.
8. Tabel dibuat sederhana: satu pertanyaan per tabel, paling banyak 4 kolom, dan satu jenis angka per kolom dengan format yang sama. Sebut data yang dipakai di kalimat sebelum tabel, dan tulis detailnya sebagai kalimat di bawah tabel.
9. Setiap angka ditulis dengan satuannya, juga di sel tabel, misalnya 820 ms, 12 orang, atau 59 dari 100. Skor 0 sampai 1 ditulis sebagai persen.
10. Perbandingan dan tren memakai grafik. Setiap alur memakai diagram: komponen sebagai kotak, panah untuk jalur data, dan titik gagal ditandai.
11. Untuk pembaca pemula, mulai dari analogi sehari-hari. Rumus dan angka mentah ditaruh di lampiran.
12. Simpan report.json, data, dan skrip penghitungnya di folder laporan yang sama, supaya laporan bisa dibangun ulang.
13. Jangan menulis password, token, atau kunci API di laporan.

Langkah:
1. Kumpulkan angkanya dengan skrip atau alat ukur.
2. Salin contoh/kosong.json dari folder utility itu ke folder laporan sebagai report.json, lalu isi. Contoh lengkapnya ada di contoh/report.json.
3. Jalankan scripts/build_report.py dari folder utility itu dengan path report.json dan --periksa. Perbaiki semua baris GAGAL dan baca baris PERINGATAN.
4. Jalankan lagi tanpa --periksa untuk menulis report.html. Tambahkan --pdf untuk report.pdf.
5. Di akhir jawabanmu, tulis daftar semua file dan link yang kamu sebut.
```

Jika MCP server Zul sudah tersambung ke code assistant, kamu tidak perlu menempel teksnya. Prompt `buat_laporan` memberi teks yang sama. Di Claude Code, ketik perintah ini dengan topik laporanmu:

```text
/mcp__zul__buat_laporan "bandingkan tiga pengaturan cache halaman katalog"
```

## Membuat laporan dari contoh

Langkah ini membangun contoh laporan dengan data fiktif, supaya kamu bisa melihat hasilnya sebelum menulis laporan sendiri.

1. Pindah ke folder utility:

    ```shell
    cd framework/agentic/utilities/laporan_html
    ```

2. Periksa contohnya:

    ```shell
    python scripts/build_report.py contoh/report.json --periksa
    ```

    Hasilnya satu baris `LOLOS`.

3. Bangun laporannya ke folder `hasil`, beserta PDF-nya:

    ```shell
    python scripts/build_report.py contoh/report.json -o hasil --pdf
    ```

    Setiap file yang ditulis muncul di satu baris `OK` beserta path dan ukurannya.

4. Buka `hasil/report.html` di browser. Arahkan kursor ke batang atau titik grafik untuk melihat nilainya, dan buka **Lihat tabel** di bawah grafik untuk melihat datanya.

Untuk laporanmu sendiri, salin `contoh/kosong.json` ke folder laporan sebagai `report.json`, isi, lalu jalankan perintah yang sama dengan path file itu. Tanpa `-o`, `report.html` ditulis di sebelah `report.json`.

## Isi report.json

Isian di tingkat atas:

| Isian | Wajib | Isi |
|---|---|---|
| `judul` | ya | Jawabannya sebagai judul, misalnya "Cache Redis 5 menit paling cocok untuk halaman katalog". |
| `tentang` | tidak | Apa yang diukur atau dibandingkan. |
| `tanggal` | disarankan | Format `YYYY-MM-DD`, ditampilkan sebagai "13 Desember 2026". |
| `untuk` | tidak | Pembaca bagian atas, misalnya "pemilik produk". |
| `detail_untuk` | tidak | Pembaca bagian detail. Bawaannya "tim teknis". |
| `jawaban` | ya | `utama` berisi satu kalimat jawaban, dan `poin` berisi 2 sampai 5 kalimat. |
| `bagian` | ya | Bagian bernomor untuk pembaca umum. Setiap bagian berisi `judul` dan `isi`. |
| `detail` | tidak | Bagian untuk tim teknis, dengan bentuk yang sama. |
| `lampiran` | tidak | Bagian lampiran setelah Istilah, dengan bentuk yang sama. |
| `istilah` | disarankan | Daftar `istilah`, `arti`, `perumpamaan` (perbandingan sehari-hari), dan `contoh` (dari sistem atau data di laporan ini), menjadi Lampiran A. |
| `referensi` | tidak | Daftar `teks` dan `lokasi` (path atau URL), menjadi lampiran terakhir. |

Setiap `isi` adalah daftar blok, dan setiap blok berisi tepat satu kunci:

| Blok | Gunanya |
|---|---|
| `paragraf` | Satu paragraf. `**tebal**` dan `` `kode` `` boleh dipakai. |
| `poin` | Daftar kalimat. |
| `catatan` | Kotak catatan dengan garis di sisi kiri, misalnya untuk "**Asal angka:** ...". |
| `tabel` | `kolom` dan `baris`. Sel boleh teks, angka, atau `null`. Tulis angka beserta satuannya sebagai teks, misalnya `"820 ms"`. Kolom yang isinya angka rata kanan. Tabel berisi angka dari sistem yang sedang berjalan diberi `live`. |
| `grafik` | Grafik `batang` atau `garis` dengan `judul`, `keterangan` (asal angka), `satuan` (paling banyak 12 huruf), `label`, dan `seri`. |
| `alur` | Diagram alur 2 sampai 5 komponen dengan `langkah` dan `panah`. `tanda` pada langkah boleh `gagal` atau `berubah`. |
| `gambar` | File gambar yang ditanam di halaman, dengan `alt` yang wajib dan `keterangan`. Path-nya relatif terhadap `report.json` dan harus berada di dalam folder itu. |

Contoh blok `grafik` dengan versi yang sedang dipakai sebagai pembanding:

```json
{
  "grafik": {
    "jenis": "garis",
    "judul": "Waktu respons p95 menurut jumlah pengguna bersamaan",
    "keterangan": "Setiap titik adalah load test 10 menit. Sumber: data/load_test.csv.",
    "satuan": "ms",
    "judul_label": "Pengguna bersamaan",
    "label": ["50", "100", "200"],
    "seri": [
      {"nama": "Tanpa cache (sekarang)", "pembanding": true, "nilai": [310, 420, 820]},
      {"nama": "Redis 5 menit", "nilai": [70, 78, 95]}
    ]
  }
}
```

Seri pembanding selalu abu-abu. Seri lain mendapat biru, oranye, lalu merah anggur sesuai urutannya. Satu grafik paling banyak berisi tiga seri berwarna dan satu pembanding. Keempat warna itu sudah diperiksa supaya tetap bisa dibedakan oleh pembaca buta warna, di mode terang maupun gelap.

Tabel berisi angka dari sistem yang sedang berjalan, misalnya angka production dari dashboard, diberi `live` dengan `sumber` dan `dibaca`:

```json
{
  "tabel": {
    "kolom": ["Ukuran", "Production sekarang"],
    "baris": [["p95 halaman katalog", "790 ms"]],
    "live": {"sumber": "dashboard monitoring, instance katalog-1", "dibaca": "2026-12-13 09:40"}
  }
}
```

Di bawah tabel, halaman menulis "Angka live, dibaca dari dashboard monitoring, instance katalog-1 pada 13 Desember 2026 pukul 09.40." Baca ulang angkanya tepat sebelum menulis laporan. Jika dashboard menampilkan beberapa instance, pilih satu saja, karena angka dari beberapa instance yang tercampur tidak menggambarkan satu pun.

Di Lampiran Istilah, perumpamaan dan contoh ditulis di bawah arti setiap istilah, jadi tabelnya tetap dua kolom dan terbaca di layar sempit.

Sampul di bagian atas halaman berisi:

- pembaca bagian atas dari `untuk`, sebagai tulisan kecil di atas judul;
- judul, lalu `tentang` di bawahnya;
- chip berisi tanggal, jumlah bagian, pembaca detail, serta jumlah tabel, grafik, diagram alur, dan gambar;
- kartu Daftar isi yang menaut ke setiap judul bagian, termasuk detail dan lampiran.

Di mode terang, isi halaman berada di latar lavender muda. Kotak jawaban, tabel, grafik, dan alur berada di kartu putih. Di mode gelap hanya sampulnya yang bergaya deck, dan warna gelap halaman tetap seperti biasa. Judul kolom tabel ditulis dengan huruf aslinya, supaya satuan seperti `ms` tidak berubah menjadi `MS`.

Di bawah kotak jawaban, halaman menampilkan jalur baca bernomor: satu tautan untuk setiap bagian bernomor, lalu tautan ke detail dan lampiran. Isinya diambil dari judul bagian, jadi tulis judul bagian yang pendek.

Grafik dan alur menyesuaikan lebar layar, dari ponsel 240 px sampai desktop, dan tidak ada label yang disembunyikan. Di layar sempit, nama batang pindah ke atas batangnya, angka nilai yang panjang turun ke bawah batangnya, dan nama seri di ujung garis pindah ke bawah grafik. Label sumbu yang akan bertabrakan pindah ke baris berikutnya, atau ditulis tegak jika butuh tiga baris atau lebih. Alur berubah dari baris kotak menjadi kolom dengan panah ke bawah jika barisnya tidak muat.

PDF memakai kertas A4 berlatar putih, warna mode terang, dan kartu tanpa bayangan:

- Sampul mengisi halaman pertama.
- Setiap halaman sesudahnya memuat judul laporan di kiri bawah dan nomor halaman di kanan bawah.
- Judul bagian menjadi bookmark, jadi pembaca bisa berpindah bagian dari panel samping di aplikasi pembaca PDF.
- Tabel yang tidak muat di satu halaman menyambung ke halaman berikutnya, dan judul kolomnya berulang.
- Path dan URL yang panjang di dalam tabel dipotong setelah garis miringnya, supaya tabelnya muat di kertas.
- Gambar yang tinggi diperkecil sampai muat di satu halaman bersama keterangannya.

**Lihat tabel** di bawah grafik dan **Lihat sebagai teks** di bawah alur tidak ikut dicetak, karena pembaca tidak bisa membukanya di kertas. Jika pembaca PDF butuh semua angka sebuah grafik, tambahkan blok `tabel`.

## Pesan pemeriksaan

Setiap baris hasil skrip diawali salah satu kata ini:

| Awalan | Arti |
|---|---|
| `GAGAL` | Isi ini harus diperbaiki. Tidak ada file yang ditulis. |
| `PERINGATAN` | Laporan tetap dibuat, tetapi ada aturan menulis yang dilanggar, misalnya kalimat lebih dari 30 kata, em dash, istilah kosong, istilah tanpa perumpamaan atau contoh, grafik tanpa asal angka, tabel lebih dari 4 kolom, sel tabel yang hanya berisi angka tanpa satuan, atau satu kolom dengan dua satuan. |
| `LOLOS` | Isi lolos pemeriksaan (dengan `--periksa`). |
| `OK` | File berhasil ditulis. |

Kode keluar skrip adalah 0 jika berhasil, 1 jika isi perlu diperbaiki atau PDF gagal dibuat, dan 2 jika `report.json` tidak bisa dibaca.

## Memanggil dari Python atau agent

Dari root repository, tambahkan `framework/agentic` ke `sys.path`, lalu panggil fungsinya:

```python
import sys

sys.path.insert(0, "framework/agentic")

from utilities.laporan_html.laporan_html_skill import buat_laporan, periksa_laporan

print(periksa_laporan(isi_json))
print(buat_laporan(isi_json, "uji-cache", pdf=True))
```

`isi_json` boleh berupa dict atau teks JSON. `buat_laporan` menulis `report.json`, `report.html`, dan `report.pdf` di `hasil/uji-cache/`. Ganti folder induknya dengan environment variable `LAPORAN_OUTPUT_DIR`. Kedua fungsi mengembalikan teks dan tidak melempar exception. Jika `langchain-core` ter-install, `periksa_laporan_tool` dan `buat_laporan_tool` adalah fungsi yang sama sebagai tool LangChain.

## Masalah yang sering terjadi

| Masalah | Penyebab | Solusi |
|---|---|---|
| `GAGAL Edge atau Chrome tidak ditemukan` | Browser tidak terpasang di lokasi yang biasa. | Setel `CHROME_PATH` ke file browser-nya, atau buka `report.html` lalu cetak ke PDF dari browser dengan opsi **Header dan footer** dimatikan. |
| PDF tidak berisi judul laporan dan nomor halaman di tepi bawah | Versi Edge atau Chrome di bawah 131 belum bisa menulis di tepi kertas. | Perbarui browser-nya, lalu buat ulang PDF-nya. |
| Tabel terpotong di sisi kanan PDF | Kolomnya terlalu banyak, atau beberapa kolom berisi kata yang sangat panjang tanpa spasi dan garis miring. | Pakai paling banyak 4 kolom per tabel, dan pecah tabel yang berisi beberapa kata panjang. |
| `GAGAL ... gambar.file: ... tidak ditemukan` | Path gambar dibaca relatif terhadap `report.json`. | Tulis path dari folder `report.json`, misalnya `gambar/layar.png`. |
| `GAGAL ... gambar.file: tulis path di dalam folder report.json` | Path gambar absolut, atau keluar dari folder laporan lewat `..`. Isi `report.json` bisa ditulis oleh model, jadi file di luar folder laporan tidak pernah dibaca. | Salin gambarnya ke folder laporan, misalnya ke `gambar/`, lalu tulis path relatifnya. |
| `GAGAL ... paling banyak 3 seri berwarna` | Grafik berisi terlalu banyak seri. | Pecah menjadi dua grafik, atau gabungkan seri kecil menjadi "Lainnya". |
| `GAGAL ... tulis 2 sampai 5 komponen` | Diagram alur terlalu besar untuk satu baris kotak. | Gambar diagramnya sendiri sebagai SVG, lalu pakai blok `gambar`. |
| `GAGAL ... tabel.live: angka dari sistem yang sedang berjalan butuh sumber` | `sumber` kosong, atau `dibaca` tidak berformat `YYYY-MM-DD HH:MM`. | Tulis nama sumber beserta instance-nya, dan jam angka itu dibaca, misalnya `"2026-12-13 09:40"`. |
| `PERINGATAN ... sel berisi angka tanpa satuan` | Sel tabel berisi angka saja, misalnya `820`, walaupun satuannya ada di judul kolom. | Tulis satuannya di sel, misalnya `"820 ms"`. Kolom nomor urut diberi judul `#` supaya tidak ikut diperiksa. |
| Halaman tampil gelap, dan hanya sampulnya yang bergaya deck | Perangkat pembaca memakai mode gelap. | Ini disengaja. Latar lavender dan kartu putih hanya dipakai di mode terang. PDF selalu memakai warna terang dengan latar putih. |
| Label sumbu grafik garis bertumpuk beberapa baris di ponsel | Label tidak pernah disembunyikan. Label yang akan menabrak tetangganya pindah ke baris berikutnya. | Pakai label pendek. Untuk 12 bulan, nama lengkap butuh sampai 4 baris di layar sempit, sedangkan singkatan tiga huruf seperti `Jan` cukup 2 baris. |

## Halaman terkait

- [MCP server](../referensi/mcp.md) untuk daftar prompt, termasuk `buat_laporan`.
- [Membuat infografis satu lembar](membuat-infografis.md) untuk ringkasan visual satu halaman.
- [Grafik perbandingan](membuat-grafik.md) untuk grafik dengan uji statistik dari paket `zul`.
