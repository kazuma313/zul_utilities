# Membuat video photo dump

Skill `photo_dump` membuat video recap vertikal 9:16 untuk Instagram Story, Reels, atau TikTok dari satu folder foto dan video HP. Setiap foto atau klip jatuh ke layar sebagai kartu tepat di ketukan atau setengah ketukan lagu. Judul muncul huruf demi huruf, dan setiap file di folder dipakai tepat satu kali.

Video selalu 1080x1920 pada 30 fps. Area 270 px teratas dan 230 px terbawah dibiarkan kosong dari kartu dan judul, karena di Instagram Story area itu tertutup nama akun dan kotak balasan.

Skill ini bekerja bersama code assistant yang bisa melihat gambar. Assistant mengurutkan momen dan menaruhnya di ketukan, memeriksa framing-nya di lembar pratinjau, lalu skrip membuat proxy footage dan Remotion merender videonya.

**Sebelum mulai:**

- Python 3.10 atau lebih baru dan `uv`.
- ffmpeg dan ffprobe di PATH. Periksa dengan `ffmpeg -version`. File `ffmpeg.exe` yang hanya ada di folder kerja tidak dipakai.
- Node.js 18 atau lebih baru untuk Remotion.
- Kamu berada di root repository Zul. Skill ini ada di `framework/agentic/skills/photo_dump/` dan tidak ikut paket yang di-install lewat `pip install zul`. Skill ini juga memakai skrip skill `clip` di folder sebelahnya.
- Foto iPhone berformat HEIC sudah diubah ke JPG. Caranya ada di [Mengonversi foto HEIC ke JPG](mengonversi-heic-ke-jpg.md).

> [!WARNING]
> Remotion tidak berlisensi MIT. Perorangan dan perusahaan sampai 3 orang boleh memakainya gratis. Perusahaan yang lebih besar butuh company license dari remotion.pro sebelum merender video untuk keperluan perusahaan.

## Memilih tema

| Tema | Tampilan | Cocok untuk |
|---|---|---|
| `story` | Kartu berbingkai putih bertumpuk dan sedikit miring di atas latar kertas, dengan label bulan di bawahnya | Recap kronologis per bulan |
| `full` | Setiap momen memenuhi layar, dan crop-nya menjaga orang tetap terlihat | Lagu cepat dan footage yang kuat |
| `credits` | Satu kartu besar di kiri, dan kredit bergulir di kolom kanan | Penutup tahun dan ucapan terima kasih |

Tema `story` dan `credits` bisa menampilkan tanggal ala kamera film di sudut kartu. Tanggalnya dibaca dari EXIF foto atau creation time video.

## Meminta video ke code assistant

Tempel teks ini ke code assistant, lalu ganti path footage dan lagunya:

```text
Buatkan video photo dump dengan skill photo_dump di repository Zul (framework/agentic/skills/photo_dump). Baca SKILL.md di folder itu lebih dulu.

Footage: D:/foto_2026 (foto dan video HP, semuanya dipakai)
Lagu: D:/musik/lagu.mp3, mulai dari detik 12
Tema: story, dengan label bulan dan tanggal di kartu
Judul penutup: 2026

Taruh setiap momen di ketukan lagu, periksa framing-nya di lembar pratinjau sebelum encoding, dan buat proyeknya di luar repository Zul.
```

Assistant akan menjalankan langkah-langkah di bagian berikutnya dan menunjukkan lembar pratinjau sebelum merender.

## Membuat video langkah demi langkah

1. Ambil ketukan lagu. `--start` adalah detik lagu yang menjadi awal video, dan `--length` adalah panjang video dalam detik:

    ```shell
    uv run --no-project --python 3.11 --with librosa python -I framework/agentic/skills/clip/scripts/analyze_audio.py D:/musik/lagu.mp3 --start 12 --length 60 --json D:/foto_2026/beats.json
    ```

    Tanpa `--length`, skrip hanya membaca 35 detik lagu.

2. Opsional: cari posisi orang di setiap foto dan video, supaya crop dan ukuran kartu tidak memotong orang:

    ```shell
    uv run --extra detection python framework/agentic/skills/photo_dump/scripts/detect_people.py D:/foto_2026 --out D:/foto_2026/people.json
    ```

    Pertama kali dijalankan, bobot model RF-DETR diunduh ke cache. Video diperiksa dua kali per detik.

3. Salin template ke folder di luar repository, lalu install dependency-nya:

    ```shell
    cp -r framework/agentic/skills/photo_dump/assets/template ../recap-foto
    npm install --prefix ../recap-foto
    ```

    Di PowerShell, ganti `cp -r` dengan `Copy-Item -Recurse`.

4. Tulis `dump.json` di folder footage. Semua waktu ditulis dalam ketukan, bukan detik:

    ```json title="dump.json"
    {
      "theme": "story",
      "grade": "unified",
      "music": "lagu.mp3", "music_start": 12,
      "beats": "beats.json",
      "people": "people.json",
      "end": 12,
      "resets": [6],
      "date_stamp": true,
      "slots": [
        {"src": "taman.jpg", "at": 0, "label": "JANUARI"},
        {"src": "pantai.mov", "at": 1, "beats": 0.5, "in": 3.2, "label": "JANUARI"},
        {"src": "kebun.jpg", "at": 1.5, "beats": 2, "label": "FEBRUARI", "flash": true},
        {"src": "sepeda.mp4", "at": 3.5, "beats": 2.5, "label": "MARET"},
        {"src": "penutup.jpg", "at": 6, "beats": 6, "shrink_at": 8}
      ],
      "titles": [
        {"text": "2026", "at": 8.5, "end": 11.5, "style": "big", "color": "rose", "y": 0.25}
      ]
    }
    ```

    - `at` adalah ketukan saat momen muncul, dan `0.5` berarti setengah ketukan. `beats` adalah lama gilirannya, bawaan 1 ketukan.
    - `in` adalah detik mulai video sumber. Foto tidak memakai `in`.
    - `end` adalah ketukan saat video selesai.
    - `resets` membersihkan tumpukan kartu tema `story` di ketukan itu.
    - `shrink_at` mengecilkan kartu terakhir dan menurunkannya, supaya judul punya tempat.
    - `music_start` harus sama dengan `--start` di langkah 1.
    - `music` harus file audio atau video, karena file itu disalin apa adanya ke `public/music`.

    Daftar lengkap kunci, termasuk `focus`, `speed`, `center`, dan `credits`, ada di `SKILL.md` di folder skill.

5. Buat lembar pratinjau dan periksa framing setiap momen. Simpan lembarnya di folder proyek, bukan di folder footage:

    ```shell
    uv run --no-project python -I framework/agentic/skills/photo_dump/scripts/build_dump.py --plan D:/foto_2026/dump.json --preview ../recap-foto/lembar.jpg
    ```

    Kotak hijau menandai orang yang dijaga tetap terlihat, kotak putih bagian yang terlihat di tema `full`, dan kotak merah bagian kartu yang tertutup kolom kredit. Bila orangnya terpotong, isi `focus` di slot itu dengan `[x0, y0, x1, y1]` dalam pecahan 0 sampai 1, lalu buat lembarnya lagi.

6. Buat proxy footage dan `plan.json` di proyek:

    ```shell
    uv run --no-project python -I framework/agentic/skills/photo_dump/scripts/build_dump.py --plan D:/foto_2026/dump.json --project ../recap-foto
    ```

    Skrip menulis `public/footage/`, menyalin lagu ke `public/music/`, dan menulis `src/dump/plan.json`. Baris yang diawali `PERINGATAN` perlu kamu periksa sebelum render.

7. Periksa satu still, lalu render dari folder proyek:

    ```shell
    npx remotion still PhotoDump out/a.png --frame=30
    npm run render
    ```

    Hasilnya `out/dump.mp4`. Di laptop pengujian, render video 8 detik butuh 1 menit 44 detik, termasuk bundling.

## Masalah yang sering muncul

| Masalah | Penyebab | Solusi |
|---|---|---|
| `build_dump.py` berhenti dengan "belum dipakai: ..." | Ada foto atau video di folder yang tidak masuk slot mana pun | Tambahkan slot untuk file itu, atau beri nama file awalan yang didaftarkan di `ignore`, misalnya `"ignore": ["cadangan-"]`. |
| `build_dump.py` berhenti dengan "lebih dari sekali: ..." | Satu file dipakai di dua slot | Hapus salah satu slot. Pesannya menyebut nomor slot-nya. |
| `build_dump.py` berhenti dengan "foto HEIC belum diubah ke JPG" | Ada foto `.heic` di folder footage | Ubah ke JPG dengan utility `heic_ke_jpg`, lalu pindahkan file HEIC-nya keluar folder. |
| `PERINGATAN beats hanya sampai ketukan ...` | `beats.json` lebih pendek dari video. Ketukan sesudahnya ditebak dari jarak rata-rata dan bisa meleset dari lagu. | Jalankan `analyze_audio.py` lagi dengan `--length` sepanjang video. |
| Kartu pertama baru muncul sesudah awal video | Ketukan pertama dari `analyze_audio.py` jarang tepat di 0 detik | Lihat detik pertama di daftar `beats` pada `beats.json`. Sampai detik itu, layar hanya berisi latar. |
| Di tema `full`, close-up memakai latar blur dan tidak memenuhi layar | Kotak orangnya hampir seluas gambar, jadi gambar diperkecil supaya orangnya utuh | Isi `focus` di slot itu dengan kotak wajah. |
| Tulisan di video terbaca terbalik | Video menyimpan metadata cermin | Skrip membaliknya lagi otomatis dan memberi tanda `(cermin dibalik)` di log. Periksa ulang tulisannya di lembar pratinjau. |
| `PERINGATAN kredit bergulir lebih cepat ...` | Terlalu banyak baris kredit untuk rentang `from` sampai `to` | Panjangkan rentangnya atau kurangi baris kredit. |
| Render gagal dengan "Could not extract frame from compositor" | Terlalu banyak proses render sekaligus | Pakai `--concurrency=6`. Skrip `npm run render` di template sudah memakainya. |

## Menjalankan test

Test membuat foto dan video sintetis sendiri dengan ffmpeg, jadi tidak butuh footage asli, model, atau internet. Tanpa ffmpeg, test yang membutuhkannya dilewati.

```shell
uv run pytest framework/agentic/skills/photo_dump -q
```
