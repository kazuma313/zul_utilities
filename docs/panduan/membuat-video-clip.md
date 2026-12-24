# Membuat video recap gaya Clip

Skill `clip` membuat video recap akhir tahun yang diedit seperti akhir sebuah film. Videonya dibuka dengan tahun yang bergulir (2026 menjadi 2027) di atas satu wide shot. Saat beat drop, video pindah ke montase cepat berisi klip 0,4 detik dengan hard cut, sementara kredit putih bergulir pelan di sisi kanan. Video ditutup dengan satu klip sunset yang ditahan, lalu fade ke hitam. Panjangnya sekitar 30 detik dengan 50 klip.

Semua timing, ukuran huruf, dan kurva animasinya diukur frame demi frame dari video referensi. Rinciannya ada di `references/analysis.md` di folder skill.

Skill ini bekerja bersama code assistant yang bisa melihat gambar. Assistant memilih momen dari footage-mu, memeriksa crop-nya di lembar pratinjau, lalu skrip memotong footage dan Remotion merender videonya.

**Sebelum mulai:**

- Python 3.10 atau lebih baru dan `uv`.
- ffmpeg dan ffprobe di PATH. Periksa dengan `ffmpeg -version`. File `ffmpeg.exe` yang hanya ada di folder kerja tidak dipakai.
- Node.js 18 atau lebih baru untuk Remotion.
- Kamu berada di root repository Zul. Skill ini ada di `framework/agentic/skills/clip/` dan tidak ikut paket yang di-install lewat `pip install zul`.

> [!WARNING]
> Remotion tidak berlisensi MIT. Perorangan dan perusahaan sampai 3 orang boleh memakainya gratis. Perusahaan yang lebih besar butuh company license dari remotion.pro sebelum merender video untuk keperluan perusahaan.

## Meminta video ke code assistant

Tempel teks ini ke code assistant, lalu ganti path footage dan lagunya:

```text
Buatkan video recap gaya Clip dengan skill clip di repository Zul (framework/agentic/skills/clip). Baca SKILL.md di folder itu lebih dulu.

Footage: D:/footage_2026 (video HP dan beberapa foto)
Lagu: D:/musik/lagu.mp3, mulai dari detik 12
Tahun: 2026 ke 2027

Pilih momen yang cocok, periksa crop-nya di lembar pratinjau sebelum encoding, dan buat proyeknya di luar repository Zul. Render versi 16:9 dan 9:16.
```

Assistant akan menjalankan langkah-langkah di bagian berikutnya dan menunjukkan lembar pratinjau sebelum merender.

## Membuat video langkah demi langkah

1. Cari titik drop dari lagunya. Perintah ini mencari ketukan yang jatuh di awal baris lirik, 4,6 sampai 7,5 detik dari awal video:

    ```shell
    uv run --no-project --python 3.11 --with librosa --with faster-whisper python -I framework/agentic/skills/clip/scripts/analyze_audio.py D:/musik/lagu.mp3 --start 12 --words --json beats.json
    ```

    Pertama kali dijalankan, faster-whisper mengunduh model large-v3-turbo sekitar 1,6 GB. Ambil `frame` dari `drop_candidates[0]` sebagai `introFrames`.

2. Salin template ke folder di luar repository, lalu install dependency-nya:

    ```shell
    cp -r framework/agentic/skills/clip/assets/template ../recap-2026
    cd ../recap-2026
    npm install
    ```

    Di PowerShell, ganti `cp -r` dengan `Copy-Item -Recurse`.

3. Tulis `plan.json` di folder yang berisi footage. Satu entri per momen: file sumber, detik mulai, dan posisi crop:

    ```json title="plan.json"
    {
      "grade": "unified",
      "music": "lagu.mp3", "music_start": 12,
      "hero":  {"src": "pantai.mov", "start": 0, "crop_y": 0.68},
      "outro": {"src": "sunset.mov", "start": 0, "crop_y": 0.58},
      "clips": [
        {"src": "taman.mov", "start": 3.2, "crop_y": 0.45, "note": "tertawa di ayunan"},
        {"src": "bersama.jpg", "crop_y": 0.6}
      ]
    }
    ```

    `crop_y` adalah posisi tengah pita 16:9 sebagai pecahan tinggi sumber: 0 di atas, 1 di bawah. Pada video vertikal, pita 16:9 hanya sekitar 32% tinggi frame, jadi angka ini menentukan apakah wajah atau horizon ikut terlihat. Foto dipakai sebagai klip diam.

    `grade` boleh `none`, `cinematic`, atau `unified`. Pakai `unified` untuk footage dari beberapa kamera: setiap momen dinormalkan lebih dulu (white balance, titik hitam-putih, eksposur, saturasi), lalu semuanya diberi satu look yang sama. `cinematic` hanya memberi satu filter yang sama ke semua momen.

4. Buat lembar pratinjau crop, dan perbaiki `crop_y` yang memotong wajah:

    ```shell
    uv run --no-project python -I framework/agentic/skills/clip/scripts/prepare_footage.py --plan D:/footage_2026/plan.json --preview crops.jpg
    ```

    Biasanya butuh satu atau dua putaran sampai semua kotak bersih.

5. Potong dan normalkan footage ke proyek:

    ```shell
    uv run --no-project python -I framework/agentic/skills/clip/scripts/prepare_footage.py --plan D:/footage_2026/plan.json --project ../recap-2026
    ```

    Skrip menulis `public/footage/*.mp4` (1920x1080, 30 fps) dan `src/clip/footage.json`, lalu mencetak perkiraan durasinya.

    Untuk memeriksa apakah warna antarklip sudah seragam, jalankan perintah berikut:

    ```shell
    uv run --no-project python -I framework/agentic/skills/clip/scripts/prepare_footage.py --spread ../recap-2026/public/footage
    ```

    Hasilnya simpangan baku kecerahan, hangat-dingin, hijau-magenta, dan saturasi antar-klip. Makin kecil angkanya, makin seragam warnanya.

6. Isi tahun, label, `introFrames`, dan kredit di `src/Root.tsx`, lalu render dari folder proyek:

    ```shell
    npm run render
    npm run render:vertical
    ```

    Hasilnya `out/clip.mp4` (16:9) dan `out/clip-vertical.mp4` (9:16 dengan bar hitam). Render 1080p 30 detik butuh sekitar 2 menit.

## Mengganti isi kredit

Kredit ditulis sebagai array teks di `src/clip/credits.ts` atau langsung di `credits` pada `src/Root.tsx`:

- `""` adalah baris kosong.
- `"---"` adalah garis pemisah.
- Baris berhuruf besar menjadi judul.

Kecepatan gulir dihitung dari jumlah baris. Bila kecepatannya keluar dari 0,22 sampai 0,42 tinggi frame per detik, Remotion mencetak peringatan. Tambah atau kurangi baris kredit, atau ubah jumlah klip, sampai peringatannya hilang.

## Masalah yang sering muncul

| Masalah | Penyebab | Solusi |
|---|---|---|
| Render gagal dengan "Could not extract frame from compositor" | Terlalu banyak proses render sekaligus. Pesannya menyebut disk, tetapi disk bukan penyebabnya. | Pakai `--concurrency=6`. Skrip `npm run render` di template sudah memakainya. |
| Wajah terpotong di montase | Footage vertikal di-crop di tengah | Pakai `plan.json` dan periksa lembar pratinjau sebelum encoding. |
| Warna antarklip tidak seragam | Footage dari beberapa kamera. Satu filter yang sama untuk semua klip tidak menghapus beda antarkamera. | Isi `"grade": "unified"` di `plan.json`, lalu bandingkan angka `--spread` sebelum dan sesudahnya. |
| Tulisan di video terbaca terbalik | Video hasil rekaman ulang menyimpan metadata putar + cermin. Pemutar biasa hanya membaca sudut putarnya, sedangkan ffmpeg ikut menjalankan cerminnya. | `prepare_footage.py` membaliknya lagi otomatis dan memberi tanda `(cermin dibalik)` di log. Periksa ulang tulisannya di lembar pratinjau. |
| ffmpeg menolak path di filter | Path Windows `C:...` di dalam argumen filter dibaca sebagai pemisah | Pakai path relatif untuk file di dalam filter. |
| `prepare_footage.py` berhenti dengan pesan seperti "crop_y harus angka 0 sampai 1" | Nilai di `plan.json` bukan angka, atau di luar rentangnya. Skrip menolaknya sebelum menyusun filter ffmpeg. | Tulis `crop_x` dan `crop_y` sebagai angka 0 sampai 1, serta `start` dan `music_start` sebagai angka 0 atau lebih. |
| `prepare_footage.py` berhenti dengan "music harus file audio atau video" | `music` menunjuk file lain, misalnya `.txt`. Lagu disalin apa adanya ke `public/music/`, jadi skrip hanya menerima file audio atau video. | Isi `music` dengan file lagu, misalnya `.mp3`, `.m4a`, `.wav`, atau `.mp4`. |

## Menjalankan test

Test membuat footage sintetis sendiri dengan ffmpeg, jadi tidak butuh video asli, model, atau internet. Tanpa ffmpeg, test yang membutuhkannya dilewati.

```shell
uv run pytest framework/agentic/skills/clip -q
```
