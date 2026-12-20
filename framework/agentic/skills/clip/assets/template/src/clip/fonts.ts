import {loadFont as loadOswald} from '@remotion/google-fonts/Oswald';
import {loadFont as loadPoppins} from '@remotion/google-fonts/Poppins';

// Angka tahun: sans condensed tebal (Oswald Bold). Semua teks lain: Poppins SemiBold/Bold.
export const YEAR_FONT = loadOswald('normal', {weights: ['700'], subsets: ['latin']}).fontFamily;
export const YEAR_WEIGHT = 700;
export const TEXT_FONT = loadPoppins('normal', {weights: ['600', '700'], subsets: ['latin']}).fontFamily;

// Kalibrasi metrik font (diukur dari render): tinggi glyph angka dan jarak tepi atas
// kotak teks ke puncak glyph, sebagai fraksi font-size dengan line-height: 1.
// Jika font diganti, kalibrasi ulang (lihat SKILL.md, langkah verifikasi).
export const YEAR_DIGIT_H = 0.819;
export const YEAR_TOP = 0.142;
export const POPPINS_CAP_H = 0.734;
export const POPPINS_CAP_TOP = 0.11;
// Side-bearing kiri glyph angka (fraksi font-size), agar tepi kiri tinta sejajar label.
export const YEAR_LEFT_BEARING = 0.038;
