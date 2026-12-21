// Warna dan ukuran yang tidak dihitung oleh build_dump.py.

/** Garis tengah label di bawah kartu story. Sama dengan LABEL_Y di scripts/build_dump.py. */
export const LABEL_Y = 1600;

/** Tinta untuk label di atas kertas. */
export const INK = '#201D1B';

export const BACKGROUND = {
  // Kertas hangat, sedikit lebih terang di tengah meja.
  story: 'radial-gradient(ellipse at 50% 42%, #F7F2E9 0%, #EFE8DC 58%, #E1D8C8 100%)',
  full: '#000000',
  // Gelap, supaya kartu dan kredit putih menonjol.
  credits: 'radial-gradient(ellipse at 38% 45%, #282421 0%, #131211 62%, #090909 100%)',
};

/** Bayangan gelap di belakang kolom kredit. */
export const SHADE =
  'linear-gradient(90deg, rgba(0,0,0,0) 62%, rgba(0,0,0,0.48) 75%, rgba(0,0,0,0.8) 100%)';

/** Bayangan kartu di atas kertas. */
export const CARD_SHADOW = '0 20px 46px rgba(30, 24, 16, 0.3), 0 2px 7px rgba(30, 24, 16, 0.2)';

/** Tanggal di sudut foto: oranye menyala seperti angka kamera film. */
export const STAMP_COLOR = '#FF9A3C';
export const STAMP_GLOW = '0 0 6px rgba(255, 120, 30, 0.75), 0 0 2px rgba(255, 170, 90, 0.9)';
