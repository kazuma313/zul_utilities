import {loadFont as loadOswald} from '@remotion/google-fonts/Oswald';
import {loadFont as loadPoppins} from '@remotion/google-fonts/Poppins';
import {loadFont as loadMono} from '@remotion/google-fonts/ShareTechMono';

// Judul besar: Oswald Bold (condensed). Judul lebar, label, dan kredit: Poppins.
// Tanggal di kartu: Share Tech Mono, seperti angka di kamera film.
export const BIG_FONT = loadOswald('normal', {weights: ['700'], subsets: ['latin']}).fontFamily;
export const TEXT_FONT = loadPoppins('normal', {weights: ['400', '500'], subsets: ['latin']}).fontFamily;
export const STAMP_FONT = loadMono('normal', {weights: ['400'], subsets: ['latin']}).fontFamily;
