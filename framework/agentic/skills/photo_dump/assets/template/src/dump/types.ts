// Bentuk src/dump/plan.json yang ditulis scripts/build_dump.py.
// Semua waktu dalam frame (30 fps), semua posisi dalam piksel panggung 1080x1920.

export type Theme = 'story' | 'full' | 'credits';

export type Layer = {
  /** Path di public/, misalnya footage/taman-1a2b3c4d5e.jpg. */
  src: string;
  kind: 'photo' | 'video';
  /** Frame saat kartu jatuh dan frame saat kartu hilang. */
  from: number;
  to: number;
  /** Urutan tumpukan: makin besar makin atas. */
  z: number;
  /** x, y, lebar, dan tinggi, termasuk bingkai putih. */
  box: [number, number, number, number];
  /** Kemiringan dalam derajat. */
  rot: number;
  /** Tebal bingkai putih; 0 di tema full. */
  border: number;
  /** Tema full: latar blur bila gambar tidak menutup seluruh layar. */
  bg: string | null;
  /** Tema full: titik zoom pelan, biasanya tengah orang di gambar. */
  origin: [number, number] | null;
  zoom: boolean;
  flash: boolean;
  /** Frame saat kartu mengecil dan turun, untuk kartu penutup. */
  shrinkAt: number | null;
  /** Tanggal ala kamera film, misalnya '26 06 15. */
  date: string | null;
};

export type Title = {
  text: string;
  font: 'big' | 'wide';
  size: number;
  color: string;
  /** Tengah teks, dalam piksel dari atas. */
  y: number;
  /** Mask per langkah: '1' huruf terlihat, '0' huruf transparan di tempatnya. */
  steps: {frame: number; mask: string}[];
  end: number;
};

export type Credits = {
  lines: string[];
  from: number;
  to: number;
  lineHeight: number;
  /** Tepi kiri kolom kredit. */
  left: number;
};

export type Plan = {
  theme: Theme;
  width: number;
  height: number;
  fps: number;
  durationInFrames: number;
  music: string | null;
  musicStartFrame: number;
  layers: Layer[];
  labels: {text: string; from: number; to: number}[];
  titles: Title[];
  credits: Credits | null;
};
