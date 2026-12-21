import React from 'react';
import {Easing, interpolate, useCurrentFrame} from 'remotion';
import {STAMP_FONT} from './fonts';
import {Media} from './Media';
import {CARD_SHADOW, STAMP_COLOR, STAMP_GLOW} from './theme';
import {Layer} from './types';

// Kartu jatuh ke meja dalam DROP frame: mulai sedikit lebih besar dan lebih miring,
// lalu mendarat di posisinya. Kartu penutup mengecil dan turun dalam SHRINK frame,
// memberi tempat untuk judul di atasnya.
const DROP = 6;
const SHRINK = 8;
const SETTLE = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.out(Easing.cubic)} as const;

// Dipakai tema story dan credits. Frame dihitung dari awal Sequence kartu ini.
// Di tema credits tanggal pindah ke kiri bawah, karena sisi kanan kartu bisa
// berada di bawah kolom kredit.
export const Card: React.FC<{layer: Layer; stampLeft: boolean}> = ({layer, stampLeft}) => {
  const frame = useCurrentFrame();
  const [x, y, w, h] = layer.box;
  const start = layer.shrinkAt === null ? null : layer.shrinkAt - layer.from;
  const shrink = start === null ? 0 : interpolate(frame, [start, start + SHRINK], [0, 1], SETTLE);
  return (
    <div
      style={{
        position: 'absolute',
        left: x,
        top: y,
        width: w,
        height: h,
        padding: layer.border,
        boxSizing: 'border-box',
        background: '#FFFFFF',
        boxShadow: CARD_SHADOW,
        opacity: interpolate(frame, [0, DROP / 2], [0, 1], {extrapolateRight: 'clamp'}),
        translate: `0px ${300 * shrink}px`,
        rotate: `${layer.rot + interpolate(frame, [0, DROP], [4, 0], SETTLE)}deg`,
        scale: interpolate(frame, [0, DROP], [1.12, 1], SETTLE) * (1 - 0.34 * shrink),
      }}
    >
      <div style={{position: 'relative', width: '100%', height: '100%'}}>
        <Media layer={layer} />
        {layer.date ? (
          <span
            style={{
              position: 'absolute',
              ...(stampLeft ? {left: 18} : {right: 18}),
              bottom: 14,
              fontFamily: STAMP_FONT,
              fontSize: 30,
              letterSpacing: '0.06em',
              color: STAMP_COLOR,
              textShadow: STAMP_GLOW,
            }}
          >
            {layer.date}
          </span>
        ) : null}
      </div>
    </div>
  );
};
