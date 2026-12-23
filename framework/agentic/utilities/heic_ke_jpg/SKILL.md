---
name: heic-ke-jpg
description: Konversi foto HEIC/HEIF (format foto iPhone, juga .hif) ke JPG dengan kualitas setinggi mungkin. Resolusi penuh, profil warna Display P3/ICC, EXIF (tanggal, kamera, GPS), orientasi, dan tanggal file tetap dipertahankan, dengan chroma 4:4:4. Mendukung satu file atau satu folder (rekursif), proses paralel, burst/multi-gambar, dan transparansi. Pakai setiap kali pengguna ingin mengubah, membuka, mengunggah, atau memakai foto .heic/.heif di aplikasi yang tidak mendukungnya (Windows, web, CapCut, Premiere, Remotion), menyebut "foto iPhone tidak bisa dibuka", "convert heic", "heic ke jpg/jpeg", atau minta konversi "tanpa turun kualitas", meskipun mereka tidak menyebut nama format secara persis.
---

# HEIC ke JPG tanpa kehilangan kualitas yang terlihat

Skrip: `scripts/heic_ke_jpg.py`. Skrip ini memakai dependency inline (PEP 723), jadi `uv` memasang `pillow` dan `pi-heif` sendiri tanpa mengubah environment proyek.

```bash
uv run framework/agentic/utilities/heic_ke_jpg/scripts/heic_ke_jpg.py <file-atau-folder> [opsi]
```

| Opsi | Fungsi |
|---|---|
| `-o DIR` | Folder tujuan. Struktur subfolder dicerminkan. Bawaan: JPG di samping file asli. |
| `-r` | Masuk ke subfolder. |
| `-q N` | Kualitas JPEG (bawaan 95). |
| `--overwrite` | Timpa JPG yang sudah ada. Tanpa opsi ini JPG yang ada dilewati, jadi aman dijalankan ulang. |
| `--all-images` | Ekspor semua gambar dalam satu HEIC (burst/sekuens) sebagai `_1.jpg`, `_2.jpg`, dan seterusnya. |
| `--verify` | Cetak PSNR hasil terhadap dekode HEIC asli. |
| `--workers N` | Jumlah proses paralel (bawaan: jumlah CPU dikurangi 1). |

File HEIC asli tidak pernah diubah atau dihapus. JPG ditulis ke file `.part` lalu di-rename, sehingga konversi yang terputus tidak meninggalkan JPG setengah jadi.

Dari Python atau agent LangChain, pakai `konversi_heic` atau `konversi_heic_tool` di `heic_ke_jpg_skill.py`. Fungsinya mengembalikan teks yang diakhiri baris ringkasan. Tool `konversi_heic_tool` hanya menulis JPG di dalam `HEIC_ROOT` (bawaannya folder kerja): `folder_keluar`, atau folder foto bila `folder_keluar` kosong, harus berada di dalam folder itu. Fotonya sendiri boleh dibaca dari folder lain.

## Mengapa pengaturannya seperti ini

Pengguna yang meminta "tanpa menurunkan kualitas" perlu tahu batasnya dengan jujur: **JPEG selalu lossy dan hanya 8-bit**, jadi konversi yang identik bit demi bit tidak mungkin. Skrip ini membuat selisihnya tidak terlihat:

- **Quality 95 dan subsampling 4:4:4.** JPEG bawaan (4:2:0) membagi dua resolusi warna dan membuat tepi merah atau biru tampak kabur. 4:4:4 mencegahnya. Pada quality 95, PSNR-nya 46 sampai 54 dB, sedangkan di atas sekitar 45 dB mata tidak bisa membedakan. Quality 100 memberi sekitar 60 dB, tetapi file sekitar 2,5 kali lebih besar. Pakai `-q 100` hanya bila pengguna akan mengedit warna secara berat atau memang meminta ukuran maksimum.
- **Profil ICC disalin.** Foto iPhone memakai Display P3. Tanpa profil, warna tampak pucat atau bergeser di aplikasi yang paham color management.
- **Orientasi dinormalkan.** libheif sudah memutar piksel saat dekode, lalu tag EXIF Orientation diset ke 1 agar foto tidak terputar dua kali di Windows Photos atau browser.
- **EXIF dan tanggal file dipertahankan**, sehingga urutan per tanggal di galeri dan editor video tetap benar.
- **HEIC 10-bit/HDR** diturunkan ke 8-bit, karena JPEG tidak bisa menyimpan lebih. Jika pengguna butuh 10 atau 16 bit untuk grading, sarankan PNG 16-bit atau TIFF. Itu di luar skrip ini.
- **Transparansi** diratakan ke latar putih, karena JPEG tidak punya alpha.
- **Dekodernya pi-heif, bukan pillow-heif.** API-nya sama, tetapi wheel pillow-heif membawa encoder x265 yang berlisensi GPL, sedangkan repository ini tidak menerima dependency GPL. pi-heif hanya membaca, dan itu cukup untuk konversi ini.

Ukuran: JPG quality 95 dengan 4:4:4 biasanya 2 sampai 3 kali ukuran HEIC asli, karena HEIC (HEVC) jauh lebih efisien. Ini wajar dan bukan tanda ada yang salah.

## Alur kerja

1. Pastikan targetnya foto HEIC/HEIF. Jika pengguna menyebut "video", jelaskan bahwa video iPhone adalah `.MOV` (HEVC) dan Live Photo menyimpan videonya sebagai `.MOV` terpisah di samping fotonya. Skrip ini tidak menyentuh file `.MOV`.
2. Periksa dulu apakah folder berisi duplikat, misalnya folder hasil ekstrak zip yang isinya sama. Konversi satu salinan saja dan sebutkan duplikatnya kepada pengguna.
3. Jalankan pada satu file dulu dengan `--verify`, lalu pada seluruh folder. Untuk folder besar, pakai `-o` ke folder terpisah agar mudah dihapus atau dipindah.
4. Laporkan jumlah yang dibuat, dilewati, dan gagal dari ringkasan di akhir. File yang gagal (rusak atau varian HEIF yang tidak didukung) tidak menghentikan file lain. Sebutkan namanya kepada pengguna.

Contoh:

```bash
# satu folder iPhone, rekursif, hasil ke folder terpisah
uv run framework/agentic/utilities/heic_ke_jpg/scripts/heic_ke_jpg.py "D:/Foto iPhone" -r -o "D:/Foto iPhone JPG"
# cek kualitas satu file
uv run framework/agentic/utilities/heic_ke_jpg/scripts/heic_ke_jpg.py IMG_0001.HEIC --verify
```
