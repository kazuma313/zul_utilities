# Analisis video referensi Clip

Sumber bukti untuk skill Clip. Baca file ini jika butuh angka mentah atau ingin memeriksa ulang
alasan di balik sebuah aturan di SKILL.md.

Video referensinya tidak ikut repository. Lirik lagunya juga tidak ditulis di sini: yang dipakai
untuk gaya ini hanya stempel waktu frasa dan ketukan, jadi setiap frasa disebut dengan nomornya.

## Daftar isi

1. Tentang file referensi
2. Frasa lirik dan ketukan
3. Rincian frame demi frame
4. Penempatan animasi terhadap lirik
5. Desain dan elemen penyusun
6. Logika animasi (pengukuran)
7. Isi footage montase
8. Cara pengukuran (agar bisa diulang)

---

## 1. Tentang file referensi

- 576×1024, 30 fps, 29,53 dtk (886 frame), audio AAC 44,1 kHz.
- Isinya rekaman layar CapCut yang memutar sebuah template recap akhir tahun. Bagian yang diedit
  hanyalah area pratinjau 16:9 di x=21–555, y=195–495 (534×300). Sisanya (tombol Export,
  timeline, watermark) adalah UI dan tidak termasuk gaya.
- Timeline CapCut yang terlihat menunjukkan susunan template: 1 klip latar intro, sekitar 50 klip
  pendek, 1 track teks kredit panjang, 1 track filter sepanjang video, dan 1 track audio.
- Semua angka di bawah memakai koordinat area pratinjau (534×300) atau fraksi dari tinggi (H)
  dan lebar (W) frame 16:9.

## 2. Frasa lirik dan ketukan

Audio berupa lagu (vokal pria, bahasa Inggris, sekitar 100 BPM). Stempel waktu berasal dari
faster-whisper large-v3-turbo dengan `word_timestamps=True`. Frasa 3 dan frasa 10 adalah baris
yang sama (baris kunci yang berulang).

| Frasa | Mulai–selesai (dtk) | Jumlah kata | Catatan |
|---|---|---|---|
| 1 | 0,00–3,12 | 7 | Roll tahun berjalan di sini |
| 2 | 3,61–5,20 | 4 | Tahun baru diam |
| 3 | 5,20–7,84 | 6 | **Baris kunci.** Drop di 5,13 dtk |
| 4 | 8,68–11,76 | 4 | |
| 5 | 11,76–13,66 | 3 | |
| 6 | 13,66–17,36 | 9 | |
| 7 | 17,36–18,78 | 3 | |
| 8 | 18,78–23,64 | 7 | Baris yang sama dengan frasa 1 |
| 9 | 23,64–25,14 | 3 | |
| 10 | 25,14–27,72 | 6 | **Baris kunci berulang.** Outro mulai di 25,17 dtk, fade di kata terakhir |

Tempo (librosa): sekitar 99 BPM, ketukan sekitar 0,60 dtk. Ketukan: 0,09 0,81 1,35 1,93 2,53
3,20 3,88 4,48 **5,11** 5,76 6,36 6,97 7,57 8,17 8,78 9,40 9,98 10,61 … 23,06 23,73.

## 3. Rincian frame demi frame

Nomor frame pada 30 fps (f30 = 1,00 dtk).

| Frame | Dtk | Yang terjadi |
|---|---|---|
| f0–f1 | 0,00 | Hanya klip hero: pantai, pohon kelapa melambai pelan, pasangan berjalan menjauh. Tanpa teks. |
| f2 | 0,07 | **Teks muncul mendadak (hard-in)**: label kecil, tahun lama, dan subjudul. Digit terakhir sudah sedikit bergerak naik (roll dimulai di f0). |
| f6 | 0,20 | Puncak digit baru mulai terlihat di tepi bawah jendela mask, di bawah digit lama. |
| f20–f60 | 0,7–2,0 | Digit lama naik dan memudar lewat feather atas, digit baru naik dari bawah. Keduanya terlihat bersamaan, tertumpuk vertikal di kolom digit terakhir. |
| f89 | 2,97 | **Label berganti mendadak** (GOODBYE menjadi WELCOME), pada sekitar 72% roll. |
| f95–f105 | 3,2–3,5 | Sisa digit lama hilang dari feather atas. |
| f123–f125 | 4,1–4,2 | Digit baru berhenti di baseline. Gerak ease-out sangat halus, tanpa overshoot dan tanpa bounce. |
| f125–f153 | 4,2–5,1 | Tahun baru diam sekitar 1 dtk. |
| **f154** | **5,13** | **DROP**: potong ke montase. Klip 1 masuk dengan motion blur horizontal kuat (f154–f155), tajam di f156. Bersamaan dengan ketukan 5,11 dan kata pertama frasa 3 (5,20). |
| f161 | 5,37 | Baris kredit pertama masuk dari tepi bawah kanan. Gradien gelap kanan aktif sejak drop. |
| f154 + 12k | — | **Hard cut setiap 12 frame (0,40 dtk)**, 50 klip, f154–f753. Tidak ada transisi lain. |
| f755 | 25,17 | Klip penutup (matahari terbenam di laut) dimulai dan ditahan, bersamaan dengan frasa 10 (25,14). |
| f819 | 27,30 | Fade ke hitam mulai (linear). |
| f825 | 27,50 | Baris kredit terakhir keluar dari atas. |
| f858 | 28,60 | Hitam penuh. |
| f858–f885 | 28,6–29,5 | Hitam (ekor 0,9 dtk). |

## 4. Penempatan animasi terhadap lirik

1. **Intro = satu frasa lirik penuh ditambah satu frasa jawaban.** Roll tahun (0–4,2 dtk) berjalan
   di atas frasa 1. Label berganti (2,97 dtk) di jeda antara frasa 1 dan 2. Angka baru diam di
   frasa 2, jadi penonton membaca tahun baru sebelum drop.
2. **Drop tepat di awal frasa berikutnya** (5,13 dtk; kata pertama frasa 3 di 5,20; ketukan 5,11).
   Ini satu-satunya potongan yang dikunci ke musik secara presisi.
3. **Montase memakai grid tetap 12 frame**, tidak mengikuti setiap ketukan. Pada 100 BPM itu
   berarti 3 potongan per 2 ketukan (polyrhythm 3:2): ritme visual terasa lebih cepat dari lagu
   dan setiap potongan ketiga jatuh dekat ketukan. Rata-rata jarak potongan ke ketukan terdekat
   0,2 dtk, artinya memang tidak disinkronkan per ketukan.
4. **Montase diapit oleh baris lirik yang sama**: dimulai di frasa 3 (5,2 dtk) dan berakhir saat
   baris itu berulang di frasa 10 (25,14 dtk). Baris terakhir mendapat satu klip panjang, bukan
   potongan cepat.
5. **Fade ke hitam membentang di kata terakhir** (kata terakhir 26,94–27,72; fade 27,30–28,60).
   Kredit terakhir hilang tepat saat fade dimulai.
6. Kredit adalah "naskah" visual. Teksnya tidak disinkronkan ke lirik. Ia bergulir dengan
   kecepatan konstan dari drop sampai fade, jadi panjang teks menentukan kecepatan.

## 5. Desain dan elemen penyusun

### Intro (frame 16:9)

| Elemen | Font | Ukuran/posisi (fraksi frame) |
|---|---|---|
| Label "365/365 GOODBYE", lalu "365/365 WELCOME" | Poppins Bold, huruf besar, putih | Tinggi kapital sekitar 4,3%H, puncak kapital 24,7%H, kiri 26,0%W, lebar sekitar 34%W |
| Tahun lama, lalu tahun baru | Sans condensed sangat tebal, putih (template memakai Oswald 700) | Glyph 35,0–69,3%H (tinggi 34,3%H), x 26,2–72,1%W (lebar sekitar 46%W) |
| Subjudul "A NEW BEGINNING" | Poppins Bold, huruf besar, putih | Kapital 73,7–77,7%H, kiri 25,7%W |

- Ketiga teks rata kiri pada satu garis (sekitar 26%W), dan blok secara keseluruhan kira-kira di
  tengah frame.
- Tanpa shadow, kotak, atau gradien di intro. Kontras berasal dari langit cerah dan teks putih.
- Latar berupa satu wide shot tenang (pantai, langit biru). Subjek kecil di bawah, ruang langit
  luas di atas untuk teks.

### Montase dan kredit

- **Footage**: 16:9 penuh, sinematik, golden hour atau teal-oranye, banyak siluet atau orang dari
  belakang yang menatap lanskap, aerial, teman merayakan, perjalanan (motor, kereta, landmark),
  laut, gunung. Grading seragam (satu filter sepanjang video).
- **Gradien gelap kanan**: hitam linear dari sekitar 44%W (transparan) ke sekitar 70% opasitas di
  tepi kanan. Luminans rata-rata per kolom (tanpa teks) turun dari 100 di 35%W ke 29 di 95%W.
- **Kolom kredit**: rata kanan, tepi kanan 96,1%W (margin 3,9%W), lebar tumbuh ke kiri sampai
  sekitar 45%W untuk baris terpanjang. Poppins, judul HURUF BESAR Bold, isi Title Case SemiBold,
  ukuran sama (kapital sekitar 1,7%H, sekitar 26 px pada 1080p). Jarak baris 3,77%H (41 px pada
  1080p). Antarblok satu baris kosong. Garis pemisah putih sekitar 5,3%W × 3 px, rata kanan,
  menempati satu baris dengan baris kosong di atas dan bawahnya.
- **Struktur kredit**: pembuka gaya kredit film (A FILM BY, DIRECTED BY, WRITTEN BY, STARRING,
  PRODUCED BY, CINEMATOGRAPHY BY, EDITED BY, MUSIC BY) dengan isi metaforis, bukan nama orang.
  Setelah itu bagian-bagian puitis dipisah garis (cerita tahun itu, daftar momen, orang-orang,
  tempat-tempat, pelajaran, adegan terakhir), ucapan terima kasih dan "A FILM ABOUT", baris
  penutup gaya film, THE END, lalu satu kalimat yang mengatakan ceritanya berlanjut. Totalnya
  sekitar 150 baris. Isi bawaan template adalah teks asli dengan struktur dan panjang yang sama.

## 6. Logika animasi (pengukuran)

| Animasi | Durasi | Kurva | Kesan |
|---|---|---|---|
| Teks intro masuk | 0 frame (muncul di f2) | — | Langsung, percaya diri, seperti judul film |
| Roll digit terakhir | 125 frame (4,17 dtk) dari f0 | ease-out sine | Lambat, sinematik, seperti odometer yang melambat. Tanpa overshoot. |
| Ganti label | 0 frame di f89 | hard swap | Tidak ada animasi; perhatian tetap pada angka |
| Diam di tahun baru | sekitar 30 frame | — | Ruang bernapas sebelum drop |
| Masuk montase | 2 frame motion blur horizontal | blur turun ke nol | Hentakan "whip" saat beat drop |
| Potongan montase | 12 frame per klip, hard cut | — | Cepat dan berdenyut, rasa "satu tahun dalam 20 detik" |
| Gulir kredit | dari drop+7 sampai fade+6 | linear, konstan | Tenang, seperti kredit akhir film. Kontras dengan potongan yang cepat. |
| Klip penutup | 64 frame tahan + 39 frame fade + 28 frame hitam | fade linear | Melambat dan menutup |

Detail roll (koordinat pratinjau, tinggi glyph 103 px):

- Pitch antardigit (puncak digit lama ke puncak digit baru) sekitar 132 px = 1,28 × tinggi glyph.
  Jaraknya sekitar 28 px, jadi kedua digit terlihat bersamaan di tengah gerakan.
- Posisi terukur dibanding ease-out sine (D=132, T=123–125): f2 3,4 (terukur 3,5) · f24 39,8 (39) ·
  f51 80 (76) · f75 108 (104) · f90 120 (116) · f111 130 (129). Kesesuaiannya ±4 px. Ease-out
  quad terlalu cepat di awal (f24 = 46).
- Jendela mask kira-kira dari bawah label sampai baseline subjudul (sekitar 0,33 tinggi glyph di
  atas dan 0,24 di bawah), dengan feather lembut sekitar 17% di tiap ujung. Digit lama tidak
  terpotong tajam; ia memudar. Template memakai nilai yang dikalibrasi ulang terhadap render:
  maskAbove 0,44, featherTop 0,32, maskBelow 0,31, featherBottom 0,15, dan opasitas digit lama
  turun di f45–f100.
- Hanya karakter yang berbeda yang bergulir (tiga digit pertama diam).

Kecepatan kredit: 3,1 px/frame pada tinggi 300 px = 0,31 H/dtk (11,2 px/frame pada 1080p),
konstan dari 5,5 dtk sampai 26,5 dtk (korelasi profil baris, 22 sampel, semuanya 18–19 px per 6
frame). Total isi sekitar 150 baris = sekitar 5,7 H.

Fade: luminans rata-rata 82 → 76 → 62 → 48 → 35 → 23 → 12 → 5 per 6 frame dari 27,2 dtk, linear.

## 7. Isi footage montase (50 klip, berurutan)

1 wanita berambut ikal, kain putih tertiup angin · 2 pria di tepi danau pegunungan · 3 lembah
hijau dan danau · 4 dua orang menatap matahari terbenam di pegunungan · 5 wanita di padang bunga ·
6 wanita di laut dengan sinar menembus awan · 7 kincir angin dan pohon saat senja oranye ·
8 dua orang berjalan di lembah · 9 siluet wanita duduk di batu, langit oranye · 10 dua orang
berbaring di bukit saat sunset · 11 pria melompat dari dermaga · 12 teman bermain di pantai ·
13 penumpang kereta menatap danau · 14 teman wanita mengangkat tangan saat golden hour ·
15 aerial perahu di laut · 16 pria di tebing pantai · 17 dua sahabat berpelukan, sunset ·
18 aerial kapal kargo · 19 wanita memotret pegunungan · 20 siluet di pohon, laut senja ·
21 pesepeda di jalan pedesaan · 22 orang duduk di tebing hijau tropis · 23 menara landmark kota ·
24 dua pesepeda di kota Eropa · 25 pasangan menatap laut dari tebing · 26 pria di pantai saat
senja · 27 siluet pria berjalan · 28 POV motor dengan spion · 29 tangan meraih matahari ·
30 tebing berkabut · 31 orang memegang kamera · 32 pendaki berjaket merah · 33 ayunan di pantai ·
34 pantai tropis · 35 lembah dengan danau · 36 wanita berjalan di pasir · 37 tebing hijau ·
38 wanita merentangkan tangan di laut dengan burung camar · 39 burung camar di tiang ·
40 wanita duduk di atas awan · 41 orang duduk di batu tepi laut · 42 siluet di balik rumput
tinggi · 43 pria di pantai dengan net voli · 44 aerial speedboat · 45 wanita bersandar di mobil,
pegunungan · 46 wanita merentangkan tangan di bukit · 47 siluet berjalan di jalan setapak ·
48 pendaki di puncak bersalju · 49 kanyon merah · 50 orang kecil di pantai saat sunset, lalu
penutup: matahari terbenam di laut, ombak (ditahan).

Pola: mulai dengan potret emosional (klip 1), lanjut lanskap luas, lalu bergantian antara
orang-dari-belakang, aerial, dan momen sosial. Akhiri dengan figur kecil di horizon, lalu
horizon kosong.

## 8. Cara pengukuran (agar bisa diulang)

Cara yang sama bisa dipakai untuk mempelajari gaya edit dari video referensi lain.

```bash
# crop area pratinjau (path relatif: path Windows "C:..." di dalam argumen filter merusak ffmpeg)
ffmpeg -i referensi.mp4 -vf "crop=534:300:21:195" -c:v libx264 -crf 12 -an preview.mp4
# skor perubahan scene per frame (potongan = lonjakan > 0,12)
ffmpeg -i preview.mp4 -vf "select='gte(scene,0)',metadata=print:file=scene.txt" -f null -
# lembar frame (10x8 tile, nomor frame di pojok)
ffmpeg -i preview.mp4 -vf "trim=end_frame=80,scale=200:-1,drawtext=text='f%{frame_num}':fontsize=13:fontcolor=yellow,tile=10x8" -frames:v 1 intro.png
```

Gerak digit, kecepatan kredit, dan gradien diukur dengan OpenCV: profil baris piksel putih
(>200) per kolom, korelasi profil antar-frame untuk kecepatan, dan median luminans per kolom
(tanpa piksel teks) untuk gradien. Ketukan dihitung dengan `librosa.beat.beat_track`, dan
stempel waktu kata dengan faster-whisper (`word_timestamps=True`).
