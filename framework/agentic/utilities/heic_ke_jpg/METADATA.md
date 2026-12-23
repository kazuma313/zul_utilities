---
name: heic-ke-jpg
description: HEIC/HEIF photos (the iPhone photo format, also .hif) -> JPG at the highest practical quality - full resolution, quality 95 with 4:4:4 chroma, the ICC color profile (Display P3), EXIF (date, camera, GPS) with Orientation reset to 1, and the file date kept. One file or a whole folder (recursive, mirrored into an output folder), parallel processes, burst/multi-image files and transparency. Use whenever the user wants to open, upload or edit .heic/.heif photos in an app that cannot read them (Windows, the web, CapCut, Premiere, Remotion), says "convert heic", "heic ke jpg" or "foto iPhone tidak bisa dibuka", or asks for a conversion "tanpa turun kualitas". The original files are never changed.
version: 1.0.1
license: MIT
requires:
  python: ">=3.10"
  pip: ["pillow>=10", "pi-heif>=0.18"]   # pi-heif is BSD-3 and bundles LGPL libheif/libde265; pillow-heif is not used because its wheels bundle the GPL x265 encoder
  optional:
    - langchain-core (only for the tool konversi_heic_tool)
  model: none
entry: heic_ke_jpg_skill.py
functions:
  - konversi_heic(path, folder_keluar, rekursif, kualitas, timpa, semua_gambar) -> str ([ok], [ada] and [gagal] lines, then "Selesai: N JPG dibuat, N dilewati (sudah ada), N gagal.")
tools:
  - konversi_heic_tool (heic_ke_jpg_skill.py; None without langchain-core; writes JPGs only inside HEIC_ROOT)
scripts:
  - scripts/heic_ke_jpg.py (CLI with PEP 723 inline dependencies for uv run; also importable - find_inputs, convert_one, convert_all, summary)
assets: []
env:
  HEIC_ROOT: folder that konversi_heic_tool writes into - folder_keluar, or the photo folder when folder_keluar is empty, must be inside it (default the working folder); konversi_heic itself is not limited
inputs:
  - .heic, .heif or .hif files, or folders that contain them
outputs: [jpg]
limits:
  bit_depth: JPEG is 8-bit; 10-bit HDR photos are reduced to 8-bit
  alpha: transparency is flattened onto white
  video: .MOV files (iPhone video and the video half of a Live Photo) are not touched
  wrapper_output: at most 40 lines are returned, then the failed files and the summary
  wrapper_workers: the wrapper converts in its own process; the CLI uses CPU count - 1 processes
verified: 2026-12-20 - 352 iPhone photos (12 MP, Display P3) from one folder converted with no failures; every JPG kept its ICC profile; PSNR 46.5 dB at quality 95 on one 12 MP photo; tests/ use six synthetic 64x48 HEIC files (ICC and EXIF, EXIF orientation 6, alpha, two images, 10-bit, a broken file) and cover rotation, the kept ICC and EXIF, Orientation 1, 4:4:4, the file date, the mirrored folders, skipping, overwriting, the summary and the wrapper; pi-heif 1.4.0 on Windows 11; 1.0.1 keeps the JPGs written by konversi_heic_tool inside HEIC_ROOT
---
