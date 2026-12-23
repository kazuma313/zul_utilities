---
date:
  created: 2026-12-21
categories:
  - "Testing"
authors:
  - kurnia
draft: true
---

# Menguji pendeteksi ketukan dengan suara klik yang jawabannya pasti

Skill `photo_dump` di Zul memotong foto dan klip mengikuti ketukan lagu. Ketukannya diambil oleh `analyze_audio.py` dari skill `clip`. Dari lagu sungguhan, saya tidak bisa menilai apakah ketukannya tepat, karena tidak ada daftar ketukan yang benar untuk dibandingkan. Jadi saya membuat suara klik 120 BPM yang jawabannya sudah diketahui, lalu membandingkan hasil pendeteksi dengan jawaban itu.

<!-- more -->

## Yang saya pelajari

### Lagu buatan dengan jawaban di tangan

Pada 120 BPM, jarak antar-ketukan adalah 60 / 120 = 0,5 detik. Skrip ini membuat file WAV 10 detik dengan klik pendek di detik 0; 0,5; 1; sampai 9,5. Totalnya 20 klik, dan daftar waktunya adalah jawaban yang benar:

```python
import math
import struct
import wave

RATE = 22050
BPM = 120
SECONDS = 10
CLICK = 0.01  # panjang satu klik: 10 ms

step = 60 / BPM  # 0,5 detik
samples = [0.0] * (RATE * SECONDS)
for k in range(int(SECONDS / step)):
    start = round(k * step * RATE)
    for i in range(int(CLICK * RATE)):
        samples[start + i] = math.sin(2 * math.pi * 1000 * i / RATE) * (1 - i / (CLICK * RATE))

with wave.open("klik-120bpm.wav", "wb") as out:
    out.setnchannels(1)
    out.setsampwidth(2)
    out.setframerate(RATE)
    out.writeframes(b"".join(struct.pack("<h", int(v * 32000)) for v in samples))
```

Lalu pendeteksi dijalankan dari root repository Zul:

```shell
uv run --no-project --python 3.11 --with librosa python -I framework/agentic/skills/clip/scripts/analyze_audio.py klik-120bpm.wav --length 10 --json beats.json
```

### Hasilnya dibandingkan dengan jawaban

Setiap ketukan yang ditemukan dicocokkan dengan klik terdekat:

| Yang diukur | Hasil |
|---|---|
| Klik di file | 20, setiap 0,5 detik mulai detik 0 |
| Ketukan yang ditemukan | 19, mulai 0,51 detik |
| Selisih terbesar ke klik terdekat | 0,03 detik |
| Klik tanpa pasangan | detik 0 |
| `tempo_bpm` | 117,5 |
| `beat_sec` (jarak rata-rata) | 0,511 detik |

Batas yang saya pakai adalah satu frame video 30 fps, sekitar 0,033 detik. Semua ketukan yang ditemukan ada di bawah batas itu.

Saat menguji `photo_dump`, saya memakai click track lain dengan tempo yang sama: nada 880 Hz yang meredam lebih pelan, dibuat dengan filter `aevalsrc` di ffmpeg. Hasilnya 18 ketukan mulai 1,02 detik: dua klik pertama terlewat, dan selisih terbesarnya juga 0,03 detik. Jadi berapa ketukan awal yang terlewat ikut bergantung pada bunyi kliknya.

### Tiga hal yang baru terlihat dengan jawaban pasti

1. **Ketukan paling awal bisa terlewat.** Potongan pertama video jangan bergantung pada ketukan di detik 0. Saya menjalankan analisis yang sama dua kali, dan daftar ketukannya identik, jadi ini sifat pendeteksi pada input ini, bukan kesalahan acak.
2. **Tempo ringkasan berbeda dari tempo sebenarnya.** Tempo yang dilaporkan 117,5 BPM, jadi `beat_sec` 0,511 detik, padahal ketukannya sendiri tepat. Kalau potongan dihitung dari `beat_sec`, selisihnya bertambah 0,011 detik di setiap ketukan, dan setelah 50 ketukan sekitar 0,55 detik, lebih dari satu ketukan. Jarak rata-rata dari daftar ketukan, (9,52 - 0,51) / 18, sekitar 0,5006 detik, jauh lebih dekat ke 0,5. Jadi video dipotong dengan daftar waktu ketukan, bukan dengan angka tempo.
3. **Ketukan di luar bagian yang dianalisis hanya ditebak.** Tanpa `--length`, `analyze_audio.py` hanya membaca 35 detik lagu. Sesudah ketukan terakhir di daftar, `build_dump.py` menebak ketukan berikutnya dengan jarak rata-rata daftar itu. Kalau tempo bagian akhir lagu berbeda, tebakan itu meleset makin jauh.

Untuk hal ketiga, `build_dump.py` sekarang memberi peringatan kalau video lebih panjang dari daftar ketukan:

```text
PERINGATAN beats hanya sampai ketukan 69 (detik 34.5), sedangkan end 120; ketukan sesudahnya ditebak dari jarak rata-rata dan bisa meleset. Jalankan analyze_audio.py lagi dengan --length sepanjang video
```

Angka di contoh peringatan itu rekaan, dan `end` di sana adalah nomor ketukan, bukan detik. Waktu ketukan juga dihitung dari `--start`, jadi `music_start` di `dump.json` harus sama dengan `--start` yang dipakai saat analisis.

### Pelajaran kedua: ukur suara hasil render terhadap sumbernya

Click track 880 Hz tadi juga saya pakai sebagai lagu untuk render percobaan, supaya fade-out di akhir video bisa diperiksa. Pemeriksaan pertama membaca -71 dB di dekat akhir video, dan hampir saya anggap bukti fade-out bekerja. Ternyata di titik itu klik terakhir sudah habis berbunyi, dan klik berikutnya jatuh sesudah video selesai. Angka itu tidak berkata apa pun tentang fade.

Pemeriksaan diulang dengan membandingkan audio render dengan audio sumber di jendela waktu yang sama. Perbandingan render terhadap sumber adalah 0,93, 0,69, dan 0,45, dengan harapan 0,88, 0,66, dan 0,45 dari kurva fade. Puncak klik di render juga jatuh tepat setiap 0,50 detik mulai detik 0.

### Yang bisa dipakai lagi

- Untuk menguji pendeteksi, buat input yang jawabannya sudah diketahui, lalu tulis batas selisihnya sebelum menjalankan.
- Hitung dua hal: selisih ketukan yang ditemukan, dan klik yang tidak ditemukan sama sekali.
- Jalankan dua kali dengan input yang sama. Hasil yang identik berarti kesalahannya sifat alat, bukan kebetulan.
- Pakai daftar hasil, bukan angka ringkasan seperti tempo.
- Ukur hasil terhadap sumbernya, bukan terhadap angka mutlak yang bisa kebetulan cocok.

## Yang masih belum saya pahami

- Kenapa ketukan pertama terlewat? `analyze_audio.py` memanggil `librosa.beat.beat_track` dengan pengaturan bawaan, termasuk `trim`, yang memangkas ketukan lemah di awal dan akhir. Saya belum mencoba apakah mematikannya mengubah hasil ini.
- Jarak rata-rata dihitung dari ketukan pertama dan terakhir di daftar. Kalau pendeteksi melewatkan satu ketukan di tengah lagu, jaraknya ikut membesar. Seberapa sering itu terjadi di lagu sungguhan?
- Batas satu frame cocok untuk potongan video 30 fps. Untuk animasi yang mengikuti ketukan di 60 fps, batas apa yang masih terasa pas?

## Sumber

- librosa, [librosa.beat.beat_track](https://librosa.org/doc/latest/generated/librosa.beat.beat_track.html)
- Python, [wave](https://docs.python.org/3/library/wave.html)
