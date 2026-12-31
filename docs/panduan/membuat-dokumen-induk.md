# Membuat dokumen induk sistem

Utility `dokumen_induk` menyusun dokumen induk (system handbook) sebuah sistem: beberapa halaman HTML bernomor yang menjelaskan cara sistem itu bekerja. Setiap halaman dibaca dengan urutan yang sama: judul, satu kalimat tujuan, ringkasan, jalur baca bernomor, lalu isi. `index.html` menjadi pintu masuk. Halaman itu mendaftar semua halaman sesuai urutan baca, laporan HTML dan PDF tim, gambar dan video, dan istilah, dan semuanya bisa dicari. `glossary.html` menjelaskan setiap istilah untuk pemula. Tampilannya bergaya deck presentasi, sama dengan [laporan HTML](membuat-laporan-html.md): setiap halaman dibuka dengan sampul gelap berisi judul, chip, dan daftar isi.

Halaman bisa memuat gambar alur yang titiknya bergerak mengikuti lalu lintas yang diukur, simulasi kapasitas yang menunjukkan tahap yang macet, dan gambar topologi yang menunjukkan berapa salinan setiap komponen berjalan. Setiap halaman juga mencatat commit kode yang dijelaskannya. Build memberi tanda pada halaman yang kodenya sudah berubah sejak commit itu, dan menyimpan versi lama halaman di `archive/`.

Utility ini tidak memakai model AI. Code assistant atau kamu sendiri mengisi `handbook.json`, lalu skrip memeriksa isinya dan menyusun halamannya. Label halaman, seperti "In short" dan "Read in this order", berbahasa Inggris. Isi halaman ditulis dalam bahasa pembacanya.

**Sebelum mulai:** Python 3.9 atau lebih baru, dan kamu berada di root repository Zul. Utility ini ada di `framework/agentic/utilities/dokumen_induk/` dan tidak ikut paket yang di-install lewat `pip install zul`. Tidak ada package yang perlu di-install, karena skripnya hanya memakai standard library Python. Pemeriksaan commit dan arsip versi lama butuh git.

## Prompt untuk ditempel

Tempel teks ini ke code assistant setiap kali kamu meminta dokumen induk atau memperbaruinya. Teks ini berisi format dokumen induk dan aturan menulisnya, jadi kamu tidak perlu mengulang aturannya satu per satu.

```text
Buatkan dokumen induk (system handbook) untuk sistem ini dengan format dokumen induk Zul, yaitu utility dokumen_induk di repository Zul (https://github.com/kazuma313/zul_utilities, folder framework/agentic/utilities/dokumen_induk). Baca SKILL.md di folder itu lebih dulu. Jika kamu tidak menemukan checkout Zul di komputer ini, tanyakan lokasinya kepadaku.

Aturan dokumen indukku:
1. Hasilnya halaman HTML bernomor dengan satu pintu masuk, index.html. index.html mendaftar semua halaman sesuai urutan baca, laporan HTML dan PDF tim, gambar dan video, dan istilah, dan semuanya bisa dicari. Sebutkan path index.html di kalimat pertama jawabanmu.
2. Setiap halaman dibaca dengan urutan yang sama: judul, satu kalimat tujuan, ringkasan 2 sampai 5 kalimat, jalur baca bernomor, lalu isi. Detail teknis ada di bagian terakhir halaman.
3. Dokumentasi menjelaskan kode terbaru. Baca kodenya dulu, lalu catat repo dan commit yang kamu baca di describes. Setelah memperbarui halaman, ganti describes.commit. Versi lama halaman disimpan di archive/ dan dicantumkan di lampiran halamannya.
4. Daftar bacaan hanya berisi HTML dan PDF. Laporan tim ada di folder library.team. Laporan pribadi masuk library.local, hanya muncul di index-local.html, dan index-local.html masuk .gitignore.
5. Ada satu glossary untuk pemula. Setiap istilah punya arti dengan kata sehari-hari, perbandingan sehari-hari, dan contoh di sistem ini. Tambahkan istilah baru di pekerjaan yang sama dengan halamannya.
6. Tabel dibuat sederhana: satu pertanyaan per tabel, paling banyak 4 kolom, satu jenis angka per kolom dengan satuan yang sama, dan judul yang menyebut data yang dipakai.
7. Setiap angka ditulis dengan satuannya, juga di sel tabel, misalnya 380 ms, 3 pods, atau 2,000 messages.
8. Angka dari sistem yang berjalan dibaca ulang sebelum disebut sebagai angka saat ini. Catat sumber dan waktu membacanya di live. Di dashboard, pilih satu instance, misalnya satu pod, dan sebut instance itu.
9. Setiap gambar dan video punya halaman yang menyebut kegunaannya, apa yang terlihat, dan kapan dipakai.
10. Alur yang lalu lintasnya sudah diukur digambar dengan blok flow, yang titiknya bergerak mengikuti angka rate dari alat ukur. Jangan menebak angka. Bila belum diukur, tulis alurnya sebagai steps.
11. Alur disertai simulasi kapasitas, yaitu blok simulator yang menunjukkan tahap yang macet, input terbesar tanpa ada yang menunggu, dan output terbesar. Nilai awalnya adalah angka yang diukur atau dibaca dari file deploy, dan asalnya ditulis.
12. Sistem dengan banyak komponen diberi gambar topologi, yaitu blok topology yang mendaftar apa yang berjalan per lapisan dan berapa salinannya, dengan asal daftar itu.
13. Kalimat pendek dan langsung, satu ide per kalimat, di bawah 30 kata, tanpa em dash. Tulis isi halaman dalam bahasa pembacanya dan catat bahasanya di lang.
14. Jangan menulis password, token, kunci API, alamat server pribadi, atau nama orang di halaman mana pun.

Langkah:
1. Baca kode yang akan kamu jelaskan, lalu catat hash commit-nya. Untuk gambar alur dan simulasi, baca juga angka lalu lintas dan kapasitas dari dashboard, log, atau file deploy, lalu catat sumber dan waktunya.
2. Buat folder dokumen induk, misalnya docs/handbook/. Salin contoh/handbook.json dari folder utility itu ke folder tersebut, lalu isi.
3. Jalankan scripts/build_handbook.py dari folder utility itu dengan path handbook.json dan --periksa. Perbaiki semua baris GAGAL dan baca baris PERINGATAN.
4. Jalankan lagi tanpa --periksa untuk menulis halamannya di folder handbook.json.
5. Setelah aku setuju, commit handbook.json bersama halaman HTML-nya. Arsip versi lama dibuat dari halaman yang sudah di-commit.
6. Di akhir jawabanmu, tulis halaman yang berubah, peringatan yang masih ada, dan daftar semua file yang kamu sebut.
```

Jika MCP server Zul sudah tersambung ke code assistant, kamu tidak perlu menempel teksnya. Prompt `buat_dokumen_induk` memberi teks yang sama. Di Claude Code, ketik perintah ini dengan nama sistemmu:

```text
/mcp__zul__buat_dokumen_induk "sistem booking kebun Tanam Kota"
```

## Membuat dokumen induk dari contoh

Langkah ini membangun contoh dokumen induk untuk sistem fiktif Tanam Kota, supaya kamu bisa melihat hasilnya sebelum menulis dokumen induk sendiri.

1. Pindah ke folder utility:

    ```shell
    cd framework/agentic/utilities/dokumen_induk
    ```

2. Periksa contohnya:

    ```shell
    python scripts/build_handbook.py contoh/handbook.json --periksa
    ```

    Hasilnya satu baris `LOLOS`.

3. Bangun halamannya ke folder `hasil`:

    ```shell
    python scripts/build_handbook.py contoh/handbook.json -o hasil
    ```

    Setiap file yang ditulis muncul di satu baris `OK` beserta path dan ukurannya.

4. Buka `hasil/index.html` di browser. Ketik `late` di kotak **Find a document**. Daftarnya menyisakan halaman yang memuat kata itu dan laporan "Reminders were up to 3 hours late on 6 December".

5. Buka halaman "How a plot booking moves through the system". Di simulasi kapasitas, ubah **Reminder workers** dari 2 menjadi 30. Kalimat di atas simulasi berubah dari tahap yang macet menjadi "Nothing waits with these values."

Untuk dokumen indukmu sendiri, buat folder di repository sistemmu, misalnya `docs/handbook/`. Salin `contoh/handbook.json` ke folder itu, isi, lalu jalankan perintah yang sama dengan path file itu tanpa `-o`. Halaman ditulis di sebelah `handbook.json`.

## Tampilan halaman

Setiap halaman dibuka dengan sampul gelap. Sampul halaman bernomor berisi:

- nomor halaman dan `group`, sebagai tulisan kecil di atas judul;
- judul, lalu `lead` di bawahnya;
- chip berisi tanggal, jumlah bagian, dan jumlah istilah bila halaman itu punya istilah;
- kartu Contents yang menaut ke setiap bagian, lampiran, dan riwayat perubahan.

Sampul `index.html` berisi `title`, `about`, dan chip berisi tanggal, jumlah halaman dan laporan, serta jumlah gambar, video, dan istilah yang ada. Kartu Contents-nya menaut ke setiap daftar di halaman itu. `glossary.html` dan halaman setiap gambar dan video juga punya sampul.

Di mode terang, isi halaman berada di latar lavender muda. Ringkasan, tabel, gambar, alur, topologi, dan simulasi berada di kartu putih. Di mode gelap hanya sampulnya yang bergaya deck, dan warna gelap halaman tetap seperti biasa. Saat dicetak, latarnya putih, kartunya diberi garis tepi tipis, dan sampul mengisi halaman pertama. Navigasi atas, tombol halaman sebelumnya dan berikutnya, serta kotak pencarian tidak ikut tercetak.

## Isi handbook.json

Isian di tingkat atas:

| Isian | Wajib | Isi |
|---|---|---|
| `title` | ya | Judul dokumen induk. |
| `as_of` | ya | Tanggal isi dokumen induk, `YYYY-MM-DD`. |
| `about` | tidak | Satu sampai tiga kalimat di bagian atas `index.html`. |
| `lang` | tidak | Bahasa isi halaman untuk atribut `lang`. Bawaannya `en`. |
| `repos` | tidak | Repository yang dijelaskan, misalnya `{"app": {"path": "../app", "branch": "main"}}`. `path` relatif terhadap folder `handbook.json`. |
| `pages` | ya | Halaman bernomor, sesuai urutan baca. |
| `media` | tidak | Gambar dan video. Setiap item mendapat halamannya sendiri. |
| `library` | tidak | Folder laporan: `{"team": ["reports"], "local": ["../catatan-saya"]}`. |
| `glossary` | disarankan | Istilah untuk pemula, masing-masing dengan `meaning`, `comparison`, dan `example`. |

Setiap halaman di `pages` punya `slug` (nama file), `title`, `lead` (satu kalimat tujuan), `summary` (2 sampai 5 kalimat), dan `sections` (bagian bernomor). Isian lain boleh ditambahkan: `group`, `scope`, `as_of`, `sources`, `describes`, `references`, dan `history`. Daftar lengkapnya ada di `SKILL.md` di folder utility.

Setiap bagian berisi daftar blok, dan setiap blok berisi tepat satu kunci:

| Blok | Gunanya |
|---|---|
| `p` | Satu paragraf. `**tebal**`, `` `kode` ``, dan `[tautan](alamat)` boleh dipakai. |
| `list` | Daftar kalimat. |
| `steps` | Langkah bernomor. |
| `note` | Kotak catatan, misalnya untuk asal angka. |
| `warn` | Kotak peringatan. |
| `code` | Kode atau isi file. |
| `table` | `title`, `columns`, dan `rows`. Tambahkan `live` dengan `source` dan `read_at` untuk angka dari sistem yang berjalan. |
| `figure` | Gambar dari daftar `media`, dengan `caption`. |
| `flow` | Gambar alur dengan titik yang bergerak mengikuti lalu lintas yang diukur. |
| `simulator` | Simulasi kapasitas untuk alur yang sama. |
| `topology` | Gambar topologi: apa yang berjalan per lapisan dan berapa salinannya. |

### Gambar alur

Blok `flow` berisi `title`, `unit` (satuan semua angka, misalnya `per minute`), `source` (alat ukur dan waktu membacanya), `nodes`, dan `edges`. Setiap komponen di `nodes` punya `id`, `label`, dan posisi `col` dan `row` di grid 6 kali 6. Setiap panah di `edges` punya `from`, `to`, `rate` (angka yang diukur), dan `label` (apa yang lewat).

Panah yang lebih ramai digambar lebih tebal dan titiknya lebih rapat. Panah tanpa lalu lintas tidak punya titik. Daftar bernomor di bawah gambar menyebut asal, tujuan, isi, dan angka setiap panah, jadi angkanya tetap terbaca tanpa gambar. Tombol **Pause** dan **Play** menghentikan dan menjalankan titiknya.

### Simulasi kapasitas

Blok `simulator` menghitung di mana pekerjaan menunggu. Isiannya:

- `title`: judul simulasi.
- `per`: satuan waktu semua kapasitas, yaitu `second`, `minute`, `hour`, atau `day`.
- `arrivals`: `id` input yang berisi jumlah yang datang per satuan waktu itu.
- `inputs`: 1 sampai 8 angka yang bisa diubah pembaca. Setiap input punya `id`, `label`, `unit`, `value` (nilai awal), `min`, `max`, `source` (asal nilai awal), dan `step` bila perlu.
- `stages`: 1 sampai 8 tahap, sesuai urutan alur. Setiap tahap punya `label`, `unit`, `capacity`, dan `overflow`, lalu `factor` dan `queue` bila perlu.

`capacity` adalah rumus jumlah yang bisa ditangani tahap itu per satuan waktu, misalnya `workers * 60 / send_s`. Rumus boleh memakai angka, `id` input selain `arrivals`, `+ - * /`, kurung, `min(a, b)`, dan `max(a, b)`. `factor` adalah jumlah yang masuk ke tahap ini untuk setiap satu yang sampai, misalnya `2` bila setiap booking membuat dua pesan. `queue` adalah tempat menunggu di depan tahap itu. `overflow` menjelaskan apa yang terjadi pada yang tidak tertangani.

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

Setiap tahap menangani sebanyak yang ia mampu. Sisanya menunggu di depan tahap itu, dan tahap berikutnya hanya menerima yang sudah ditangani. Kalimat di atas simulasi menyebut tahap yang macet, input terbesar tanpa ada yang menunggu beserta tahap yang membatasinya, dan output terbesar. Setiap tahap punya kartu berisi jumlah yang diterima, kapasitas, dan bebannya. Tombol **Reset to the starting values** mengembalikan nilai awal. Tanpa JavaScript, halaman tetap menunjukkan hasil untuk nilai awal.

Build menghitung setiap rumus di nilai awal dan di setiap kombinasi `min` dan `max` input. Hasil `capacity` harus lebih dari 0, dan hasil `factor` serta `queue` harus 0 atau lebih.

### Gambar topologi

Blok `topology` berisi `title`, `source` (asal daftar ini, misalnya file deploy dan tanggal membacanya), dan `tiers`. Setiap lapisan di `tiers` punya `name` dan `items`. Setiap komponen di `items` punya `label`, `count` (jumlah salinan yang berjalan), dan `note` bila perlu. Setiap salinan digambar sebagai satu kotak kecil, paling banyak 12 kotak, lalu sisanya ditulis sebagai `+N`.

## Commit dan arsip

Isi `describes` di setiap halaman dengan repo dan commit yang kamu baca, misalnya `{"repo": "app", "commit": "4f2a9c1", "paths": ["api/bookings"]}`. `repo` adalah nama di `repos`, dan `paths` membatasi commit yang dihitung. Saat build, skrip menghitung commit baru di cabang repo itu sejak commit tersebut:

- Halaman dengan commit baru mendapat tanda "This page may be out of date." di bagian atas.
- Tabel "How current each page is" di `index.html` mendaftar keadaan setiap halaman.
- Dengan `--fetch`, build menjalankan `git fetch` dulu, lalu membandingkan dengan cabang di `origin`. Repo yang config lokalnya menyetel program yang ikut jalan saat fetch, misalnya `core.sshCommand`, tidak di-fetch.
- Jika folder repo, commit, atau cabangnya tidak ditemukan, halaman ditulis "not checked" beserta alasannya.

Jika isi halaman yang sudah di-commit berubah, build menyalin versi lama ke `archive/` dan mencantumkannya di lampiran halaman itu. Arsip dibuat dari versi di `HEAD`, jadi commit `handbook.json` bersama halaman HTML-nya setiap kali kamu memperbaruinya.

Laporan di folder `library.team` muncul di `index.html`. Laporan di folder `library.local` hanya muncul di `index-local.html`, yang dibuat di sebelah `index.html`. Tambahkan baris `index-local.html` ke `.gitignore`, supaya daftar laporan pribadimu tidak ikut ter-commit.

## Pesan pemeriksaan

Setiap baris hasil skrip diawali salah satu kata ini:

| Awalan | Arti |
|---|---|
| `GAGAL` | Isi ini harus diperbaiki. Tidak ada file yang ditulis. |
| `PERINGATAN` | Halaman tetap dibuat, tetapi ada aturan yang dilanggar, misalnya kalimat lebih dari 30 kata, tabel lebih dari 4 kolom, sel tabel berisi angka tanpa satuan, atau halaman yang kodenya berubah. |
| `LOLOS` | Isi lolos pemeriksaan (dengan `--periksa`). |
| `OK` | File berhasil ditulis. |

Dengan `--strict`, peringatan juga menggagalkan build. Pakai `--strict` di CI. Kode keluar skrip adalah 0 jika berhasil, 1 jika isinya perlu diperbaiki, dan 2 jika `handbook.json` tidak bisa dibaca.

## Memanggil dari Python atau agent

Dari root repository, tambahkan `framework/agentic` ke `sys.path`, lalu panggil fungsinya:

```python
import sys

sys.path.insert(0, "framework/agentic")

from utilities.dokumen_induk.dokumen_induk_skill import (
    buat_dokumen_induk,
    periksa_dokumen_induk,
)

print(periksa_dokumen_induk("docs/handbook/handbook.json"))
print(buat_dokumen_induk("docs/handbook/handbook.json"))
```

Contoh ini menganggap `handbook.json` ada di `docs/handbook/` di folder kerja. `periksa_dokumen_induk` mengembalikan baris `GAGAL` dan `PERINGATAN`, lalu `LOLOS` atau `BELUM LOLOS`. `buat_dokumen_induk` menulis halaman di folder `handbook.json` dan mengembalikan baris `OK` untuk setiap file. Kedua fungsi menerima `strict=True`, dan `buat_dokumen_induk` juga menerima `fetch=True`.

Kedua fungsi mengembalikan teks dan tidak melempar exception. `handbook.json` harus berada di dalam folder `DOKUMEN_INDUK_ROOT`, bawaannya folder kerja, jadi path dari model tidak bisa menulis di luar folder itu. Jika `langchain-core` ter-install, `periksa_dokumen_induk_tool` dan `buat_dokumen_induk_tool` adalah fungsi yang sama sebagai tool LangChain.

## Masalah yang sering terjadi

| Masalah | Penyebab | Solusi |
|---|---|---|
| `GAGAL ... bukan buatan build_handbook.py` | Folder hasil sudah berisi file HTML dengan nama yang sama, misalnya `index.html` dari alat lain. Skrip tidak menimpa file yang bukan buatannya. | Pindahkan file itu, atau pakai `-o` untuk folder hasil lain. |
| `PERINGATAN folder hasil tidak berada di repository git` | Halaman ditulis di luar repository git, jadi versi lama tidak bisa diarsipkan. | Simpan dokumen induk di dalam repository git. |
| `GAGAL ... capacity: hasilnya 0 saat workers = 1.` | Rumus kapasitas menghasilkan 0 atau kurang di salah satu kombinasi `min` dan `max` input. Pesannya menyebut nilai input yang dipakai. | Ubah rumusnya, atau naikkan `min` input itu. |
| Halaman bertanda "This page may be out of date." | Ada commit baru di `paths` sejak commit di `describes`. | Baca perubahan kodenya, perbarui halamannya, lalu ganti `describes.commit`. |
| Halaman menulis "not checked, because the repository folder is not on this computer" | `path` di `repos` tidak ditemukan dari folder `handbook.json`. | Perbaiki path relatifnya, atau clone repo itu ke path tersebut. |
| `PERINGATAN ... config lokal repository-nya menyetel program yang bisa ikut jalan saat git fetch, jadi fetch tidak dijalankan: core.sshcommand.` | Config lokal repo (`.git/config`) berisi kunci yang menjalankan program saat fetch. Repo yang disalin dari arsip bisa membawa kunci seperti ini. | Jika kunci itu kamu setel sendiri, jalankan `git pull` di repo itu, lalu build tanpa `--fetch`. Jika bukan, hapus kuncinya dengan `git config --local --unset NAMA_KUNCI`. |
| Halaman tampil gelap, dan hanya sampulnya yang bergaya deck | Perangkat pembaca memakai mode gelap. | Ini disengaja. Latar lavender dan kartu putih hanya dipakai di mode terang. Saat dicetak, halaman selalu memakai warna terang dengan latar putih. |
| Titik di gambar alur tidak bergerak | Perangkat pembaca diatur untuk mengurangi gerakan, jadi titiknya diam sampai **Play** ditekan. | Tekan **Play**. |
| Gambar alur bisa digeser ke samping di ponsel | Gambar diperkecil paling banyak sampai 86% dari ukuran aslinya, supaya teksnya tetap terbaca. | Geser gambar di dalam bingkainya, atau baca daftar bernomor di bawahnya, yang berisi angka yang sama. |

## Halaman terkait

- [MCP server](../referensi/mcp.md) untuk daftar prompt, termasuk `buat_dokumen_induk`.
- [Membuat laporan HTML satu file](membuat-laporan-html.md) untuk laporan yang bisa didaftarkan di `library.team`.
