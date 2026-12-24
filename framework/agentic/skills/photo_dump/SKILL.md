---
name: photo-dump
description: Gaya edit video "photo dump" untuk recap vertikal 9:16 (Instagram Story, Reels, TikTok), yaitu foto dan klip HP yang jatuh satu per satu sebagai kartu tepat di ketukan atau setengah ketukan lagu, judul yang muncul huruf demi huruf, setiap file di folder footage dipakai tepat satu kali, dan area nama akun serta kotak balasan Instagram Story tetap kosong. Ada tiga tema, yaitu story (kartu berbingkai putih bertumpuk di atas kertas dengan label bulan dan tanggal ala kamera film), full (setiap momen memenuhi layar dan crop-nya menjaga orang tetap terlihat), dan credits (kartu besar di kiri dengan kredit bergulir di kolom kanan). Pakai skill ini setiap kali pengguna menyebut "photo dump", recap foto setahun atau sebulan, foto yang jatuh mengikuti beat, kartu foto bertumpuk, video Story dari kumpulan foto dan video HP, atau memberi satu folder foto dan video beserta lagu lalu meminta "buatkan video seperti ini". Skill ini memuat skrip rencana dan proxy (ffmpeg), deteksi orang opsional (RF-DETR), lembar pratinjau, dan template Remotion siap render.
---

# Photo Dump: foto dan klip yang jatuh di ketukan lagu

Photo dump adalah kumpulan foto dari satu periode yang diunggah sekaligus. Video ini menyusunnya
mengikuti lagu: setiap momen muncul tepat di ketukan atau setengah ketukan, sehingga gambar terasa
jatuh mengikuti musik. Tiga hal menjaga gayanya: ritme yang terkunci ke ketukan, setiap file
dipakai tepat satu kali, dan teks yang muncul tegas tanpa efek.

`scripts/build_dump.py` menghitung semua posisi dan waktu, lalu menulisnya ke `src/dump/plan.json`.
Template Remotion hanya menggambar isi plan itu, jadi aturan area aman, framing, dan tumpukan kartu
diuji di Python tanpa Node.js.

**Kebutuhan:**

- ffmpeg dan ffprobe di PATH, Python 3.10+, Node.js 18+ untuk Remotion, dan `uv`. ffmpeg dan
  ffprobe dicari hanya di folder PATH yang absolut, jadi `ffmpeg.exe` di folder kerja tidak
  pernah dijalankan.
- Skill `clip` di folder sebelahnya. `build_dump.py` memakai `prepare_footage.py` milik clip untuk
  grade warna, pembalik video cermin, dan penyalin lagu. Ketukan lagu diambil dengan
  `analyze_audio.py` milik clip.
- Opsional: extra `detection` Zul (RF-DETR) untuk `scripts/detect_people.py`.
- Remotion tidak berlisensi MIT: perorangan dan perusahaan sampai 3 orang boleh memakainya gratis,
  perusahaan yang lebih besar butuh company license. Sebutkan ini kepada pengguna sebelum render
  untuk keperluan organisasi.

Dari Python atau agent LangChain, `photo_dump_skill.py` memberi `salin_template`,
`pratinjau_dump`, dan `siapkan_dump` (serta tool `pratinjau_dump_tool` dan `siapkan_dump_tool`).
Lembar pratinjau harus berakhiran `.jpg` dan berada di luar folder footage. Lembar itu dan folder
proyek harus berada di dalam `PHOTO_DUMP_ROOT` (bawaannya folder kerja), jadi path dari model tidak
bisa menulis di luar folder itu.

## Tiga tema (1080×1920, 30 fps)

| Tema | Isi | Cocok untuk |
|---|---|---|
| `story` | Kartu berbingkai putih 18 px di atas kertas hangat, miring 0,8–2,9° bergantian kiri dan kanan. Kartu lama tetap di meja sampai dua kartu berikutnya jatuh, paling lama 54 frame lebih dari gilirannya, dan selalu hilang di beat `resets` berikutnya. Label bulan atau caption di bawah kartu. | Recap kronologis per bulan |
| `full` | Setiap momen memenuhi layar di atas latar hitam. Crop dipilih supaya orang tetap terlihat. Bila orangnya tidak muat, gambar diperkecil dan sisanya diisi latar blur dari gambar yang sama. Foto yang tampil 14 frame atau lebih membesar pelan sampai 1,045 kali, berpusat di orang. | Lagu cepat, footage yang kuat |
| `credits` | Satu kartu besar rata kiri di atas latar gelap, kredit bergulir di kolom kanan mulai x=800. Kartu diperkecil sampai tepi kanan orang berhenti di x=775. | Penutup tahun, ucapan terima kasih |

Tema story dan credits bisa memberi tanggal ala kamera film di sudut kartu (`date_stamp`), dari
EXIF foto atau creation time video. Di tema credits tanggalnya pindah ke kiri bawah, karena sisi
kanan kartu bisa berada di bawah kolom kredit.

## Area aman Instagram Story

270 px teratas (nama akun dan bar progres) dan 230 px terbawah (kotak balasan) tertutup antarmuka
Instagram. Kartu story dan credits, label, dan judul tidak pernah masuk area itu, dan
`build_dump.py` menolak judul yang masuk ke sana. Di tema full, pusat orang diletakkan di tengah
area aman (y=980). Kredit boleh melewatinya karena terus bergulir.

## Waktu dalam ketukan

Semua waktu di `dump.json` ditulis dalam ketukan lagu, bukan detik:

- `at` adalah ketukan saat momen muncul; `0.5` berarti setengah ketukan. `beats` adalah lama
  gilirannya, bawaan 1.
- Ketukan diubah ke frame lewat `beats.json` hasil `analyze_audio.py` skill clip. Ketukan pecahan
  diinterpolasi di antara dua ketukan. Untuk lagu dengan tempo tetap, `"bpm": 120` bisa
  menggantikan `beats`.
- `analyze_audio.py` hanya membaca 35 detik lagu bila `--length` tidak diisi. Isi `--length`
  sepanjang video. `build_dump.py` memberi peringatan bila `end` lewat ketukan terakhir, karena
  ketukan sesudahnya hanya ditebak dari jarak rata-rata.
- Ketukan pertama jarang tepat di 0 dtk. Sebelum kartu pertama jatuh, layar hanya berisi latar.

Pedoman ritme:

- Satu momen per ketukan untuk sebagian besar video, dan setengah ketukan untuk bagian yang ramai,
  misalnya chorus. Hindari setengah ketukan sepanjang video karena penonton tidak sempat melihat
  apa pun.
- Momen yang perlu dibaca, misalnya wajah dekat, tulisan, atau foto bersama, diberi 2 ketukan
  atau lebih.
- Di beat drop, pakai momen terkuat dan beri `flash`.
- Bersihkan meja story (`resets`) di pergantian bagian lagu.

## Setiap file dipakai tepat satu kali

Setiap foto dan video yang langsung berada di folder `dump.json` harus muncul di tepat satu slot.
`build_dump.py` menolak rencana yang melewatkan file atau memakainya dua kali, dan menyebut nama
file serta nomor slot-nya. File lagu di folder yang sama tidak dihitung. Foto `.heic` dilaporkan
sebagai foto yang belum diubah ke JPG; ubah dengan utility `heic_ke_jpg`
(`framework/agentic/utilities/heic_ke_jpg`), lalu pindahkan file HEIC-nya keluar folder. File yang
memang tidak dipakai diberi awalan nama yang didaftarkan di `ignore`, misalnya
`"ignore": ["cadangan-"]`.

## Framing: orang tetap terlihat

- `scripts/detect_people.py` menjalankan RF-DETR keypoint lewat `zul.computer_vision.detection`
  dan menulis `people.json`: kotak orang untuk setiap foto, dan dua kali per detik untuk video.
  Video bercermin dibalik dulu, sama seperti proxy-nya.
- `build_dump.py` memakai kotak dengan skor 0,5 atau lebih dan mengabaikan orang yang tingginya
  kurang dari 0,3 kali orang tertinggi (orang lewat di belakang). Untuk video, hanya kotak di detik
  yang dipakai.
- `focus` di slot (`[x0, y0, x1, y1]`, pecahan 0 sampai 1) menggantikan hasil deteksi. Pakai ini
  untuk close-up: kotak orangnya hampir seluas gambar, sehingga tema full memperkecil gambar dan
  memakai latar blur. Fokus di wajah memberi layar penuh.
- Tanpa data orang, fokusnya separuh tengah gambar.
- Lembar pratinjau menggambar kotak hijau (orang yang dijaga), putih (bagian yang terlihat di tema
  full), dan merah (bagian kartu yang tertutup kolom kredit).

## Format dump.json

Path di `dump.json` relatif terhadap file itu. Contoh lengkap ada di docstring
`scripts/build_dump.py`.

| Kunci | Isi | Bawaan |
|---|---|---|
| `theme` | `story`, `full`, atau `credits` | `story` |
| `grade` | `none`, `cinematic`, atau `unified` (dari skill clip) | `none` |
| `end` | ketukan saat video selesai | wajib |
| `beats` atau `bpm` | path `beats.json`, atau tempo tetap sampai 400 | salah satu wajib |
| `music`, `music_start` | file lagu (audio atau video, karena disalin apa adanya ke `public/music`) dan detik lagu yang menjadi frame 0; samakan dengan `--start` di `analyze_audio.py` | tanpa lagu, 0 |
| `people` | path `people.json` hasil `detect_people.py` | tanpa data orang |
| `resets` | ketukan saat meja story dibersihkan | `[]` |
| `date_stamp` | tanggal ala kamera film di kartu (story dan credits) | `false` |
| `ignore` | awalan nama file yang tidak ikut aturan satu kali | `[]` |
| `slots` | daftar momen, minimal satu | wajib |
| `titles` | daftar judul | `[]` |
| `credits` | `{"lines": [...], "from": ketukan, "to": ketukan}`, hanya tema credits | tanpa kredit |

Kunci setiap slot:

| Kunci | Isi | Tema |
|---|---|---|
| `src` | nama file di folder `dump.json` | semua |
| `at` | ketukan saat momen muncul, wajib | semua |
| `beats` | lama giliran dalam ketukan, lebih dari 0 | semua |
| `in`, `speed` | detik mulai dan kecepatan video (lebih dari 0 sampai 4) | video saja |
| `focus` | `[x0, y0, x1, y1]` pecahan 0 sampai 1 | semua |
| `flash` | kilat putih saat momen muncul | semua |
| `label` | teks di bawah kartu, misalnya nama bulan | story |
| `date` | `YYYY-MM-DD`, mengganti tanggal dari EXIF; butuh `date_stamp` | story, credits |
| `shrink_at` | ketukan saat kartu mengecil dan turun, memberi ruang judul | story, credits |
| `center` | kartu di tengah tanpa diperkecil, untuk kartu penutup | credits |

Kunci setiap judul:

| Kunci | Isi |
|---|---|
| `text` | teks judul, wajib |
| `at`, `every`, `end` | ketukan mulai, jarak antarlangkah (bawaan 0,5), dan ketukan selesai (wajib) |
| `style` | `big` (Oswald Bold 360 px) atau `wide` (Poppins Medium 64 px dengan jarak huruf lebar) |
| `color` | `rose`, `sky`, `lime`, `orchid`, atau `plain`; versi gelap di atas kertas story, versi terang di tema lain |
| `size`, `y` | ukuran huruf (paling besar 600) dan tengah teks sebagai pecahan tinggi layar (bawaan 0,5) |
| `steps` | urutan mask sendiri, misalnya `["1000", "1001", "all"]`; `1` huruf terlihat, `0` huruf transparan di tempatnya |

Baris kredit: `""` baris kosong, `"---"` garis pendek, `"*teks"` baris samar, HURUF BESAR judul
kecil berjarak lebar, selain itu nama. `build_dump.py` memberi peringatan bila kredit bergulir
lebih cepat dari 0,45 tinggi layar per detik.

## Logika animasi

| Animasi | Durasi | Kurva | Kesan yang dituju |
|---|---|---|---|
| Kartu jatuh (story, credits) | 6 frame, opasitas 0→1 dalam 3 frame | ease-out cubic; skala 1,12→1, miring +4° ke sudutnya | Kartu dilempar ke meja |
| Momen masuk (full) | 4 frame | ease-out cubic; skala 0,88→1 | Hentakan singkat |
| Zoom pelan (full, foto 14 frame atau lebih) | selama tampil | linear 1→1,045 | Foto tetap hidup |
| Kartu penutup mengecil (`shrink_at`) | 8 frame | ease-out cubic; turun 300 px, skala ×0,66 | Memberi ruang judul di atas |
| Judul muncul | satu langkah per `every` ketukan | tanpa fade | Seperti dicap |
| Judul hilang | 6 frame terakhir | linear | |
| Label bulan | berganti bersama kartu | tanpa animasi | Tidak mencuri perhatian |
| Kilat (`flash`) | 5 frame | linear 0,8→0 | Menandai drop |
| Kredit | dari `from` sampai `to` | linear | Tenang seperti end credits |
| Bayangan kredit | 10 frame sebelum dan sesudah kredit | linear | |
| Lagu | 14 frame terakhir | linear ke 0 | |

Setiap huruf judul sudah berada di posisi akhirnya sejak langkah pertama. Huruf yang belum muncul
hanya transparan, jadi judul tidak bergeser saat hurufnya bertambah.

## Alur kerja membuat video photo dump

1. **Kumpulkan bahan.** Satu folder berisi hanya foto dan video yang akan dipakai, ditambah lagunya.
   Tanyakan tema, teks judul, label bulan (story), isi kredit (credits), dan apakah tanggal perlu
   tampil.
2. **Ketukan lagu.** Jalankan dari root repository Zul. `--start` adalah detik lagu yang menjadi
   frame 0 video, dan `--length` panjang video dalam detik:
   ```bash
   uv run --no-project --python 3.11 --with librosa python -I framework/agentic/skills/clip/scripts/analyze_audio.py FOLDER/lagu.mp3 --start 12 --length 60 --json FOLDER/beats.json
   ```
3. **Orang di gambar (opsional).** Pertama kali dipakai, bobot RF-DETR diunduh ke cache:
   ```bash
   uv run --extra detection python framework/agentic/skills/photo_dump/scripts/detect_people.py FOLDER --out FOLDER/people.json
   ```
4. **Buat proyek dari template** di luar repository Zul. Footage, lagu, dan hasil render berisi
   orang sungguhan dan musik berhak cipta, jadi jangan di-commit.
   ```bash
   cp -r framework/agentic/skills/photo_dump/assets/template ../recap-foto
   npm install --prefix ../recap-foto
   ```
5. **Tulis `dump.json`** di folder footage. Urutkan momen menurut waktu (tanggal EXIF membantu),
   lalu tentukan `at` dan `beats` dengan pedoman ritme di atas. `end` adalah ketukan saat video
   selesai.
6. **Periksa lembar pratinjau** sebelum encoding, dan perbaiki `focus`, `in`, atau urutan yang
   salah. Biasanya butuh satu atau dua putaran. Simpan lembarnya di folder proyek, bukan di folder
   footage:
   ```bash
   uv run --no-project python -I framework/agentic/skills/photo_dump/scripts/build_dump.py --plan FOLDER/dump.json --preview ../recap-foto/lembar.jpg
   ```
7. **Buat proxy dan plan:**
   ```bash
   uv run --no-project python -I framework/agentic/skills/photo_dump/scripts/build_dump.py --plan FOLDER/dump.json --project ../recap-foto
   ```
   Skrip menulis proxy di `public/footage` (sisi panjang paling besar 1920 px, 30 fps, frame
   terakhir video ditahan selama kartunya masih terlihat), menyalin lagu ke `public/music`, dan
   menulis `src/dump/plan.json`. Proxy diberi nama dari isi pengaturannya, jadi build ulang
   melewati proxy yang tidak berubah. Video bercermin dibalik lagi otomatis dan baris log-nya diberi
   tanda `(cermin dibalik)`.
8. **Periksa still, lalu render** dari folder proyek:
   ```bash
   npx remotion still PhotoDump out/a.png --frame=30
   npm run render
   ```
   `npm run render` memakai `--concurrency=6` dan menulis `out/dump.mp4`. Periksa still di kartu
   pertama, di beat drop, dan di judul penutup.

## Tanpa Remotion

Di CapCut atau Premiere, terapkan angka yang sama:

- Kanvas 1080×1920. Biarkan 270 px atas dan 230 px bawah kosong dari kartu dan judul.
- Story: kartu maksimal 960×1200 berpusat di y=930, bingkai putih 18 px, miring bergantian.
  Label 40 px di y=1600.
- Setiap kartu masuk dengan keyframe skala 112%→100% dan rotasi +4° dalam 6 frame, di ketukan.
- Judul dibuat satu layer per langkah, setiap layer menambah satu huruf, tanpa animasi masuk.

## Kesalahan yang membuat hasil terasa bukan photo dump

- Kartu jatuh di detik bulat, tidak di ketukan.
- Semua momen setengah ketukan, sehingga tidak ada yang sempat dilihat.
- Transisi tambahan di antara kartu (slide, zoom, glitch). Gaya ini hanya memakai jatuhnya kartu
  dan kilat sesekali.
- Judul di-fade-in atau diketik dengan kursor. Di gaya ini huruf langsung muncul, satu per langkah.
- Judul atau kartu di area nama akun atau kotak balasan Instagram Story.
- Foto yang sama muncul dua kali, atau ada foto di folder yang tidak pernah muncul.
- Kepala terpotong di tema full, atau orang tertutup kredit di tema credits.
