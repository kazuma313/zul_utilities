import React from 'react';
import {AbsoluteFill, Easing, interpolate, useCurrentFrame} from 'remotion';
import {LAYOUT, STAGE_H, STAGE_W, TIMING} from './config';
import {YEAR_DIGIT_H, YEAR_TOP, POPPINS_CAP_H, POPPINS_CAP_TOP, TEXT_FONT, YEAR_FONT, YEAR_LEFT_BEARING, YEAR_WEIGHT} from './fonts';

const commonPrefix = (a: string, b: string) => {
  let i = 0;
  while (i < a.length && i < b.length && a[i] === b[i]) i++;
  return i;
};

// Label kecil (365/365 GOODBYE, A NEW BEGINNING): Poppins Bold, huruf besar, rata kiri.
const SmallLine: React.FC<{text: string; capTop: number}> = ({text, capTop}) => {
  const capPx = 0.043 * STAGE_H;
  const fontSize = capPx / POPPINS_CAP_H;
  return (
    <div
      style={{
        position: 'absolute',
        left: LAYOUT.blockLeft * STAGE_W,
        top: capTop * STAGE_H - POPPINS_CAP_TOP * fontSize,
        fontFamily: TEXT_FONT,
        fontWeight: 600,
        letterSpacing: '0.02em',
        fontSize,
        lineHeight: 1,
        color: 'white',
        whiteSpace: 'nowrap',
      }}
    >
      {text}
    </div>
  );
};

export const YearRoll: React.FC<{
  fromYear: string;
  toYear: string;
  labelBefore: string;
  labelAfter: string;
  subtitle: string;
}> = ({fromYear, toYear, labelBefore, labelAfter, subtitle}) => {
  const frame = useCurrentFrame();
  if (frame < TIMING.textIn) return null; // teks muncul mendadak, tanpa animasi masuk

  const glyphH = LAYOUT.yearGlyphH * STAGE_H;
  const fontSize = glyphH / YEAR_DIGIT_H;
  const top = LAYOUT.yearTop * STAGE_H;
  const n = commonPrefix(fromYear, toYear);
  const prefix = fromYear.slice(0, n);
  const fromSuffix = fromYear.slice(n);
  const toSuffix = toYear.slice(n);
  const wider = fromSuffix.length >= toSuffix.length ? fromSuffix : toSuffix;

  // Roll: satu gerakan panjang ease-out (sine) dari frame 0, digit lama naik keluar,
  // digit baru naik dari bawah dan berhenti di baseline.
  const progress = interpolate(frame, [0, TIMING.rollFrames], [0, 1], {
    easing: Easing.out(Easing.sin),
    extrapolateRight: 'clamp',
  });
  const pitch = LAYOUT.rollPitch * glyphH;
  const shift = -progress * pitch;

  const maskTop = -LAYOUT.maskAbove * glyphH;
  const maskH = glyphH * (1 + LAYOUT.maskAbove + LAYOUT.maskBelow);
  const ft = ((LAYOUT.featherTop * glyphH) / maskH) * 100;
  const fb = ((LAYOUT.featherBottom * glyphH) / maskH) * 100;
  // Digit lama memudar di paruh akhir roll (selain feather spasial); digit baru tidak.
  const outOpacity = interpolate(frame, [TIMING.outFadeStart, TIMING.outFadeEnd], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const mask = `linear-gradient(to bottom, transparent 0%, black ${ft}%, black ${100 - fb}%, transparent 100%)`;

  const digitStyle: React.CSSProperties = {
    fontFamily: YEAR_FONT,
    fontWeight: YEAR_WEIGHT,
    fontSize,
    lineHeight: 1,
    color: 'white',
    whiteSpace: 'nowrap',
  };

  return (
    <AbsoluteFill>
      <SmallLine text={frame < TIMING.labelSwap ? labelBefore : labelAfter} capTop={LAYOUT.labelCapTop} />
      <div
        style={{
          position: 'absolute',
          left: LAYOUT.blockLeft * STAGE_W - YEAR_LEFT_BEARING * fontSize,
          top: top - YEAR_TOP * fontSize,
          display: 'flex',
          ...digitStyle,
        }}
      >
        <span>{prefix}</span>
        <span style={{position: 'relative'}}>
          <span style={{visibility: 'hidden'}}>{wider}</span>
          <div
            style={{
              position: 'absolute',
              left: 0,
              right: -20,
              top: YEAR_TOP * fontSize + maskTop,
              height: maskH,
              overflow: 'hidden',
              WebkitMaskImage: mask,
              maskImage: mask,
            }}
          >
            <div style={{position: 'absolute', top: -maskTop - YEAR_TOP * fontSize + shift, left: 0}}>
              <div style={{...digitStyle, opacity: outOpacity}}>{fromSuffix}</div>
              <div style={{...digitStyle, position: 'absolute', top: pitch, left: 0}}>{toSuffix}</div>
            </div>
          </div>
        </span>
      </div>
      <SmallLine text={subtitle} capTop={LAYOUT.subtitleCapTop} />
    </AbsoluteFill>
  );
};
