---
date:
  created: 2026-12-20
categories:
  - "Git"
  - "Keamanan"
authors:
  - kurnia
draft: true
---

# Repository salinan bisa menjalankan program saat git fetch

Sebuah skrip yang hanya menjalankan `git fetch` di beberapa repository ternyata bisa menjalankan program pilihan orang lain. Repository yang disalin dari arsip membawa `.git/config`-nya sendiri, dan beberapa kunci di sana berisi perintah. Tulisan ini mencatat kunci mana yang berbahaya, apa yang bisa dimatikan dengan `-c`, dan kapan sebuah repository sebaiknya tidak di-fetch sama sekali.

<!-- more -->

## Yang saya pelajari

### Apa yang terjadi

Utility `dokumen_induk` di Zul menyusun buku pegangan sebuah sistem dari beberapa repository. Dengan opsi `--fetch`, skripnya menjalankan `git fetch` di setiap repository yang tertulis di `handbook.json`, lalu membandingkan commit-nya dengan `origin/<cabang>`.

Saat memeriksa keamanannya, saya bertanya: dari mana repository itu datang? Tidak selalu dari `git clone`. Repository bisa dikirim sebagai zip, disalin dari laptop rekan, atau diekstrak dari arsip. Di semua kasus itu, folder `.git` ikut tersalin, termasuk file `.git/config`. Siapa pun yang mengirim repository bisa mengisi file itu.

### Kunci config yang berisi perintah

Beberapa kunci config bukan pengaturan biasa, tetapi nama program yang dijalankan git:

| Kunci | Kapan programnya jalan |
|---|---|
| `core.sshCommand` | saat git tersambung ke remote lewat SSH |
| `remote.<nama>.uploadpack` | saat fetch; untuk remote berupa folder lokal, programnya jalan di komputer sendiri |
| `credential.helper` | saat git butuh kata sandi atau token |
| `protocol.ext.allow` | membuka URL `ext::`, yang isinya adalah perintah |
| `core.fsmonitor` | saat perintah git memeriksa file yang berubah |
| `core.hooksPath` | menunjuk folder hook yang dijalankan pada kejadian tertentu |

Di `dokumen_induk` versi 1.2.0, `core.sshCommand`, `remote.origin.uploadpack`, dan `protocol.ext.allow` bisa menjalankan program saat skrip melakukan fetch. Versi 1.2.1 menutupnya dengan dua cara di bawah.

### Yang bisa dimatikan: opsi `-c` di setiap panggilan

Nilai dari opsi `-c` di baris perintah mengalahkan nilai di config repository. Jadi skrip memasang daftar pengaturan aman di setiap panggilan git. Kode ini dari `handbook_library.py`, tanpa docstring:

```python
SAFE_GIT_CONFIG = (
    "core.fsmonitor=false",
    f"core.hooksPath={os.devnull}",
    "log.showSignature=false",
    "protocol.ext.allow=never",
    "maintenance.auto=false",
)


def git(folder: Path, *args: str) -> subprocess.CompletedProcess | None:
    program = git_program(folder)  # path absolut, bukan nama "git" saja
    if program is None:
        return None
    settings = [part for item in SAFE_GIT_CONFIG for part in ("-c", item)]
    try:
        return subprocess.run(
            [program, *settings, "-C", str(folder), *args],
            capture_output=True,
            timeout=GIT_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
```

`log.showSignature=false` ikut dipasang karena `git log` yang menampilkan tanda tangan akan menjalankan program pemeriksa tanda tangan, dan nama program itu juga bisa diatur di config repository. Fetch sendiri dijalankan dengan `--no-recurse-submodules`, supaya submodule tidak ikut diambil.

### Yang tidak bisa dimatikan: tolak sebelum fetch

`core.sshCommand` dan `credential.helper` berbeda. Kalau saya menimpanya dengan `-c`, pengaturan SSH atau kata sandi milik pemakai sendiri ikut tertimpa. Jadi skrip membaca dulu asal setiap kunci:

```shell
git config --list --show-scope --includes --name-only -z
```

Saya membuat repository percobaan dan mengisi config lokalnya dengan `core.sshCommand` dan `core.fsmonitor`. Ini baris scope `local` dari hasilnya (dijalankan tanpa `--includes` dan `-z`); baris `system` dan `global` di atasnya saya lewati. Nama kunci selalu ditulis dengan huruf kecil:

```text
local	core.repositoryformatversion
local	core.filemode
...
local	core.sshcommand
local	core.fsmonitor
```

Kunci dari scope `local` dan `worktree` dicocokkan dengan pola ini:

```python
RISKY_FETCH_KEY = re.compile(
    r"core\.(sshcommand|gitproxy|askpass|alternaterefscommand)"
    r"|credential\.(.+\.)?helper"
    r"|remote\..+\.(uploadpack|receivepack)"
    r"|protocol\..+"
)
```

Kalau ada yang cocok, repository itu tidak di-fetch, dan peringatannya menyebut kuncinya: config lokal repository-nya menyetel program yang bisa ikut jalan saat git fetch, jadi fetch tidak dijalankan. Kalau config tidak bisa dibaca sama sekali, fetch juga tidak dijalankan. `core.fsmonitor` tidak ada di pola, karena `-c core.fsmonitor=false` sudah mengalahkannya.

```mermaid
flowchart TD
  A["Repository di handbook.json"] --> B["git config --list --show-scope"]
  B -->|gagal dibaca| X["Tidak di-fetch"]
  B --> C{"Kunci berbahaya di<br/>scope local atau worktree?"}
  C -->|ya| Y["Tidak di-fetch,<br/>peringatan menyebut kuncinya"]
  C -->|tidak| D["git -c pengaturan aman<br/>fetch --no-recurse-submodules"]
```

### Kenapa config global tidak dinilai

Config global dan system milik pemakai komputer sendiri. Di laptop saya, config system dari instalasi Git for Windows sudah menyetel `credential.helper`; baris `credential.helper` dengan scope `system` ada di bagian hasil yang saya lewati tadi. Kalau semua scope dinilai, tidak ada satu repository pun yang bisa di-fetch. Begitu juga kalau saya memakai `core.sshCommand` di config global untuk memilih kunci SSH. Orang yang bisa mengubah config global saya juga sudah bisa menjalankan program apa pun di laptop saya, jadi menolak kunci itu tidak menambah keamanan. Yang dinilai hanya isi yang datang bersama repository.

### Satu celah lagi: git yang dicari di folder kerja

Fungsi `git_program()` di atas tidak memanggil `git` dengan nama saja. Di Windows, nama program tanpa path juga dicari di folder kerja proses, jadi `git.exe` yang ditaruh di folder dokumen bisa ikut jalan. Fungsi itu mengambil `git.exe` hanya dari folder `PATH` yang absolut dan berada di luar folder yang diperiksa.

Bug seperti ini tidak muncul di shell yang dipakai code assistant saya, karena shell itu menyetel `NoDefaultCurrentDirectoryInExePath=1`. Untuk membuktikan bug-nya di laptop sendiri, variabel itu harus dihapus dulu sebelum test dijalankan.

### Yang bisa dipakai lagi

- Repository salinan adalah input dari orang lain, termasuk `.git/config`-nya.
- Pasang `-c` untuk semua yang bisa dimatikan, di setiap panggilan git, bukan hanya di fetch.
- Untuk kunci yang tidak bisa dimatikan tanpa mengganggu pemakai, baca scope-nya dulu, lalu tolak repository itu dengan peringatan yang menyebut kuncinya.
- Kalau config tidak bisa dibaca, jangan fetch. Tidak terbaca bukan berarti aman.
- Panggil program lewat path absolut. Uji di shell yang tidak menyembunyikan pencarian di folder kerja.

## Yang masih belum saya pahami

- Apakah ada kunci lain yang menjalankan program saat fetch dan belum masuk ke pola? Versi git yang baru bisa menambah kunci.
- Untuk repository yang ditolak, apakah lebih baik skrip menawarkan perintah untuk menghapus kunci itu, atau membiarkan pemiliknya memutuskan sendiri?

## Sumber

- Git, [git-config](https://git-scm.com/docs/git-config)
- Git, [git](https://git-scm.com/docs/git) (opsi `-c` dan `-C`)
- Git, [git-fetch](https://git-scm.com/docs/git-fetch)
- Git, [githooks](https://git-scm.com/docs/githooks)
- Microsoft Learn, [NeedCurrentDirectoryForExePathW](https://learn.microsoft.com/en-us/windows/win32/api/processenv/nf-processenv-needcurrentdirectoryforexepathw)
