"""Ukur posisi teks intro pada still hasil render, untuk kalibrasi setelah ganti font.

Render dulu frame statis di atas latar hitam:
  npx remotion still ClipLandscape out/cal.png --frame=130 --props='{"hero":"footage/black.mp4"}'
  (buat black.mp4: ffmpeg -f lavfi -i color=c=black:s=1920x1080:r=30:d=6 -pix_fmt yuv420p public/footage/black.mp4)
Lalu:
  uv run --no-project --python 3.11 --with opencv-python-headless --with numpy python -I measure_intro.py out/cal.png

Target (dari referensi): tahun top=0.350 h=0.343 x=0.262-0.721 · label huruf top≈0.252 h≈0.043 ·
subjudul top≈0.737 h≈0.043. Koreksi konstanta di src/clip/fonts.ts:
  YEAR_DIGIT_H *= h_terukur / 0.343
  YEAR_TOP     += (top_terukur - 0.350) * 1080 / fontSize
  YEAR_LEFT_BEARING += (x0_terukur - 0.262) * 1920 / fontSize
"""
import sys

import cv2
import numpy as np

g = cv2.imread(sys.argv[1], 0)
H, W = g.shape
m = g > 128


def band(x0, x1, y0=0, y1=None):
    sub = m[y0:y1, int(x0 * W):int(x1 * W)]
    r = np.where(sub.sum(axis=1) > 0)[0]
    return (int(r.min()) + y0, int(r.max()) + y0) if len(r) else None


yr = band(0.62, 0.80)
yc = np.where(m[yr[0]:yr[1], :].sum(axis=0) > 0)[0]
print(f"tahun    top={yr[0]/H:.3f} h={(yr[1]-yr[0]+1)/H:.3f} x={yc.min()/W:.3f}-{yc.max()/W:.3f}")
lab = band(0.40, 0.58, 0, int(0.33 * H))
print(f"label    top={lab[0]/H:.3f} h={(lab[1]-lab[0]+1)/H:.3f}")
sub = band(0.262, 0.58, yr[1] + 25)
if sub:
    print(f"subjudul top={sub[0]/H:.3f} h={(sub[1]-sub[0]+1)/H:.3f}")
