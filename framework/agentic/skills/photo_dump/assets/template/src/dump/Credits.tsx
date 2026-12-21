import React from 'react';
import {AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {TEXT_FONT} from './fonts';
import {SHADE} from './theme';
import {Credits as CreditsData} from './types';

// Kredit bergulir lurus dari bawah layar sampai baris terakhir keluar di atas.
// Bayangan di belakangnya muncul 10 frame sebelum kredit dan hilang 10 frame
// sesudahnya. Jenis baris: "" baris kosong, "---" garis pendek, "*teks" baris
// samar, HURUF BESAR judul kecil berjarak lebar, selain itu nama.
const RIGHT = 36;
const SHADE_FADE = 10;

const Line: React.FC<{text: string; height: number}> = ({text, height}) => {
  const row: React.CSSProperties = {height, display: 'flex', alignItems: 'center', justifyContent: 'flex-end'};
  if (text === '') {
    return <div style={row} />;
  }
  if (text === '---') {
    return (
      <div style={row}>
        <div style={{width: 36, height: 2, background: 'rgba(255, 255, 255, 0.85)'}} />
      </div>
    );
  }
  const soft = text.startsWith('*');
  const heading = !soft && text === text.toUpperCase() && /[A-Z]/.test(text);
  return (
    <div
      style={{
        ...row,
        fontFamily: TEXT_FONT,
        color: '#FFFFFF',
        whiteSpace: 'nowrap',
        fontSize: heading ? 15 : soft ? 17 : 22,
        fontWeight: heading ? 500 : 400,
        letterSpacing: heading ? '0.14em' : '0.01em',
        opacity: soft ? 0.62 : 1,
      }}
    >
      {soft ? text.slice(1) : text}
    </div>
  );
};

export const Credits: React.FC<{credits: CreditsData}> = ({credits}) => {
  const frame = useCurrentFrame();
  const {height} = useVideoConfig();
  const content = credits.lines.length * credits.lineHeight;
  return (
    <AbsoluteFill>
      <AbsoluteFill
        style={{
          background: SHADE,
          opacity: interpolate(
            frame,
            [credits.from - SHADE_FADE, credits.from, credits.to, credits.to + SHADE_FADE],
            [0, 1, 1, 0],
            {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'},
          ),
        }}
      />
      <div
        style={{
          position: 'absolute',
          left: credits.left,
          right: RIGHT,
          top: interpolate(frame, [credits.from, credits.to], [height, -content], {
            extrapolateLeft: 'clamp',
            extrapolateRight: 'clamp',
          }),
        }}
      >
        {credits.lines.map((line, index) => (
          <Line key={index} text={line} height={credits.lineHeight} />
        ))}
      </div>
    </AbsoluteFill>
  );
};
