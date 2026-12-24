# Menjalankan agent Zul di editor

Zul punya enam agent yang bisa kamu pakai dari editor lewat Agent Client Protocol (ACP): `kode`, `dokumen`, `data`, `media`, `belajar`, dan `riset`. Setiap agent hanya membawa tool untuk satu jenis pekerjaan, misalnya agent `data` untuk harga pasar dan crypto. Panduan ini memakai Zed, dan menjelaskan dua cara menjalankan agent: dengan model lewat API, misalnya Ollama, atau dengan code assistant yang bisa ACP.

Daftar agent dan tool-nya ada di [Referensi: Agent ACP](../referensi/acp.md#agent).

**Sebelum mulai:**

- Zed sudah ter-install.
- Untuk engine API, endpoint yang kompatibel dengan OpenAI sudah berjalan, misalnya Ollama di `http://localhost:11434/v1`, dengan model yang bisa memanggil tool.
- Untuk engine code assistant, code assistant yang bisa ACP sudah ter-install dan sudah login. Pilihannya ada di [Memilih code assistant](#memilih-code-assistant).

## Memasang Zul untuk agent

Agent `kode` hanya memakai tool dari paket Zul, jadi Zul cukup di-install sebagai package:

```shell
pip install "zul[acp,llm,mcp] @ git+https://github.com/kazuma313/zul_utilities.git"
```

Lima agent lainnya memakai tool dari skill pool di `framework/agentic/`, dan skill pool tidak ikut package. Untuk kelima agent itu, clone repository Zul, lalu jalankan agent dari checkout itu dengan opsi `--repo` di bagian berikutnya.

Sebelum menyambungkan sebuah agent ke editor, periksa tool-nya. Di folder checkout, jalankan:

```shell
uv run --no-dev --extra acp --extra llm --extra mcp zul acp check data
```

Keluarannya menyebut setiap tool yang siap:

```text
Agent data: 6 dari 6 tool siap.
  ok     math_calculator (other, langsung)
  ok     get_market_price (fetch, langsung)
  ok     get_price_history (fetch, langsung)
  ok     calculate_asset_move (fetch, langsung)
  ok     get_crypto_snapshot (fetch, langsung)
  ok     get_crypto_chart (edit, minta izin)
```

Tool yang gagal dimuat ditulis dengan `GAGAL` dan alasannya, misalnya library yang belum ter-install. Install library itu, lalu jalankan perintahnya lagi. Arti setiap alasan ada di [Keluaran `zul acp check`](../referensi/acp.md#keluaran-zul-acp-check).

## Menjalankan agent dengan model lewat API

Dengan engine API, Zul memanggil model lewat endpoint yang kompatibel dengan OpenAI dan menjalankan tool agent sendiri.

1. Di folder checkout, cetak config untuk agent yang kamu mau:

    ```shell
    uv run --no-dev zul acp config data --repo .
    ```

    Keluarannya:

    ```json
    {
      "agent_servers": {
        "Zul Data": {
          "type": "custom",
          "command": "uv",
          "args": [
            "--directory",
            "/home/kamu/projek/zul_utilities",
            "run",
            "--no-dev",
            "--extra",
            "acp",
            "--extra",
            "llm",
            "--extra",
            "mcp",
            "zul",
            "acp",
            "serve",
            "data"
          ],
          "env": {
            "LLM_BASE_URL": "http://localhost:11434/v1",
            "LLM_MODEL": "NAMA_MODEL",
            "LLM_API_KEY": ""
          }
        }
      }
    }
    ```

    Untuk agent `kode` dari Zul yang ter-install sebagai package, jalankan `zul acp config kode` tanpa `--repo`.

2. Di Zed, jalankan `zed: open settings file` dari Command Palette. Tempel entri `"agent_servers"` ke file itu. Jika file itu sudah berisi `"agent_servers"`, tambahkan hanya entri `"Zul Data"`.

3. Isi nilai di `"env"`:

    - `LLM_BASE_URL`: alamat endpoint. Untuk Ollama di komputer yang sama, biarkan `http://localhost:11434/v1`.
    - `LLM_MODEL`: nama model, misalnya salah satu nama dari `ollama list`.
    - `LLM_API_KEY`: API key endpoint. Ollama tidak memakainya, jadi biarkan kosong.

    Untuk mengatur temperature, tambahkan `LLM_TEMPERATURE`. Tanpa variabel itu, model memakai temperature bawaannya.

4. Buka Agent Panel, klik `+` di kanan atas panel, lalu pilih `Zul Data` untuk memulai thread baru.

5. Kirim pertanyaan, misalnya `Berapa harga emas per gram hari ini?`. Setiap tool yang dipanggil model, misalnya `get_market_price`, tampil di thread beserta hasilnya.

Model kecil sering tidak memanggil tool sama sekali, atau mengisi argumennya dengan salah. Jika agent menjawab tanpa memakai tool, coba model yang lebih besar, atau model yang dilatih untuk memanggil tool.

## Menjalankan agent lewat code assistant

Dengan engine code assistant, percakapan dikerjakan oleh code assistant dengan model dan akunnya sendiri. Zul memberi code assistant itu tool agent lewat MCP server `zul-NAMA`, dan instruksi agent di awal prompt pertama.

1. Pasang code assistant yang bisa ACP. Pilihannya ada di [Memilih code assistant](#memilih-code-assistant).

2. Di folder checkout, cetak config dengan perintah code assistant itu setelah `--`:

    ```shell
    uv run --no-dev zul acp config riset --repo . -- claude-agent-acp
    ```

    Config yang tercetak menjalankan `zul acp serve riset -- claude-agent-acp` lewat uv di checkout itu. Config ini tidak berisi `"env"`, karena model dan API key-nya diatur oleh code assistant.

3. Tempel entri `"agent_servers"` ke settings Zed, seperti langkah 2 di bagian sebelumnya.

4. Di Agent Panel, klik `+`, lalu pilih `Zul Riset`.

Code assistant membaca dan menulis file dengan tool miliknya sendiri. Tool `list_files`, `read_file`, dan `write_file` dari Zul hanya ada di engine API.

### Memilih code assistant

Tabel berikut mencantumkan code assistant yang bisa ACP beserta perintahnya:

| Code assistant | Cara install | Perintah setelah `--` |
|---|---|---|
| Claude Code | `npm install -g @agentclientprotocol/claude-agent-acp` | `claude-agent-acp` |
| Codex | `npm install -g @agentclientprotocol/codex-acp` | `codex-acp` |
| Gemini CLI | `npm install -g @google/gemini-cli` | `gemini --acp` |

Code assistant berjalan dengan environment variable yang sama dengan Zul, jadi API key atau login-nya dibaca seperti saat kamu menjalankannya di terminal. Jika code assistant itu belum pernah dipakai, jalankan dan login sekali di terminal sebelum memakainya lewat Zed.

## Izin dan folder kerja

Folder kerja sebuah thread adalah folder proyek yang dibuka di Zed. Tool yang mengubah file, misalnya `buat_laporan_tool` atau `write_file`, meminta izin dulu dengan tiga pilihan: **Izinkan sekali**, **Izinkan selama sesi ini**, dan **Tolak**. Tool yang hanya membaca atau mengambil data langsung dijalankan.

Di engine API, hasil tool yang menulis file, misalnya laporan dan grafik, disimpan di folder kerja itu. `list_files`, `read_file`, dan `write_file` menolak path di luar folder kerja.

Program yang dijalankan tool, misalnya `node` dan `ffmpeg`, diambil dari folder di `PATH`, tidak dari folder proyek. Jadi file `node.exe` di dalam proyek tidak ikut berjalan.

## Batasan

- Riwayat percakapan engine API hanya disimpan di memori. Riwayat itu hilang saat Zed menghentikan agent.
- Satu prompt memanggil model paling banyak 20 kali. Setelah itu agent berhenti, dan kamu bisa memintanya melanjutkan.
- Tool skill pool yang membutuhkan aplikasi chat agentic, misalnya `web_search` dan `read_docx`, tidak dimasukkan ke agent mana pun. Daftarnya ada di [Tool yang tidak dibagikan](../referensi/acp.md#tool-yang-tidak-dibagikan).
- `get_youtube_transcript` di agent `belajar` butuh library `youtube-transcript-api`.

## Jika agent tidak jalan

Untuk melihat pesan antara Zed dan agent, jalankan `dev: open acp logs` dari Command Palette. Untuk melihat pesan dari Zul sendiri, jalankan perintah dari config di terminal, dengan environment variable dari `"env"`. Jika agent berjalan normal, perintah itu menunggu pesan dari editor tanpa mencetak apa pun; hentikan dengan Ctrl+C.

Tabel berikut mencantumkan masalah yang paling sering muncul beserta penyelesaiannya:

| Gejala | Penyebab | Penyelesaian |
|---|---|---|
| Zed melaporkan perintah `zul` atau `uv` tidak ditemukan | Zed yang dibuka dari menu tidak selalu membaca `PATH` dari terminal. | Ganti `"command"` dengan path lengkap dari `which uv` atau `which zul`, atau `where` di Windows. |
| Agent tidak bisa dimulai, dan perintahnya di terminal mencetak `Agent ACP butuh extra acp, llm, dan mcp` | Zul yang dijalankan belum punya extra itu. | Install ulang dengan `zul[acp,llm,mcp]`, atau pakai config dengan `--repo`. |
| Agent tidak bisa dimulai, dan perintahnya di terminal mencetak `Engine API butuh --model dan --base-url` | `LLM_MODEL` atau `LLM_BASE_URL` di `"env"` kosong. | Isi keduanya. |
| Ada tool yang tidak tersedia, dan perintahnya di terminal mencetak `Tool dilewati:` | Tool itu gagal dimuat. | Jalankan `zul acp check NAMA`, lalu ikuti alasan di baris `GAGAL`. |
| Thread gagal dibuat, dan log ACP berisi `Perintah 'NAMA' tidak ada di PATH.` | Code assistant belum ter-install, atau tidak ada di `PATH` yang dibaca Zed. | Install code assistant itu, atau tulis path lengkapnya setelah `--`. |

## Halaman terkait

- [Referensi: Agent ACP](../referensi/acp.md)
- [Panduan: Menghubungkan code assistant](menghubungkan-code-assistant.md), untuk memakai Zul lewat MCP tanpa ACP
- [Panduan: Instalasi Zul](instalasi-zul.md)
- [Referensi: Perintah zul](../referensi/cli.md)
