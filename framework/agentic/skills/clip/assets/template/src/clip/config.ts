// Semua angka di sini diukur dari video referensi (30 fps, panggung 16:9).
// Ukuran ditulis untuk panggung 1920x1080; komposisi vertikal hanya menskalakan panggung ini.

export const FPS = 30;
export const STAGE_W = 1920;
export const STAGE_H = 1080;

export type ClipProps = {
  /** Klip latar intro (wide shot tenang). Path relatif ke folder public/. Minimal panjang intro. */
  hero: string;
  /** Klip montase, diputar berurutan, masing-masing `clipFrames` frame. */
  clips: string[];
  /** Klip penutup yang ditahan lama lalu fade ke hitam (sunset/horizon). Minimal ±4,5 detik. */
  outro: string;
  /** Musik (opsional), path relatif ke public/. */
  music?: string;
  /** Detik musik yang diputar di frame 0. */
  musicStartSec?: number;
  fromYear: string;
  toYear: string;
  labelBefore: string;
  labelAfter: string;
  subtitle: string;
  /** Panjang intro = frame drop. Montase mulai di sini; taruh di awal frasa lirik/beat drop. */
  introFrames: number;
  /** Durasi tiap klip montase. Referensi: 12 frame (0,4 dtk). */
  clipFrames: number;
  /** Baris kredit. "" = baris kosong, "---" = garis pemisah, baris HURUF BESAR = judul. */
  credits: string[];
};

export const TIMING = {
  /** Teks intro muncul (hard-in, tanpa animasi masuk). */
  textIn: 2,
  /** Durasi roll digit, easing out-sine, dihitung dari frame 0. */
  rollFrames: 125,
  /** Digit lama tetap putih penuh, lalu memudar (opasitas 1 -> 0) di rentang ini. */
  outFadeStart: 45,
  outFadeEnd: 100,
  /** Label berganti (GOODBYE -> WELCOME), hard swap, saat roll ±72%. */
  labelSwap: 89,
  /** Klip montase pertama masuk dengan motion blur horizontal sepanjang ini. */
  blurInFrames: 2,
  /** Kredit mulai masuk dari bawah sekian frame setelah drop. */
  creditsDelay: 7,
  /** Klip outro ditahan sekian frame sebelum fade. */
  outroHold: 64,
  /** Fade ke hitam (linear). */
  fadeFrames: 39,
  /** Hitam penuh di ekor video. */
  blackTail: 28,
};

export const LAYOUT = {
  // Intro (fraksi tinggi/lebar panggung)
  labelCapTop: 0.252,
  yearTop: 0.35,
  yearGlyphH: 0.343, // tinggi glyph angka
  subtitleCapTop: 0.737,
  blockLeft: 0.262,
  // Slot roll: jarak antar digit (pitch) dan jendela mask
  rollPitch: 1.28, // x tinggi glyph
  maskAbove: 0.44, // jendela mask di atas puncak glyph, x tinggi glyph (sampai ±0,20H)
  maskBelow: 0.31, // di bawah baseline (sampai ±0,80H)
  featherTop: 0.32, // feather atas, x tinggi glyph: digit lama memudar lembut di area label
  featherBottom: 0.15, // feather bawah, digit baru muncul lembut di bawah subjudul
  // Kredit
  creditLineH: 0.0377, // x STAGE_H
  creditFont: 26, // px pada 1080
  creditRight: 0.039, // margin kanan, x STAGE_W
  separatorW: 0.053, // x STAGE_W
  separatorH: 3, // px
  // Bayangan kanan (gradien hitam di belakang kredit)
  shadeStops: 'rgba(0,0,0,0) 44%, rgba(0,0,0,0.4) 65%, rgba(0,0,0,0.68) 85%, rgba(0,0,0,0.72) 100%',
};

export const computeTimeline = (p: Pick<ClipProps, 'introFrames' | 'clipFrames' | 'clips'>) => {
  const drop = p.introFrames;
  const montageEnd = drop + p.clips.length * p.clipFrames;
  const fadeStart = montageEnd + TIMING.outroHold;
  const fadeEnd = fadeStart + TIMING.fadeFrames;
  const total = fadeEnd + TIMING.blackTail;
  const creditsStart = drop + TIMING.creditsDelay;
  const creditsEnd = fadeStart + 6; // baris terakhir keluar dari atas tepat setelah fade dimulai
  return {drop, montageEnd, fadeStart, fadeEnd, total, creditsStart, creditsEnd};
};
