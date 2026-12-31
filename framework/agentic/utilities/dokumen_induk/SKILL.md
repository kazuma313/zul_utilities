---
name: dokumen-induk
description: Membuat dokumen induk (system handbook) sebuah sistem sebagai halaman HTML bernomor bergaya deck presentasi yang selalu dibaca dengan urutan sama - judul, satu kalimat tujuan, ringkasan, jalur baca bernomor, lalu isi. index.html mendaftar semua halaman, laporan HTML dan PDF dari folder laporan, gambar dan video, dan istilah, dan semuanya bisa dicari. Setiap halaman mencatat commit kode yang dijelaskannya; build memberi tanda pada halaman yang kodenya sudah berubah dan menyimpan versi lama di archive/. Halaman bisa memuat gambar alur yang titiknya bergerak mengikuti lalu lintas yang diukur, simulasi kapasitas yang menunjukkan tahap yang macet serta input dan output terbesar, dan gambar topologi yang menunjukkan berapa salinan setiap komponen berjalan. Pakai setiap kali pengguna meminta dokumen induk, handbook sistem, dokumentasi arsitektur, atau "dokumen yang menjelaskan cara sistem ini bekerja", juga bila pengguna meminta daftar semua laporan yang bisa dicari atau glossary untuk pemula. Model hanya mengisi handbook.json; skrip memeriksa isinya dengan pesan perbaikan, lalu menyusun halamannya. Hanya library standar Python; cek commit dan arsip butuh git.
---

# Dokumen induk sistem

Kamu tidak menulis HTML. Kamu mengisi `handbook.json`, lalu `scripts/build_handbook.py` memeriksa isinya dan menyusun halaman-halamannya dengan format yang selalu sama. Tidak ada model AI di dalam skrip ini.

Dokumen induk berisi beberapa halaman bernomor tentang satu sistem, satu `index.html` sebagai pintu masuk, satu `glossary.html` untuk pemula, dan satu halaman untuk setiap gambar dan video. Label halaman berbahasa Inggris ("In short", "Read in this order"). Isi halaman ditulis dalam bahasa pembacanya, dan `lang` mencatat bahasa itu.

## Aturan format

Aturan ini berasal dari permintaan pengguna sendiri. Ikuti semuanya setiap kali membuat atau memperbarui dokumen induk.

1. **Satu pintu masuk.** `index.html` mendaftar semua halaman sesuai urutan baca, semua laporan HTML dan PDF dari folder `library`, gambar dan video, dan istilah. Kotak pencarian mencari judul, topik, dan isi laporan.
2. **Urutan halaman selalu sama**: judul, satu kalimat tujuan (`lead`), ringkasan 2 sampai 5 kalimat (`summary`), jalur baca bernomor, lalu isi. Tanggal, cakupan, sumber, dan commit dilipat di bawah jalur baca. Taruh detail teknis di bagian terakhir halaman.
3. **Dokumentasi menjelaskan kode terbaru.** Baca kodenya dulu, lalu catat repo dan commit yang kamu baca di `describes`. Build memberi tanda pada halaman yang kodenya berubah sejak commit itu. Setelah memperbarui halaman, ganti `describes.commit`.
4. **Versi lama tidak hilang.** Jika isi halaman yang sudah di-commit berubah, build menyalin versi lama ke `archive/` dan mencantumkannya di lampiran halaman, bersama dokumen dan gambar lama di `references`.
5. **Daftar bacaan hanya HTML dan PDF.** Laporan tim ada di folder `library.team`, di dalam folder `handbook.json`. Laporan pribadi masuk `library.local` dan hanya muncul di `index-local.html`. Tambahkan `index-local.html` ke `.gitignore`.
6. **Satu glossary untuk pemula.** Setiap istilah punya arti dengan kata sehari-hari (`meaning`), perbandingan sehari-hari (`comparison`), dan contoh di sistem ini (`example`). Catat istilah di halaman yang memakainya. Tambahkan istilah baru di pekerjaan yang sama dengan halamannya.
7. **Tabel dibuat sederhana.** Satu pertanyaan per tabel, paling banyak 4 kolom, dan satu jenis angka per kolom dengan satuan yang sama. Judul tabel menyebut data yang dipakai. Isi sel pendek, dan detailnya ditulis sebagai kalimat di bawah tabel.
8. **Setiap angka ditulis dengan satuannya**, juga di sel tabel: `"380 ms"`, `"3 pods"`, `"2,000 messages"`. Skor 0 sampai 1 ditulis sebagai persen. Kolom nomor urut diberi judul `#`.
9. **Angka dari sistem yang berjalan dibaca ulang** sebelum disebut sebagai angka saat ini. Catat nama sumbernya dan waktu membacanya di `live`. Di dashboard, pilih satu instance (misalnya satu pod) dan sebut instance itu.
10. **Setiap gambar dan video punya halaman.** Daftarkan di `media` dengan kegunaannya (`purpose`), apa yang terlihat (`visible`), dan kapan dipakai (`used_when`). Build membuat satu halaman HTML untuk setiap gambar dan video.
11. **Gambar alur mengikuti lalu lintas yang diukur.** Blok `flow` memakai angka `rate` dari alat ukur, dengan satuan (`unit`) dan sumbernya (`source`). Panah yang lebih ramai digambar lebih tebal dan titiknya lebih rapat. Jangan menebak angka; bila belum diukur, tulis alurnya sebagai `steps`.
12. **Alur disertai simulasi kapasitas.** Blok `simulator` menghitung tahap yang macet, input terbesar tanpa ada yang menunggu, dan output terbesar. Nilai awal setiap input adalah angka yang diukur atau dibaca dari file deploy, dan `source` menyebut asalnya.
13. **Sistem dengan banyak komponen diberi gambar topologi.** Blok `topology` mendaftar apa yang berjalan per lapisan dan berapa salinannya. Sebut asal daftar itu di `source`, misalnya file deploy dan tanggal membacanya.
14. **Kalimat pendek dan langsung.** Satu ide per kalimat, di bawah 30 kata, tanpa em dash.
15. **Jangan menulis password, token, kunci API, alamat server pribadi, atau nama orang** di halaman mana pun.

## Tampilan halaman

Tampilan halamannya bergaya deck presentasi, sama dengan laporan_html, dan isinya tidak berubah karena tampilan ini:

- Setiap halaman bernomor dibuka dengan sampul gelap berisi nomor halaman dan `group`, judul, `lead`, dan chip. Chip berisi tanggal, jumlah bagian, dan jumlah istilah bila halaman itu punya istilah. Kartu Contents di sampul menaut ke setiap bagian, lampiran, dan riwayat perubahan.
- Sampul `index.html` berisi `title`, `about`, dan chip berisi tanggal, jumlah halaman dan laporan, serta jumlah gambar, video, dan istilah yang ada. Kartu Contents-nya menaut ke setiap daftar di halaman itu. `glossary.html` dan halaman setiap gambar dan video juga punya sampul.
- Di mode terang, isi halaman berada di latar lavender muda, dengan ringkasan, tabel, gambar, alur, topologi, dan simulasi di kartu putih.
- Saat dicetak, latarnya putih, kartunya diberi garis tepi tipis, dan sampul mengisi halaman pertama. Navigasi atas, tombol halaman sebelumnya dan berikutnya, serta kotak pencarian tidak ikut tercetak.
- Di mode gelap hanya sampulnya yang bergaya deck.

## Langkah

1. Baca kode yang akan kamu jelaskan, lalu catat hash commit-nya, misalnya dengan `git -C ../app rev-parse --short HEAD`. Untuk gambar alur, baca juga angka lalu lintas dari dashboard atau log, lalu catat sumber dan waktunya.
2. Buat folder dokumen induk, misalnya `docs/handbook/`. Salin `contoh/handbook.json` ke folder itu, lalu isi. Contoh itu menjelaskan sistem fiktif Tanam Kota.
3. Periksa isinya. Perbaiki semua baris `GAGAL` dan baca baris `PERINGATAN`:

    ```
    python scripts/build_handbook.py PATH/handbook.json --periksa
    ```

4. Bangun halamannya. Halaman ditulis di folder `handbook.json`; pakai `-o FOLDER` untuk folder lain:

    ```
    python scripts/build_handbook.py PATH/handbook.json
    ```

5. Commit `handbook.json` bersama halaman HTML-nya. Arsip versi lama dibuat dari halaman yang sudah di-commit, jadi build berikutnya menyimpan versi ini bila isinya berubah.
6. Jawab di chat: path `index.html` di kalimat pertama, halaman yang berubah, lalu peringatan yang masih ada.

Path `scripts/` di atas relatif terhadap folder utility ini, `framework/agentic/utilities/dokumen_induk/` di checkout repository Zul. Jika kamu bekerja di proyek lain dan tidak menemukan checkout itu, tanyakan lokasinya kepada pengguna.

## Isi handbook.json

| Isian | Wajib | Isi |
|---|---|---|
| `title` | ya | Judul dokumen induk. |
| `as_of` | ya | Tanggal isi dokumen induk, `YYYY-MM-DD`. |
| `about` | tidak | Satu sampai tiga kalimat di bagian atas `index.html`. |
| `lang` | tidak | Bahasa isi halaman untuk atribut `lang`. Bawaannya `en`. |
| `repos` | tidak | Repository yang dijelaskan: `{"app": {"path": "../app", "branch": "main"}}`. `path` relatif terhadap folder `handbook.json`; `branch` bawaannya `main`. |
| `pages` | ya | Halaman bernomor, sesuai urutan baca. |
| `media` | tidak | Gambar dan video. |
| `library` | tidak | Folder laporan: `{"team": ["reports"], "local": ["../catatan-saya"]}`. |
| `glossary` | disarankan | Istilah untuk pemula. |

Isian setiap halaman di `pages`:

| Isian | Wajib | Isi |
|---|---|---|
| `slug` | ya | Nama file halaman: huruf kecil, angka, dan `-`, misalnya `booking-flow`. Nama `index`, `index-local`, `glossary`, `media`, dan `archive` sudah dipakai. |
| `title` | ya | Judul halaman. |
| `lead` | ya | Satu kalimat tujuan halaman. |
| `summary` | ya | 2 sampai 5 kalimat ringkasan. |
| `group` | tidak | Nama grup di `index.html`, misalnya `"Start here"`. Halaman satu grup harus berurutan. |
| `scope` | tidak | Yang dibahas halaman ini dan yang tidak. |
| `as_of` | tidak | Tanggal halaman ini. Bawaannya `as_of` dokumen induk. |
| `sources` | tidak | File atau dokumen yang kamu baca, misalnya ``["`api/README.md`"]``. |
| `describes` | disarankan bila ada `repos` | `{"repo": "app", "commit": "4f2a9c1", "paths": ["api/bookings"]}`, atau daftar objek seperti itu. `paths` membatasi commit yang dihitung. |
| `sections` | ya | Bagian bernomor: `[{"title": "...", "blocks": [blok, ...]}]`. |
| `references` | tidak | Dokumen dan gambar lama untuk lampiran: `{"title": "...", "file": "reports/x/report.html"}`, `{"title": "...", "media": "plot-map"}`, atau `{"title": "...", "url": "https://..."}`. Boleh ditambah `date` dan `note`. |
| `history` | disarankan | `[{"date": "2026-12-20", "change": "First version."}]`, ditampilkan dari yang terbaru. |

Setiap blok di `blocks` berisi tepat satu kunci:

| Blok | Bentuk |
|---|---|
| `p` | ``{"p": "Teks. **tebal**, `kode`, dan [tautan](on-call.html#s-1) boleh."}`` |
| `list` | `{"list": ["kalimat", "kalimat"]}` |
| `steps` | `{"steps": ["langkah pertama", "langkah kedua"]}`, ditampilkan bernomor. |
| `note` | ``{"note": "**Source:** the booking code in `api/bookings/create.py`."}`` |
| `warn` | `{"warn": "Do not restart the workers between 08:00 and 11:00 on Saturday."}` |
| `code` | `{"code": "REMINDER_WORKERS=2"}` |
| `table` | `{"table": {"title": "...", "columns": ["Step", "p95"], "rows": [["Save the booking", "25 ms"]]}}`. Tambahkan `"live": {"source": "the Booking API board, pod api-1", "read_at": "2026-12-19 08:30"}` untuk angka dari sistem yang berjalan. Kolom yang isinya angka otomatis rata kanan. |
| `figure` | `{"figure": {"media": "plot-map", "caption": "..."}}`. `media` adalah `slug` dari daftar `media`. |
| `flow` | `{"flow": {"title": "...", "unit": "per minute", "source": "...", "nodes": [...], "edges": [...]}}`. Isiannya dijelaskan di bawah tabel ini. |
| `topology` | `{"topology": {"title": "...", "source": "...", "tiers": [...]}}`. Isiannya dijelaskan di bawah tabel ini. |
| `simulator` | `{"simulator": {"title": "...", "per": "minute", "arrivals": "...", "inputs": [...], "stages": [...]}}`. Isiannya dijelaskan di bawah tabel ini. |

Tautan memakai `[teks](alamat)`. Alamatnya `https://...`, path relatif seperti `reminders.html`, atau anchor. Bagian halaman punya anchor `#s-1`, `#s-2`, dan seterusnya, lampiran punya `#appendix`, dan istilah setiap halaman ada di `glossary.html#g-SLUG`.

Isian setiap item di `media`: `slug`, `file` (png, jpg, jpeg, gif, svg, webp, mp4, atau webm di dalam folder `handbook.json`), `title`, `purpose`, `visible`, `used_when`, dan `date` bila ada. Teks `visible` juga menjadi teks alt gambar.

Isian setiap item di `glossary`: `page` (slug halaman yang memakai istilah itu), `term`, `meaning`, `comparison`, dan `example`.

### Gambar alur

Isian `flow`:

- `title`: judul gambar, misalnya waktu lalu lintas itu diukur.
- `unit`: satuan semua `rate`, paling banyak 20 huruf, misalnya `per minute`.
- `source`: alat ukur, instance, dan waktu angka itu dibaca.
- `nodes`: 2 sampai 12 komponen. Setiap komponen punya `id` (huruf kecil, angka, dan `-`), `label`, `col`, dan `row`. `label` harus muat di 3 baris berisi paling banyak 17 huruf. `col` dan `row` adalah posisi di grid, 0 sampai 5, dan satu sel hanya untuk satu komponen.
- `edges`: panahnya. Setiap panah punya `from` dan `to` (dua `id` yang berbeda), `rate` (angka yang diukur, 0 atau lebih), dan `label` (apa yang lewat, paling banyak 40 huruf). Panah dari A ke B dan dari B ke A digambar berdampingan.

```json
{"flow": {
  "title": "Traffic on Saturday from 08:00 to 08:30",
  "unit": "per minute",
  "source": "the queue board, 2026-12-19 from 08:00 to 08:30",
  "nodes": [
    {"id": "api", "label": "Booking API", "col": 0, "row": 0},
    {"id": "queue", "label": "Reminder queue", "col": 1, "row": 0}
  ],
  "edges": [{"from": "api", "to": "queue", "rate": 180, "label": "confirmation messages"}]
}}
```

Panah yang lebih ramai digambar lebih tebal dan titiknya lebih rapat. Setiap panah diberi nomor, dan daftar bernomor di bawah gambar menyebut asal, tujuan, isi, dan angka setiap panah. Tombol Pause dan Play menghentikan dan menjalankan titiknya. Bila pembaca mengatur sistem operasinya untuk mengurangi gerakan, titiknya diam sampai Play ditekan.

Gambar tampil dengan ukuran aslinya. Bila grid lebih lebar daripada tingginya, build juga membuat versi tegak dengan kolom dan baris yang ditukar, dan versi itu dipakai saat layar terlalu sempit. Bila layar masih lebih sempit, gambar bisa digeser ke samping di dalam bingkainya.

### Gambar topologi

Isian `topology`:

- `title`: judul gambar.
- `source`: asal daftar ini, misalnya file deploy dan tanggal membacanya.
- `tiers`: 1 sampai 8 lapisan, misalnya Web, API, dan Data. Setiap lapisan punya `name` dan `items`, 1 sampai 12 komponen.
- Setiap komponen punya `label`, `count` (jumlah salinan yang berjalan, 1 sampai 9999), dan `note` bila perlu.

Setiap salinan digambar sebagai satu kotak kecil, paling banyak 12 kotak, lalu sisanya ditulis sebagai `+N`.

### Simulasi kapasitas

Isian `simulator`:

- `title`: judul simulasi.
- `per`: satuan waktu semua kapasitas, yaitu `second`, `minute`, `hour`, atau `day`.
- `arrivals`: `id` input yang berisi jumlah yang datang per satuan waktu itu.
- `inputs`: 1 sampai 8 input. Setiap input punya `id` (huruf kecil, angka, dan `_`, diawali huruf), `label`, `unit`, `value`, `min`, `max`, `source`, dan `step` bila perlu. `value` adalah nilai awal, dan `source` menyebut asalnya. Pembaca hanya bisa memilih angka di antara `min` dan `max`.
- `stages`: 1 sampai 8 tahap, sesuai urutan alur. Setiap tahap punya `label`, `unit` (yang ditangani tahap ini, misalnya `messages`), `capacity`, dan `overflow`. `factor` dan `queue` boleh ditambahkan.

`capacity` adalah rumus jumlah yang bisa ditangani tahap itu per satuan waktu, misalnya `workers * 60 / send_s`. Rumus boleh memakai angka, `id` input, `+ - * /`, kurung, `min(a, b)`, dan `max(a, b)`, tetapi tidak boleh memakai input `arrivals`. `factor` adalah jumlah yang masuk ke tahap ini untuk setiap satu yang sampai, misalnya `2` bila setiap booking membuat dua pesan. Bawaannya 1. `queue` adalah tempat menunggu di depan tahap itu, dalam `unit` tahap. `overflow` menjelaskan apa yang terjadi pada yang tidak tertangani, dan ditampilkan setelah kalimat tentang antrean.

```json
{"simulator": {
  "title": "Where messages wait on Saturday morning",
  "per": "minute",
  "arrivals": "bookings",
  "inputs": [
    {"id": "bookings", "label": "Bookings", "unit": "bookings per minute", "value": 180, "min": 0, "max": 2000, "step": 10, "source": "the Booking API board, 2026-12-19 from 08:00 to 08:30"},
    {"id": "workers", "label": "Reminder workers", "unit": "workers", "value": 2, "min": 1, "max": 40, "step": 1, "source": "deploy/production.yaml, read on 2026-12-19"},
    {"id": "send_s", "label": "Time to send one message", "unit": "s", "value": 10, "min": 0.5, "max": 30, "step": 0.5, "source": "the queue board, 2026-12-19"}
  ],
  "stages": [
    {"label": "Reminder workers", "unit": "messages", "capacity": "workers * 60 / send_s", "queue": 10000, "overflow": "Then new messages are dropped."}
  ]
}}
```

Setiap tahap menangani sebanyak yang ia mampu. Sisanya menunggu di depan tahap itu, dan tahap berikutnya hanya menerima yang sudah ditangani. Kalimat di atas simulasi menyebut tahap yang macet, input terbesar tanpa ada yang menunggu beserta tahap yang membatasinya, dan output terbesar. Setiap tahap punya kartu berisi jumlah yang diterima, kapasitas, dan bebannya, dan tahap yang macet diberi tanda Jam. Tombol Reset mengembalikan nilai awal. Tanpa JavaScript, halaman tetap menunjukkan hasil untuk nilai awal.

Build menghitung setiap rumus di nilai awal dan di setiap kombinasi `min` dan `max` input. Hasil `capacity` harus lebih dari 0, dan hasil `factor` serta `queue` harus 0 atau lebih.

## Batas yang diperiksa

| Hal | Batas | Jika dilanggar |
|---|---|---|
| `slug` halaman dan media | huruf kecil, angka, dan `-`; tidak dipakai dua kali | GAGAL |
| `lead` | satu kalimat | peringatan |
| `summary` | 2 sampai 5 kalimat | peringatan |
| Panjang kalimat di semua teks | 30 kata | peringatan |
| Em dash di teks mana pun | tidak boleh | peringatan |
| Alamat tautan | `http://`, `https://`, path relatif, atau anchor; yang lain ditampilkan sebagai teks | peringatan |
| Judul tabel | wajib ada | peringatan |
| Kolom tabel | 4 | peringatan |
| Sel tabel yang hanya berisi angka | tulis satuannya; kolom berjudul `#` atau `No` tidak diperiksa | peringatan |
| Satuan dalam satu kolom tabel | satu jenis, misalnya `ms` saja | peringatan |
| `live` | `source` dan `read_at` berbentuk `YYYY-MM-DD HH:MM` | GAGAL |
| File media dan `references[].file` | di dalam folder `handbook.json`; media berupa gambar atau video, references berupa HTML atau PDF | GAGAL |
| Folder `library.team` | di dalam folder `handbook.json` | GAGAL |
| `index-local.html` tidak ada di `.gitignore` | | peringatan |
| `describes` kosong padahal `repos` diisi | | peringatan |
| Kode berubah sejak commit di `describes` | | peringatan, dan tanda di halaman |
| `history` kosong | | peringatan |
| Halaman satu grup tidak berurutan | | peringatan |
| Istilah tanpa `comparison` atau `example`, atau tidak muncul di halamannya | | peringatan |
| File HTML di folder hasil yang bukan buatan skrip ini | tidak ditimpa | GAGAL |
| `flow.unit` dan `flow.source` | wajib ada; `unit` paling banyak 20 huruf | GAGAL |
| `flow.nodes` | 2 sampai 12 komponen; `id` tidak dipakai dua kali; satu komponen per sel grid; `label` muat di 3 baris berisi 17 huruf | GAGAL |
| `flow.edges` | `from` dan `to` adalah dua `id` yang ada; satu panah per arah; `rate` angka 0 atau lebih | GAGAL |
| `topology.source` | wajib ada | peringatan |
| `topology.tiers` | 1 sampai 8 lapisan, 1 sampai 12 komponen per lapisan, `count` bilangan bulat 1 sampai 9999 | GAGAL |
| `simulator.per` dan `simulator.arrivals` | `per` adalah `second`, `minute`, `hour`, atau `day`; `arrivals` adalah `id` input dengan `min` 0 atau lebih | GAGAL |
| `simulator.inputs` | 1 sampai 8 input; `id` tidak dipakai dua kali; `min` lebih kecil dari `max` dan `value` di antaranya; `source` wajib ada | GAGAL |
| `simulator.stages` | 1 sampai 8 tahap; rumus paling banyak 120 huruf dan hanya memakai `id` input selain `arrivals`; `overflow` paling banyak 200 huruf | GAGAL |
| Hasil rumus di nilai awal dan setiap kombinasi `min` dan `max` | `capacity` lebih dari 0; `factor` dan `queue` 0 atau lebih | GAGAL |

Dengan `--strict`, peringatan juga menggagalkan build. Pakai `--strict` di CI.

## Commit dan arsip

Build menghitung commit baru dengan `git rev-list --count COMMIT..CABANG -- PATHS` di repo yang disebut `describes`. `CABANG` adalah `branch` repo itu di `repos`, bawaannya `main`. Halaman dengan commit baru mendapat tanda "This page may be out of date." di bagian atas. Bila ada halaman yang mengisi `describes`, tabel "How current each page is" di `index.html` mendaftar keadaan setiap halaman. Dengan `--fetch`, build menjalankan `git fetch origin CABANG` dulu, lalu membandingkan dengan `origin/CABANG`. Setiap panggilan git berjalan tanpa hook, fsmonitor, verifikasi tanda tangan, dan transport `ext::`. Jika config lokal repo menyetel program yang bisa ikut jalan saat fetch (`core.sshCommand`, `core.gitProxy`, `core.askpass`, `core.alternateRefsCommand`, `credential.helper`, `remote.*.uploadpack`, `remote.*.receivepack`, atau `protocol.*`), repo itu tidak di-fetch dan peringatannya menyebut nama kuncinya. Config global pengguna tidak ikut dinilai. Jika folder repo, commit, atau cabangnya tidak ditemukan, halaman ditandai "not checked" beserta alasannya, dan build menulis peringatan.

Setiap halaman menyimpan sidik isinya di `<meta name="handbook-hash">`. Jika sidik versi di `HEAD` berbeda dari versi baru, build menyalin versi `HEAD` ke `archive/SLUG/TANGGAL-SIDIK.html`, mencatatnya di `archive/versions.json`, dan mencantumkannya di lampiran A.1 halaman itu. Salinan arsip diberi tanda bahwa itu versi lama, beserta tautan ke versi terbaru. Build yang diulang sebelum commit tidak menambah arsip.

## Hasil skrip

Setiap baris diawali `PERINGATAN`, `GAGAL`, `LOLOS`, atau `OK` diikuti path file. Kode keluar 0 berarti berhasil, 1 berarti isinya perlu diperbaiki, dan 2 berarti `handbook.json` tidak bisa dibaca.

## Dari Python atau agent

```python
from utilities.dokumen_induk.dokumen_induk_skill import (
    buat_dokumen_induk,
    periksa_dokumen_induk,
)

print(periksa_dokumen_induk("docs/handbook/handbook.json"))  # LOLOS atau GAGAL
print(buat_dokumen_induk("docs/handbook/handbook.json"))     # OK dan path setiap file
```

`handbook.json` harus berada di dalam `DOKUMEN_INDUK_ROOT`, bawaannya folder kerja. `periksa_dokumen_induk_tool` dan `buat_dokumen_induk_tool` adalah fungsi yang sama sebagai tool LangChain. Keduanya `None` bila langchain-core tidak ter-install.
