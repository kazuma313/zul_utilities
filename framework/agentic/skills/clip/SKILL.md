---
name: clip
description: Gaya edit video "Clip" (recap akhir tahun ala kredit film), yaitu intro tahun yang bergulir (2026 → 2027) di atas wide shot, beat drop ke montase cepat berisi klip 0,4 detik dengan hard cut, kredit putih rata kanan yang bergulir pelan di atas gradien gelap, lalu satu klip sunset yang ditahan dan fade ke hitam. Pakai skill ini setiap kali pengguna menyebut "Clip", "gaya Clip", meminta video recap/rekap tahun, video tahun baru, "goodbye 2026 welcome 2027", "recap moments", montase kenangan dengan kredit bergulir, end credits sinematik, atau ingin membuat ulang template CapCut sejenis, termasuk bila mereka hanya memberi footage dan lagu lalu meminta "buatkan video seperti ini". Skill ini memuat spesifikasi terukur (timing, tipografi, kurva animasi) dan template Remotion siap render.
---

# Clip: recap akhir tahun ala kredit film

Gaya ini dipelajari dari rekaman layar CapCut yang memutar sebuah template recap akhir tahun.
Konsepnya: **satu tahun diperlakukan seperti film**. Video dibuka dengan judul besar (tahun
berganti), lalu diikuti potongan hidup yang cepat sementara kredit akhir bergulir tenang di
sampingnya, dan ditutup dengan satu kalimat bahwa ceritanya berlanjut sebelum fade ke hitam.

Daya tariknya datang dari **kontras dua tempo**: gambar berganti setiap 0,4 detik, sementara
teks bergulir lambat dan konstan. Jaga kontras ini dalam setiap adaptasi.

Bukti mentah (stempel waktu frasa dan ketukan, tabel frame demi frame, angka pengukuran, daftar
50 klip) ada di `references/analysis.md`. Baca file itu jika butuh angka yang tidak tercantum di
sini. Video referensi dan lirik lagunya tidak ikut repository.

**Kebutuhan:** ffmpeg dan ffprobe di PATH, Node.js 18+ untuk Remotion, dan `uv` untuk analisis
musik (librosa dan faster-whisper; model Whisper sekitar 1,6 GB diunduh saat pertama dipakai).
ffmpeg dan ffprobe dicari hanya di folder PATH yang absolut, jadi `ffmpeg.exe` di folder kerja
tidak pernah dijalankan.
Remotion tidak berlisensi MIT: perorangan dan perusahaan sampai 3 orang boleh memakainya gratis,
perusahaan yang lebih besar butuh company license. Sebutkan ini kepada pengguna sebelum render
untuk keperluan organisasi.

Dari Python atau agent LangChain, `clip_skill.py` memberi `salin_template`, `pratinjau_rencana`,
dan `siapkan_footage` (serta tool `pratinjau_clip_tool` dan `siapkan_footage_clip_tool`).
Lembar pratinjau harus berakhiran `.jpg`, dan lembar itu serta folder proyek harus berada di
dalam `CLIP_ROOT` (bawaannya folder kerja), jadi path dari model tidak bisa menulis di luar
folder itu. Lembar pratinjau juga tidak pernah menimpa footage yang dipakai plan. `crop_x` dan
`crop_y` di `plan.json` harus angka 0 sampai 1, sedangkan `start` dan `music_start` angka 0 atau
lebih. Nilai lain ditolak sebelum masuk ke filter ffmpeg. `music` harus file audio atau video,
karena file itu disalin apa adanya ke `public/music/` proyek.

## Struktur waktu (30 fps, versi referensi 29,5 dtk)

```
f0 ─────── f154 ──────────────────────────── f754 ───── f818 ─── f857 ── f885
 INTRO      DROP  MONTASE 50 × 12 frame        OUTRO      FADE     HITAM
 hero +     ▲     hard cut, kredit bergulir    sunset     linear
 roll tahun │     di kanan atas gradien        ditahan
            └ motion blur 2 frame
```

| Bagian | Frame | Isi |
|---|---|---|
| Intro | 0–153 (5,13 dtk) | Satu wide shot tenang + roll tahun |
| Drop | 154 | Cut ke montase, motion blur horizontal 2 frame |
| Montase | 154 + 12·k | N klip × 12 frame, hard cut |
| Kredit | drop+7 → fade+6 | Bergulir linear dari tepi bawah sampai keluar di atas |
| Outro | montageEnd → +64 | Satu klip horizon/sunset ditahan |
| Fade | +39 frame | Linear ke hitam, musik ikut turun |
| Ekor | +28 frame | Hitam |

Durasi total = `introFrames + N·clipFrames + 131`.

## 1. Penempatan animasi terhadap naskah/lirik

Video ini tidak punya voice-over. "Naskahnya" adalah lirik lagu dan teks kredit.

- **Intro menutupi satu frasa lirik penuh ditambah frasa jawabannya.** Roll tahun berjalan
  sepanjang frasa pertama (0–4,2 dtk). Label GOODBYE→WELCOME berganti di jeda antarbaris.
  Tahun baru diam ±1 dtk agar terbaca sebelum drop.
- **Drop (cut ke montase) dikunci tepat di awal frasa berikutnya**, yang jatuh pada sebuah
  ketukan (referensi: 5,13 dtk = ketukan 5,11 = kata pertama baris kedua). Ini satu-satunya
  potongan yang harus presisi ke musik.
- **Montase memakai grid tetap**, bukan per ketukan: 12 frame pada ±100 BPM berarti 3 potongan
  per 2 ketukan. Hasilnya denyut yang terasa lebih cepat dari lagu tanpa terlihat "dipaksa
  sinkron". Jangan menyesuaikan setiap potongan ke ketukan.
- **Montase diapit baris lirik yang sama**: mulai di awal baris kunci lagu dan berhenti saat baris
  itu berulang. Baris terakhir mendapat satu klip panjang (outro).
- **Fade ke hitam membentang di kata terakhir lagu.** Baris kredit terakhir hilang tepat saat
  fade dimulai.
- Teks kredit tidak disinkronkan ke lirik. Panjang teks menentukan kecepatan gulir.

Cara menerapkan pada lagu lain: jalankan `scripts/analyze_audio.py --words`, pilih awal frasa
yang jatuh di ketukan pada rentang 4–7 dtk sebagai `introFrames`, lalu pilih jumlah klip
sehingga akhir montase jatuh di awal frasa penutup.

## 2. Desain dan elemen penyusun

Panggung 16:9 (1920×1080). Untuk TikTok/Reels 9:16, panggung ini diletterbox di tengah dengan
bar hitam (persis seperti pratinjau di referensi). Komposisi `ClipVertical` di template sudah
melakukannya.

**Intro**, semua teks putih tanpa shadow, rata kiri pada satu garis di ±26%W:
- Label kecil: `365/365 GOODBYE` → `365/365 WELCOME`. Poppins SemiBold, huruf besar, tinggi
  kapital 4,3%H, puncak di 25%H.
- Tahun: Oswald Bold (sans condensed tebal). Glyph angka 35,0–69,3%H (tinggi 34,3%H), lebar ±46%W.
  Hanya karakter yang berbeda yang bergulir ("202" diam).
- Subjudul: `A NEW BEGINNING`. Gaya sama dengan label, puncak di 73,7%H.
- Latar: wide shot cerah dan tenang dengan ruang langit kosong di atas (pantai, horizon).
  Subjek kecil di bagian bawah.

**Montase + kredit:**
- Footage 16:9 penuh, sinematik, dengan grading seragam (golden hour, teal-oranye). Isinya
  siluet atau orang dari belakang yang menatap lanskap, aerial, momen bersama teman, dan
  perjalanan.
- Gradien hitam dari kiri ke kanan, transparan di 44%W sampai ±72% di tepi kanan, aktif sejak
  drop. Inilah yang membuat kredit terbaca tanpa shadow.
- Kolom kredit rata kanan, tepi kanan di 96,1%W. Poppins 26 px (pada 1080p) dengan jarak baris
  41 px (3,77%H). Judul HURUF BESAR Bold, isi Title Case SemiBold. Antarblok diberi satu baris
  kosong, dan antarbagian dipisah garis putih 5,3%W × 3 px.
- Isi kredit meniru kredit film dengan isi metaforis, bukan nama orang ("A FILM BY / Twelve
  Months", "DIRECTED BY / Every Unplanned Detour"). Setelah itu bagian-bagian puitis (cerita
  tahun itu, daftar momen, orang-orang, tempat-tempat, pelajaran, adegan terakhir), lalu
  "THE END" dan satu kalimat bahwa ceritanya berlanjut. Isi bawaan di
  `assets/template/src/clip/credits.ts` adalah teks asli dengan struktur dan panjang (156 baris)
  yang sama dengan referensi.

**Outro:** satu klip matahari terbenam di laut atau horizon kosong, dengan kredit terakhir lewat
di atasnya.

## 3. Logika animasi

| Animasi | Durasi | Kurva | Kesan yang dituju |
|---|---|---|---|
| Teks intro masuk | 0 (muncul di f2) | — | Tegas, seperti judul film |
| Roll digit | 125 frame dari f0 | **ease-out sine** | Odometer yang pelan melambat, tanpa overshoot/bounce |
| Digit lama keluar | naik + feather atas lembut + opasitas 1→0 di f45–f100 | linear | Memudar ke atas, tidak terpotong tajam |
| Digit baru masuk | naik dari bawah subjudul, feather bawah | ikut roll | Muncul dari bawah, berhenti tepat di baseline |
| Ganti label | 0 (f89, ±72% roll) | hard swap | Tidak mencuri perhatian dari angka |
| Diam | ±30 frame | — | Ruang bernapas sebelum drop |
| Masuk montase | 2 frame motion blur horizontal | blur 70→0 px | Hentakan whip saat drop |
| Potongan montase | 12 frame per klip | hard cut | Cepat, berdenyut, "setahun dalam 20 detik" |
| Gulir kredit | dari drop+7 sampai fade+6 | **linear** | Tenang seperti end credits bioskop |
| Fade akhir | 39 frame | linear | Menutup dengan lembut |

Detail roll:
- Pitch antar digit = 1,28 × tinggi glyph, sehingga kedua digit terlihat bersamaan di tengah
  gerakan dengan celah ±0,28 glyph.
- Jendela mask dimulai 0,44 glyph di atas puncak angka, dengan feather atas 0,32 glyph.
- Di bawah, mask berakhir 0,31 glyph di bawah baseline, dengan feather bawah 0,15 glyph.

Kecepatan kredit referensi adalah 0,31 tinggi frame per detik (11 px/frame pada 1080p). Template
menghitung kecepatan dari panjang teks dan akan memberi peringatan bila keluar dari rentang
0,22–0,42. Jika itu terjadi, tambah/kurangi baris kredit atau ubah jumlah klip.

## Alur kerja membuat video Clip

1. **Kumpulkan bahan.** Siapkan 1 klip hero (wide shot tenang, ≥5,6 dtk), N klip montase
   (referensi 50; tiap klip cukup ≥0,6 dtk), 1 klip outro (horizon/sunset, ≥4,4 dtk), dan lagu.
   Tanyakan juga tahun lama/baru, teks label, dan apakah kredit perlu dipersonalisasi (nama
   orang, tempat, momen). Jika pengguna hanya punya sedikit klip, kurangi N; durasi akan
   menyesuaikan.
2. **Analisis musik.** Gunakan perintah berikut:
   ```bash
   uv run --no-project --python 3.11 --with librosa --with faster-whisper \
     python -I framework/agentic/skills/clip/scripts/analyze_audio.py lagu.mp3 --start <detik-mulai> --words --json beats.json
   ```
   `drop_candidates[0]` adalah ketukan di awal baris lirik yang memberi waktu roll selesai.
   Pakai `frame`-nya sebagai `introFrames` setelah memeriksa liriknya masuk akal. Pada lagu
   referensi, hasilnya frame 153 (aslinya 154). Geser `musicStartSec` jika baris yang tepat
   belum jatuh di jendela 4,6–7,5 dtk. Pertahankan `clipFrames` 12 kecuali
   tempo sangat berbeda (lihat `clip_frames_options`).
3. **Urutkan footage.** Klip pertama sesudah drop sebaiknya potret emosional (wajah/rambut
   tertiup angin). Lanjutkan dengan lanskap luas, lalu bergantian antara orang-dari-belakang,
   aerial, dan momen sosial. Hindari dua klip berwarna atau berkomposisi sama berurutan. Klip
   terakhir menampilkan figur kecil di horizon, lalu outro horizon kosong. Footage gelap di sisi
   kanan aman untuk kredit; hindari footage dengan subjek penting di sepertiga kanan.
4. **Buat proyek dari template**, di folder di luar repository Zul. Footage, lagu, dan hasil
   render berisi orang sungguhan dan musik berhak cipta, jadi jangan di-commit.
   ```bash
   cp -r framework/agentic/skills/clip/assets/template ./nama-proyek && cd nama-proyek && npm install
   uv run --no-project --python 3.11 python -I framework/agentic/skills/clip/scripts/prepare_footage.py \
     --project . --hero raw/hero.mp4 --outro raw/sunset.mp4 --clips raw/montage/ \
     --music raw/lagu.mp3 --music-start 12.4 --intro-sec 5.13
   ```
   `prepare_footage.py` memotong bagian tengah tiap klip, menormalkan ke 1920×1080/30fps, dan
   menulis `src/clip/footage.json`.

   **Footage vertikal (iPhone/HP) atau momen pilihan:** pakai mode rencana. Mode cepat
   meng-crop di tengah, sehingga wajah dan horizon sering terpotong; pita 16:9 hanya ±32% tinggi
   frame vertikal.
   - Buat contact sheet tiap video (ffmpeg `fps=1/step,scale=-2:300,drawtext=…,tile=12x2`),
     pilih momen, lalu tulis `plan.json` berisi `src`, `start`, `crop_y`, dan `note` per klip.
     Format lengkap ada di docstring script.
   - Jalankan `--plan plan.json --preview crops.jpg`, periksa lembar preview, dan perbaiki
     `crop_y` yang memotong wajah. Biasanya perlu 1–2 putaran.
   - Setelah lembar preview bersih, jalankan tanpa `--preview`.
   - Untuk footage dari beberapa kamera (HP, GoPro, kamera, kiriman chat), pakai
     `"grade": "unified"`. Setiap momen diukur dari bagian yang dipakai, lalu white balance,
     titik hitam-putih, eksposur, dan saturasinya digeser sebagian ke satu target. Klip malam
     dikoreksi lebih lemah supaya tetap terasa malam. Sesudah itu semua momen diberi satu look
     matte: hijau ke olive, cyan ke teal, hitam terangkat, highlight krem. `"cinematic"` hanya
     memberi satu filter yang sama ke semua momen, jadi beda warna antarkamera tetap terlihat.
   - Ukur hasilnya dengan `prepare_footage.py --spread <proyek>/public/footage`. Angkanya
     simpangan baku kecerahan, hangat-dingin, hijau-magenta, dan saturasi antar-klip; makin
     kecil makin seragam. Bandingkan dengan hasil grade lain bila ragu.
   - Video yang display matrix-nya memuat cermin, sering pada rekaman ulang video HP, dibalik
     lagi otomatis, dan baris log-nya diberi tanda `(cermin dibalik)`. Pemutar biasa hanya
     membaca sudut putarnya, sedangkan ffmpeg menjalankan cerminnya juga. Tetap periksa
     tulisan di lembar pratinjau.
   - Satu video panjang boleh menyumbang beberapa momen. Foto (.jpg) boleh dipakai sebagai
     klip diam.
5. **Isi teks** di `src/Root.tsx` (`defaultProps`): tahun, label, `introFrames`,
   `clipFrames`. Untuk kredit, panggil `defaultCredits(tahun)` atau tulis array sendiri dengan
   format `""` = baris kosong, `"---"` = pemisah, HURUF BESAR = judul.
6. **Verifikasi sebelum render penuh.** Render still di frame kunci dan periksa:
   ```bash
   npx remotion still ClipLandscape out/a.png --frame=45    # dua digit terlihat bersamaan
   npx remotion still ClipLandscape out/b.png --frame=130   # tahun baru diam, label WELCOME
   npx remotion still ClipLandscape out/c.png --frame=155   # blur masuk montase
   ```
   Pastikan kredit tidak menutupi subjek. Jika tahun atau label mengenai objek penting di hero,
   pilih hero lain daripada menggeser layout.
7. **Render.** Pakai `npx remotion render ClipLandscape out/clip.mp4` (16:9) atau
   `npm run render:vertical` (9:16 letterbox). Render setengah skala (`--scale=0.5`) untuk
   pratinjau cepat; 30 dtk pada skala 0,5 butuh ±1 menit. Tambahkan `--concurrency=6`.
   Pada 1080p dengan 50 klip, concurrency default (semua inti CPU) bisa membuat compositor
   gagal ("Could not extract frame from compositor"). Itu bukan masalah disk, meskipun pesannya
   menyebut disk. Render 1080p dengan concurrency 6 butuh ±2 menit.

Jika font diganti, kalibrasi ulang metrik di `src/clip/fonts.ts` dengan `scripts/measure_intro.py`.
Docstring script itu berisi rumus koreksinya. Tanpa kalibrasi, tahun akan meleset dari posisi
dan ukuran yang diukur.

## Adaptasi

- **Bukan tahun**: roll bekerja untuk string apa pun dengan awalan sama, misalnya "29"→"30"
  (ulang tahun) atau "S1"→"S2". Hanya bagian yang berbeda yang bergulir. Label dan subjudul
  bebas, asalkan tetap singkat dan berhuruf besar.
- **Lebih pendek/panjang**: ubah jumlah klip, bukan `clipFrames`. Untuk video 15 dtk, pakai
  ±22 klip; kurangi teks kredit hingga kecepatan tetap di sekitar 0,31 H/dtk.
- **Bahasa Indonesia**: terjemahkan kredit dengan nada yang sama (metaforis, puitis, singkat
  per baris). Contoh: "DISUTRADARAI OLEH / Momen yang Tak Pernah Direncanakan". Tetap tanpa
  wrap; pecah kalimat panjang menjadi beberapa baris.
- **Tanpa Remotion (CapCut/Premiere)**: terapkan angka yang sama.
  - Teks tahun dipisah menjadi dua layer (awalan diam dan digit yang bergulir).
  - Digit dianimasikan dengan keyframe posisi Y selama 4,17 dtk dengan ease-out, di dalam
    mask persegi ber-feather.
  - Klip 0,4 dtk, dengan efek "blur" 2 frame hanya di klip pertama.
  - Teks kredit dibuat sebagai satu layer panjang dengan keyframe posisi linear, dari bawah
    layar sampai keluar di atas.
  - Tambahkan gradien hitam di kanan dan fade out 1,3 dtk di akhir.

## Kesalahan yang membuat hasil terasa "bukan Clip"

- Roll yang bouncy/spring atau terlalu cepat (<2 dtk). Aslinya lambat dan elegan.
- Teks intro yang di-fade-in atau diketik. Aslinya muncul seketika.
- Transisi di setiap potongan montase (zoom, slide, glitch). Aslinya hard cut, dengan blur
  hanya sekali di drop.
- Kredit yang ber-easing, berhenti-berhenti, atau diberi shadow/kotak. Aslinya linear dan
  bersih, terbaca karena gradien.
- Footage dengan grading campur aduk atau klip vertikal yang di-crop kasar.
- Drop yang tidak jatuh di awal frasa. Penonton langsung merasakannya.
