---
date:
  created: 2026-12-20
categories:
  - "Keamanan"
authors:
  - kurnia
draft: true
---

# Angka dari file rencana bisa menambah filter ffmpeg

Skill `clip` di Zul memotong setiap klip dengan ffmpeg menurut `plan.json`. Posisi potongannya, `crop_x` dan `crop_y`, ditempel langsung ke string filter ffmpeg. Nilai yang disusun dengan tanda kutip dan koma bisa menambah filter sendiri, misalnya `movie=` yang membaca file lain ke dalam video. Perbaikannya: setiap angka dari rencana dibaca sebagai angka dalam rentangnya, dan nilai lain ditolak sebelum ffmpeg jalan.

<!-- more -->

## Yang saya pelajari

### Apa yang terjadi

Skrip `prepare_footage.py` memotong setiap klip menjadi pita 16:9. Posisi pita dibaca dari `plan.json`: `crop_x` 0 berarti kiri, 1 berarti kanan, dan `crop_y` 0 berarti atas. Versi lama menyusun filter crop seperti ini, dan nilainya diambil langsung dari rencana:

```python
def crop_filter(crop_x: float = 0.5, crop_y: float = 0.5, grade: str = "none") -> str:
    crop = ("crop=w='min(iw,ih*16/9)':h='min(ih,iw*9/16)'"
            f":x='max(0,min(iw-ow,iw*{crop_x}-ow/2))':y='max(0,min(ih-oh,ih*{crop_y}-oh/2))'")
    ...

"vf": crop_filter(entry.get("crop_x", 0.5), entry.get("crop_y", 0.5), grade),
```

Type hint `float` di atas tidak memeriksa apa pun saat program jalan.

Untuk `crop_x` 0.3, hasilnya ekspresi biasa. Tetapi `plan.json` adalah file teks, dan nilainya tidak harus angka. Di string filter ffmpeg, tanda kutip membungkus ekspresi dan koma memisahkan filter. Teks yang disusun dengan tepat bisa menutup ekspresi `x` lebih awal, lalu menambah filter sendiri. Filter `movie=` misalnya membaca file lain ke dalam video, padahal skrip tidak pernah meminta file itu.

### Daftar argumen tidak cukup

Perintahnya sudah berupa daftar untuk `subprocess.run`, tanpa shell. Itu mencegah `;` atau `&` di sebuah argumen menjadi perintah baru. Tetapi string setelah `-vf` dibaca oleh ffmpeg sendiri sebagai filtergraph, dan koma di sana tetap pemisah filter. Daftar argumen hanya menutup jalan lewat shell, bukan bahasa program yang menerima argumennya.

### Perbaikan: baca angka, tolak sisanya

Setiap angka dari rencana sekarang lewat satu fungsi:

```python
def number(entry: dict, key: str, default: float, where: str, high: float | None = None) -> float:
    """Angka dari plan.json, 0 sampai `high`. Nilai lain ditolak sebelum masuk ke filter ffmpeg."""
    value = entry.get(key, default)
    try:
        result = math.nan if isinstance(value, bool) else float(value)
    except (TypeError, ValueError):
        result = math.nan
    if not math.isfinite(result) or result < 0 or (high is not None and result > high):
        limit = "0 atau lebih" if high is None else f"0 sampai {high:g}"
        raise PlanError(f"{where}: {key} harus angka {limit}, bukan {value!r}")
    return result
```

Fungsi ini dipakai untuk `crop_x`, `crop_y`, `start`, dan `music_start`. Ada tiga hal kecil yang penting:

- `true` ditolak. `float(True)` menghasilkan 1.0, jadi tanpa pemeriksaan `isinstance(value, bool)` nilai itu lolos sebagai 1.
- Teks `"nan"` dan `"inf"` bisa diubah `float()` menjadi angka, jadi `math.isfinite` ikut memeriksa.
- Teks yang memang angka, misalnya `"0.25"`, tetap diterima.

Fungsi `framing()` yang menyusun filter crop juga memanggil `float()` sendiri. Jadi `crop_filter()` yang dipanggil langsung dengan teks berkutip, tanpa lewat `plan.json`, tetap gagal dengan `ValueError`.

### Test yang memakai nilai jahat

Test-nya memakai nilai seperti yang akan dikirim orang yang berniat buruk:

| Nilai di `plan.json` | Pesan yang diharapkan |
|---|---|
| `crop_x` berisi teks berkutip dengan `movie=` | `clip-01.mp4: crop_x harus angka 0 sampai 1` |
| `crop_y` 1.4 | `clip-01.mp4: crop_y harus angka 0 sampai 1` |
| `crop_y` true | `clip-01.mp4: crop_y harus angka 0 sampai 1` |
| `start` -2 | `clip-01.mp4: start harus angka 0 atau lebih` |
| `start` "nan" | `clip-01.mp4: start harus angka 0 atau lebih` |
| `music_start` "12;x" | `plan: music_start harus angka 0 atau lebih` |

Nilai 1.4 menarik. Di versi lama nilai itu tidak membuat error, karena `max` dan `min` di ekspresi menjepit pita ke tepi. Pemakai tidak pernah tahu bahwa posisi pitanya bukan yang ia tulis. Sekarang ia mendapat pesan yang menyebut klip dan kuncinya.

### Perbaikan kedua di commit yang sama: tulis hanya di satu folder

`pratinjau_rencana` dan `siapkan_footage`, beserta dua tool LangChain di atasnya, sekarang hanya menulis di dalam `CLIP_ROOT` (bawaannya folder kerja). Aturannya sama dengan utility `dokumen_induk`. Lembar pratinjau juga harus berakhiran `.jpg` dan tidak boleh menimpa file footage di rencana. Sebelumnya, lembar pratinjau yang namanya sama dengan foto sumber menimpa foto itu.

### Dua jalur yang terlewat

Review keamanan sesudah push menemukan dua jalur yang belum saya tutup. Pertama, `salin_template` juga menulis folder, tetapi belum memeriksa `CLIP_ROOT`. Kedua, `music` di `plan.json` boleh menunjuk file apa saja, dan `copy_music` menyalinnya apa adanya ke `public/music/` proyek. Isian seperti `"music": "../.env"` akan ikut tersalin. Sekarang `salin_template` memakai pemeriksaan folder yang sama, dan `music` harus file audio atau video. Pemeriksaannya ada di `copy_music` sendiri, jadi skill `photo_dump` yang memanggil fungsi itu ikut terlindungi.

Saya hanya memeriksa angka yang masuk ke filter, padahal path yang masuk ke operasi file juga berasal dari rencana yang sama. Sekarang saya mendaftar semua tempat nilai dari file rencana dipakai, baik di perintah maupun di operasi file, sebelum menganggap perbaikannya selesai.

### Yang bisa dipakai lagi

- Daftar argumen menutup shell, bukan bahasa program yang menerima argumen itu. Filtergraph ffmpeg, ekspresi, pola glob, dan query punya aturan sendiri.
- Angka dari file dibaca sebagai angka, dengan rentangnya, sebelum disusun ke perintah.
- Tolak `bool` secara khusus, dan periksa `nan` serta `inf`.
- Pesan yang menyebut file dan kuncinya lebih berguna daripada error ffmpeg yang panjang.

## Yang masih belum saya pahami

- ffmpeg punya aturan escaping sendiri untuk filtergraph. Apakah ada cara menyusun filtergraph yang aman seperti query berparameter di SQL, sehingga nilai tidak pernah dibaca sebagai bagian dari bahasa filter?
- Apakah pemeriksaan sebaiknya dipindah ke JSON Schema untuk seluruh `plan.json`, bukan fungsi per kunci?

## Sumber

- FFmpeg, [FFmpeg Filters Documentation](https://ffmpeg.org/ffmpeg-filters.html) (bagian tentang sintaks filtergraph dan filter `movie`)
- Python, [subprocess](https://docs.python.org/3/library/subprocess.html)
- Python, [math](https://docs.python.org/3/library/math.html) (`math.isfinite`)
