import React from 'react';
import {AbsoluteFill, interpolate, useCurrentFrame} from 'remotion';
import {LAYOUT, STAGE_H, STAGE_W} from './config';
import {TEXT_FONT} from './fonts';

const isHeader = (s: string) => /[A-Z]/.test(s) && s === s.toUpperCase();

export const creditsHeight = (lines: string[]) => lines.length * LAYOUT.creditLineH * STAGE_H;

// Kolom kredit rata kanan, bergulir ke atas dengan kecepatan konstan (linear, tanpa easing).
// Mulai dengan baris pertama tepat di tepi bawah, selesai saat baris terakhir keluar di atas.
export const CreditRoll: React.FC<{lines: string[]; durationInFrames: number}> = ({lines, durationInFrames}) => {
  const frame = useCurrentFrame();
  const lineH = LAYOUT.creditLineH * STAGE_H;
  const y = interpolate(frame, [0, durationInFrames], [STAGE_H, -creditsHeight(lines)]);

  return (
    <AbsoluteFill>
      <div
        style={{
          position: 'absolute',
          right: LAYOUT.creditRight * STAGE_W,
          top: 0,
          transform: `translateY(${y}px)`,
          textAlign: 'right',
          fontFamily: TEXT_FONT,
          fontSize: LAYOUT.creditFont,
          lineHeight: `${lineH}px`,
          color: 'white',
          whiteSpace: 'nowrap',
        }}
      >
        {lines.map((line, i) =>
          line === '---' ? (
            <div key={i} style={{height: lineH, display: 'flex', alignItems: 'center', justifyContent: 'flex-end'}}>
              <div style={{width: LAYOUT.separatorW * STAGE_W, height: LAYOUT.separatorH, background: 'white'}} />
            </div>
          ) : (
            <div
              key={i}
              style={{
                height: lineH,
                fontWeight: isHeader(line) ? 700 : 600,
                letterSpacing: isHeader(line) ? '0.01em' : 0,
              }}
            >
              {line || '\u00a0'}
            </div>
          ),
        )}
      </div>
    </AbsoluteFill>
  );
};
