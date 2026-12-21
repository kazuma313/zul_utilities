import React from 'react';
import {AbsoluteFill, interpolate, useCurrentFrame} from 'remotion';
import {TEXT_FONT} from './fonts';
import {INK, LABEL_Y} from './theme';

// Label bulan atau caption di bawah kartu story, dengan garis pendek di bawahnya.
// Label berganti tanpa animasi, bersamaan dengan kartu yang jatuh.
export const Label: React.FC<{text: string}> = ({text}) => (
  <div
    style={{
      position: 'absolute',
      left: 0,
      right: 0,
      top: LABEL_Y - 26,
      textAlign: 'center',
      fontFamily: TEXT_FONT,
      fontWeight: 500,
      fontSize: 40,
      lineHeight: 1.3,
      letterSpacing: '0.18em',
      paddingLeft: '0.18em',
      color: INK,
    }}
  >
    {text}
    <div style={{width: 64, height: 3, background: INK, margin: '10px auto 0'}} />
  </div>
);

// Kilat putih singkat saat sebuah momen masuk, dari 0,8 ke 0 dalam 5 frame.
export const Flash: React.FC = () => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill
      style={{
        background: '#FFFFFF',
        opacity: interpolate(frame, [0, 5], [0.8, 0], {extrapolateRight: 'clamp'}),
      }}
    />
  );
};
