# Mengonversi foto HEIC ke JPG

Utility `heic_ke_jpg` mengubah foto iPhone berformat `.heic` atau `.heif` menjadi `.jpg`, dari terminal untuk satu folder sekaligus, dari kode Python, atau sebagai tool di agent. Utility ini tidak memakai model AI.

Hasilnya dibuat semirip mungkin dengan aslinya: resolusi penuh, quality 95 dengan chroma 4:4:4, profil warna ICC (Display P3 dari iPhone), EXIF (tanggal ambil, kamera, GPS), dan tanggal file. File HEIC asli tidak pernah diubah atau dihapus.

**Sebelum mulai:** `uv` ter-install dan kamu berada di root repository Zul. Utility ini ada di `framework/agentic/utilities/heic_ke_jpg/` dan tidak ikut paket yang di-install lewat `pip install zul`.

## Mengonversi satu folder

Skripnya mencatat dependency-nya sendiri (`pillow` dan `pi-heif`) di bagian atas file, jadi `uv run` meng-install-nya di environment terpisah tanpa mengubah environment proyek.

1. Coba satu file dulu dengan `--verify` untuk melihat selisih kualitasnya:

    ```shell
    uv run framework/agentic/utilities/heic_ke_jpg/scripts/heic_ke_jpg.py "D:/Foto iPhone/IMG_5909.HEIC" --verify
    ```

    Skrip mencetak satu baris per file, lalu ringkasannya:

    ```text
    1 file, quality 95, subsampling 4:4:4, 7 proses
    [ok] IMG_5909.HEIC -> IMG_5909.jpg  2268x4032  0.8MB -> 2.4MB  ICC  PSNR 48.7 dB
    Selesai: 1 JPG dibuat, 0 dilewati (sudah ada), 0 gagal.
    ```

    PSNR di atas sekitar 45 dB berarti selisihnya tidak terlihat mata.

2. Konversi seluruh folder, termasuk subfolder, ke folder baru:

    ```shell
    uv run framework/agentic/utilities/heic_ke_jpg/scripts/heic_ke_jpg.py "D:/Foto iPhone" -r -o "D:/Foto iPhone JPG"
    ```

    Struktur subfolder ikut dicerminkan di folder tujuan. Tanpa `-o`, JPG ditulis di samping file aslinya.

JPG yang sudah ada dilewati saat skrip dijalankan lagi, jadi perintah yang sama aman diulang. Tambahkan `--overwrite` untuk menimpanya. File yang rusak dicatat sebagai `[gagal]` dan tidak menghentikan file lain.

Opsi lainnya:

| Opsi | Fungsi |
|---|---|
| `-q N` | Kualitas JPEG 1 sampai 100. Bawaan 95. |
| `--all-images` | Ekspor semua gambar dalam satu HEIC (burst) sebagai `_1.jpg`, `_2.jpg`, dan seterusnya. |
| `--workers N` | Jumlah proses paralel. Bawaan: jumlah CPU dikurangi 1. |

## Memakai dari Python atau agent

Install kebutuhannya ke environment proyek, lalu panggil `konversi_heic`:

```shell
uv pip install pillow pi-heif
```

```python
import sys

sys.path.insert(0, "framework/agentic")
from utilities.heic_ke_jpg.heic_ke_jpg_skill import konversi_heic

print(konversi_heic("D:/Foto iPhone", folder_keluar="D:/Foto iPhone JPG", rekursif=True))
```

Fungsi ini mengembalikan teks berisi baris `[ok]`, `[ada]`, dan `[gagal]`, diakhiri baris `Selesai: ...`, dan tidak pernah melempar exception. Untuk agent LangChain, pakai `konversi_heic_tool` dari modul yang sama. Nilainya `None` jika `langchain-core` belum ter-install. Tool ini hanya menulis JPG di dalam folder `HEIC_ROOT` (bawaannya folder kerja), jadi path dari model tidak bisa menulis di luar folder itu. Atur `HEIC_ROOT` bila JPG-nya perlu ditulis di folder lain. Fungsi `konversi_heic` tidak dibatasi, karena dipanggil dari kode milikmu sendiri.

## Batas yang perlu kamu tahu

- **JPEG selalu lossy dan hanya 8-bit.** Konversi yang identik bit demi bit tidak mungkin. Foto HEIC 10-bit (HDR) diturunkan ke 8-bit. Untuk grading warna berat, simpan sebagai PNG 16-bit atau TIFF dengan alat lain.
- **Ukuran file naik 2 sampai 3 kali.** HEIC memakai kompresi HEVC yang jauh lebih efisien dari JPEG, jadi kenaikan ini wajar.
- **Transparansi diratakan ke putih**, karena JPEG tidak punya alpha.
- **Video tidak disentuh.** Video iPhone dan bagian video dari Live Photo adalah file `.MOV` terpisah.

## Mengapa pi-heif, bukan pillow-heif

Kedua paket memakai libheif dan API-nya sama. Wheel pillow-heif membawa encoder x265 yang berlisensi GPL, sedangkan Zul tidak menerima dependency GPL. pi-heif (BSD-3) hanya membaca HEIC, dan konversi ini memang hanya perlu membaca.

## Menjalankan test

Test memakai enam file HEIC sintetis berukuran 64x48 piksel di `tests/data`, jadi tidak ada foto asli di repository:

```shell
uv run --with pi-heif pytest framework/agentic/utilities/heic_ke_jpg -q
```

Tanpa `pi-heif`, test-nya dilewati.
