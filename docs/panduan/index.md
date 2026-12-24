# Panduan

Setiap panduan berisi langkah untuk menyelesaikan satu tugas dengan Zul.

## Memulai

| Tugas | Panduan |
|---|---|
| Instalasi perintah `zul` dan library-nya | [Instalasi Zul](instalasi-zul.md) |
| Meminta code assistant memasang Zul, dengan pertanyaan tentang kebutuhanmu lebih dulu | [Memasang Zul lewat code assistant](memasang-zul-dengan-code-assistant.md) |
| Membuat proyek dari template | [Membuat proyek baru](membuat-proyek.md) |
| Mengisi API key, mengganti model, memakai endpoint sendiri | [Mengatur model dan API key](mengatur-llm.md) |
| Menjalankan server untuk pengembangan atau di container | [Menjalankan aplikasi](menjalankan-aplikasi.md) |
| Menyambungkan Cursor, VS Code, Claude Desktop, atau Claude Code ke Zul lewat MCP | [Menghubungkan code assistant](menghubungkan-code-assistant.md) |
| Memakai enam agent Zul dari Zed lewat ACP, dengan model API atau code assistant | [Menjalankan agent Zul di editor](menjalankan-agent-lewat-acp.md) |
| Membagi proyek menjadi backend, frontend, mobile, dan assets dengan bantuan code assistant | [Merapikan struktur proyek](merapikan-struktur-proyek.md) |

## Agent

| Tugas | Panduan |
|---|---|
| Memberi agent kemampuan baru | [Menambah tool](menambah-tool.md) |
| Mengubah peran dan gaya agent | [Mengubah system prompt](mengubah-system-prompt.md) |
| Menyisipkan langkah di graph agent | [Menambah node ke graph](menambah-node.md) |
| Membatasi berapa lama agent boleh bekerja | [Mengatur batas langkah](mengatur-batas-langkah.md) |
| Membuat percakapan bertahan setelah server berhenti | [Menyimpan percakapan di database](menyimpan-percakapan.md) |
| Membuat agent menunggu persetujuan sebelum sebuah aksi | [Mewajibkan persetujuan untuk sebuah tool](mewajibkan-persetujuan.md) |
| Menambah spesialis ke supervisor | [Menambah subagent](menambah-subagent.md) |
| Menyediakan fitur baru lewat REST API | [Menambah endpoint](menambah-endpoint.md) |
| Mencoba agent yang sedang kamu buat | [Mencoba fitur di playground](mencoba-di-playground.md) |
| Menulis test tanpa memanggil LLM asli | [Menguji agent](menguji-agent.md) |

## Utilities

Alat bantu yang kamu panggil langsung dari kode atau terminal: helper dari paket `zul`, dan script di `framework/agentic/utilities/` yang bekerja tanpa model AI.

| Tugas | Panduan |
|---|---|
| Menyimpan dan mencari vektor di Milvus | [Milvus](memakai-milvus.md) |
| Menyimpan dan mencari vektor di Redis | [Redis](memakai-redis.md) |
| Mengubah PDF atau gambar menjadi teks | [OCR](membaca-dokumen-ocr.md) |
| Memanggil LLM dan model embedding dengan konfigurasi tervalidasi | [LLM dan embedding](memanggil-llm-dan-embedding.md) |
| Mengubah Markdown menjadi PDF atau PPTX | [Markdown ke PDF dan PPTX](mengonversi-markdown.md) |
| Membandingkan hasil pengukuran dalam grafik | [Grafik perbandingan](membuat-grafik.md) |
| Menilai retrieval dan jawaban RAG dengan ragas, dan membandingkan beberapa retriever | [Mengevaluasi retrieval dan RAG](mengevaluasi-retrieval.md) |
| Memakai logger, pengukur waktu, dan helper lain | [Helper kecil](memakai-helper.md) |
| Mengambil transcript dan metadata video YouTube, tanpa model AI | [Mengambil transcript YouTube](mengambil-transcript-youtube.md) |
| Mengambil harga token crypto beserta EMA, Stochastic, dan volume, tanpa model AI | [Mengambil snapshot harga crypto](mengambil-snapshot-crypto.md) |
| Menggambar candlestick chart token crypto beserta indikatornya, tanpa model AI | [Membuat candlestick chart crypto](membuat-chart-crypto.md) |
| Mengambil harga historis dan pergerakan harga terkini emas, indeks, saham, dan kurs, serta menghitung pindah aset, tanpa model AI | [Mengambil harga pasar](mengambil-harga-pasar.md) |
| Menyusun laporan teknis sebagai satu file HTML, dengan jawaban di atas dan detail di bawah, tanpa model AI | [Membuat laporan HTML satu file](membuat-laporan-html.md) |
| Menjelaskan cara sebuah sistem bekerja dalam halaman HTML bernomor yang bisa dicari, dengan gambar alur, simulasi kapasitas, dan tanda untuk halaman yang kodenya berubah, tanpa model AI | [Membuat dokumen induk sistem](membuat-dokumen-induk.md) |
| Mengubah foto iPhone HEIC menjadi JPG dengan resolusi, profil warna, dan EXIF yang sama, tanpa model AI | [Mengonversi foto HEIC ke JPG](mengonversi-heic-ke-jpg.md) |

## Skill

Kemampuan yang di dalamnya ada model AI yang bekerja, dengan model lokal lewat Ollama atau model lain. Kodenya ada di `framework/agentic/skills/`.

| Tugas | Panduan |
|---|---|
| Mengubah topik, catatan, atau dokumen menjadi mind map, juga dengan model lokal | [Membuat mind map](membuat-mindmap.md) |
| Membuat silabus dan materi belajar dari topik, PDF, gambar, atau dokumen, dengan model lokal | [Membuat silabus dan materi belajar](membuat-silabus-dan-materi.md) |
| Membuat infografis satu lembar 4:5 untuk menjelaskan produk, dengan model yang hanya mengisi JSON | [Membuat infografis satu lembar](membuat-infografis.md) |
| Membuat video recap akhir tahun gaya kredit film dari footage dan lagu, dengan code assistant yang bisa melihat gambar | [Membuat video recap gaya Clip](membuat-video-clip.md) |
| Membuat video recap vertikal dari foto dan video HP, dengan kartu yang jatuh di ketukan lagu dan code assistant yang bisa melihat gambar | [Membuat video photo dump](membuat-video-photo-dump.md) |
| Memotong dokumen menjadi chunk berkonteks untuk vector database, dengan model lokal | [Menyiapkan dokumen untuk RAG](menyiapkan-dokumen-untuk-rag.md) |

## Computer Vision

Fungsi-fungsi kecil di `zul.computer_vision` untuk video, yang kamu rangkai sendiri sesuai kebutuhan.

| Tugas | Panduan |
|---|---|
| Mendeteksi orang di video dan memberi id yang sama di setiap frame | [Mendeteksi dan melacak orang](mendeteksi-dan-melacak-orang.md) |
| Menulis teks di sudut frame, menggambar kotak, bentuk, kerangka, jejak gerak, dan heatmap | [Menggambar di frame](menggambar-di-frame.md) |
| Menghitung orang yang melintasi garis, dan orang di dalam poligon | [Menghitung dengan garis dan poligon](menghitung-dengan-garis-dan-poligon.md) |
| Mengukur lama setiap orang di zona, atau lama sebuah kondisi benar | [Mengukur durasi per orang](mengukur-durasi.md) |
| Membaca ke mana orang menghadap, dan jarak antar orang dalam meter | [Membaca arah hadap dan jarak](membaca-arah-hadap-dan-jarak.md) |
| Menghitamkan area sebelum deteksi, atau mengaburkan wajah dan badan | [Menghitamkan dan menyamarkan area](menghitamkan-dan-menyamarkan-area.md) |
| Memulai aplikasi analitik CCTV lengkap dari boilerplate, dengan config per kamera, CSV, dan Docker | [Memulai proyek dari boilerplate](memulai-proyek-computer-vision.md) |

## Proyek Zul

| Tugas | Panduan |
|---|---|
| Menerbitkan situs dokumentasi dan menyambungkan playground-nya | [Menerbitkan dokumentasi](menerbitkan-dokumentasi.md) |
| Menambah tulisan bertanggal ke blog, beserta gambar dan file-nya | [Menulis tulisan blog](menulis-blog.md) |
| Mengubah Zul sendiri: kode, test, atau dokumentasi | [Berkontribusi](berkontribusi.md) |
| Mengubah perilaku OpenCV, RF-DETR, atau library lain untuk kebutuhan proyek | [Mengubah perilaku library pihak ketiga](mengubah-perilaku-library.md) |
