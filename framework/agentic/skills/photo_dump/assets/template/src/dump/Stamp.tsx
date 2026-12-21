import React from 'react';
import {interpolate, useCurrentFrame} from 'remotion';
import {BIG_FONT, TEXT_FONT} from './fonts';
import {Title} from './types';

// Judul muncul huruf demi huruf. Setiap huruf sudah berada di posisi akhirnya
// sejak awal; huruf yang belum muncul hanya transparan, jadi judul tidak bergeser.
const FADE = 6;

export const Stamp: React.FC<{title: Title}> = ({title}) => {
  const frame = useCurrentFrame();
  if (frame < title.steps[0].frame || frame >= title.end) {
    return null;
  }
  const mask = title.steps.filter((step) => step.frame <= frame).pop()!.mask;
  const wide = title.font === 'wide';
  const spacing = wide ? '0.32em' : '0em';
  return (
    <div
      style={{
        position: 'absolute',
        left: 0,
        right: 0,
        top: title.y,
        translate: '0px -50%',
        textAlign: 'center',
        whiteSpace: 'pre',
        fontFamily: wide ? TEXT_FONT : BIG_FONT,
        fontWeight: wide ? 500 : 700,
        fontSize: title.size,
        lineHeight: 1,
        letterSpacing: spacing,
        // letter-spacing juga ditambahkan setelah huruf terakhir; padding ini
        // menyeimbangkannya supaya judul tetap di tengah.
        paddingLeft: spacing,
        color: title.color,
        opacity: interpolate(frame, [title.end - FADE, title.end], [1, 0], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
        }),
      }}
    >
      {[...title.text].map((char, index) => (
        <span key={index} style={{opacity: mask[index] === '1' ? 1 : 0}}>
          {char}
        </span>
      ))}
    </div>
  );
};
