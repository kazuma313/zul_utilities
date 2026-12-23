---
date:
  created: 2026-12-21
categories:
  - "Testing"
authors:
  - kurnia
draft: true
---

# Rata-rata piksel menyembunyikan gambar yang terbalik

Sebagian video HP hasil rekam ulang menyimpan putaran dan cermin di metadata. Pemutar biasa hanya membaca sudut putarnya, tetapi ffmpeg menjalankan cerminnya juga, jadi tulisan di video keluar terbalik. Skill `clip` dan `photo_dump` di Zul membaliknya lagi. Test untuk perbaikan itu awalnya membaca warna rata-rata, dan hasil `143 > 143` menunjukkan bahwa rata-rata tidak bisa melihat arah gambar.

<!-- more -->

## Yang saya pelajari

### Masalah pertama: klip yang keluar terbalik

Metadata video bisa berisi display matrix: matriks 3x3 yang memberi tahu pemutar cara memutar dan mencerminkan gambar saat ditampilkan. Untuk mencobanya, saya membuat klip polos lalu menyalinnya dengan putaran 270 derajat dan cermin, tanpa mengubah pikselnya:

```shell
ffmpeg -display_rotation 270 -display_hflip -i polos.mp4 -c copy cermin.mp4
ffprobe -v error -select_streams v:0 -show_entries stream_side_data -of json cermin.mp4
```

Bagian yang penting dari keluaran ffprobe:

```text
"displaymatrix": "
00000000:            0       65536           0
00000001:        65536           0           0
00000002:            0           0  1073741824
",
"rotation": -90
```

Angka 65536 berarti 1. Dua angka pertama di dua baris pertama, yaitu 0 1 dan 1 0, menyimpan putaran dan cermin. Determinannya 0 x 0 - 1 x 1 = -1. Putaran saja selalu memberi determinan positif, jadi determinan negatif berarti ada cermin. ffprobe juga menulis `rotation: -90`, dan hanya angka itu yang dibaca pemutar biasa.

`prepare_footage.py` di skill `clip` memeriksanya seperti ini (disingkat):

```python
for side in stream.get("side_data_list", []):
    rows = [line.split(":", 1)[1].split()
            for line in side.get("displaymatrix", "").splitlines() if ":" in line]
    if len(rows) >= 2:
        (a, b), (c, d) = (float(v) for v in rows[0][:2]), (float(v) for v in rows[1][:2])
        return a * d - b * c < 0
```

Klip yang tercermin mendapat filter `hflip` sesudah rotasi otomatis ffmpeg, dan log menandainya dengan `(cermin dibalik)`. Hasilnya sama dengan gambar yang terlihat di pemutar.

### Masalah kedua: test yang tidak bisa melihat arah

Untuk menguji perbaikan itu, test di `photo_dump` membuat gambar uji: kotak merah 160x90 di kiri dan kotak biru 160x90 di kanan, digabung menjadi 320x90. Salinannya diberi cermin di metadata dengan `-display_hflip`. Setelah alat membaliknya, merah harus kembali di kiri.

Fungsi pembaca pertama memperkecil frame menjadi 2x1 piksel dengan `scale=2:1`, lalu membandingkan merah dan biru di piksel kiri dan kanan. Test-nya gagal:

```text
>       assert r_left > b_left and b_right > r_right
E       assert (143 > 143)
```

Saya ulangi pembacaannya di luar test, untuk klip polos dan klip bercermin, dengan dan tanpa `hflip`. Piksel tunggal diambil 10 piksel dari tepi, di tengah tinggi, sama seperti fungsi pembaca yang baru di bawah:

| Klip yang dibaca | Piksel tunggal kiri | Piksel tunggal kanan | 2x1 kiri | 2x1 kanan |
|---|---|---|---|---|
| Polos | (253, 0, 0) merah | (0, 0, 254) biru | (143, 16, 143) | (108, 0, 108) |
| Bercermin, tanpa `hflip` | (0, 0, 254) biru | (253, 0, 0) merah | (108, 0, 108) | (143, 16, 143) |
| Bercermin, dengan `hflip` | (253, 0, 0) merah | (0, 0, 254) biru | (143, 16, 143) | (108, 0, 108) |

Di kolom 2x1, merah selalu sama dengan biru, ke arah mana pun gambarnya menghadap. Filter pengecil mengambil piksel dari daerah yang lebar, jadi kedua sisi tercampur. Perbandingan merah dan biru di sana tidak pernah bisa membuktikan arah. Kolom piksel tunggal langsung menunjukkan arahnya.

### Perbaikan: satu piksel di dekat setiap tepi

Fungsi pembaca yang baru meminta frame pertama sebagai `rawvideo` rgb24, lalu mengambil satu piksel 10 piksel dari tepi kiri dan satu dari tepi kanan, di tengah tinggi:

```python
def left_and_right(path):
    """RGB of one pixel near the left edge and one near the right edge, half way down."""
    width, height = bd.probe_size(path)
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-frames:v", "1",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True,
        check=True,
    ).stdout
    row = height // 2 * width * 3
    return [tuple(raw[row + x * 3 : row + x * 3 + 3]) for x in (10, width - 10)]
```

Syarat lulusnya tetap `r_left > b_left and b_right > r_right`, dengan tanda lebih besar yang tegas. Test juga memeriksa bahwa log memuat `(cermin dibalik)`.

Baris kedua di tabel adalah hasil yang sengaja salah: klip bercermin tanpa `hflip`. Di baris itu piksel kiri biru, jadi syarat tadi gagal seperti seharusnya. Seandainya syaratnya ditulis `>=` dengan pembacaan 2x1, klip yang tidak dibalik memberi `108 >= 108` di kiri dan `143 >= 143` di kanan. Keduanya benar, jadi test akan lulus walaupun klipnya tidak pernah dibalik.

### Yang bisa dipakai lagi

- Pilih ukuran yang berubah kalau kesalahan yang diuji terjadi. Rata-rata warna tidak berubah saat gambar dicerminkan.
- Buat gambar uji yang jawabannya terlihat: dua warna untuk arah kiri-kanan, atau atas-bawah untuk putaran.
- Sebelum memercayai test yang lulus, lihat dulu test itu gagal pada hasil yang sengaja salah.
- Satu metadata bisa dibaca berbeda oleh program yang berbeda. Periksa dengan alat yang benar-benar dipakai untuk memproses, bukan hanya dengan pemutar.

## Yang masih belum saya pahami

- Pemutar mana saja yang mengabaikan cermin di display matrix, dan mana yang menjalankannya? Saya belum mencobanya satu per satu.
- ffprobe menulis display matrix sebagai teks. Apakah ada cara membaca putaran dan cermin yang lebih pasti daripada mem-parse teks itu?

## Sumber

- FFmpeg, [ffmpeg Documentation](https://ffmpeg.org/ffmpeg.html) (opsi `-display_rotation` dan `-display_hflip`)
- FFmpeg, [ffprobe Documentation](https://ffmpeg.org/ffprobe.html)
- FFmpeg, [FFmpeg Filters Documentation](https://ffmpeg.org/ffmpeg-filters.html) (filter `hflip` dan `scale`)
