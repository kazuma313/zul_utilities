import React from 'react';
import {AbsoluteFill, Audio, interpolate, Sequence, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {ClipProps, computeTimeline, FPS, LAYOUT, STAGE_H, STAGE_W} from './config';
import {CreditRoll} from './CreditRoll';
import {Footage, Montage} from './Montage';
import {YearRoll} from './YearRoll';

// Panggung 16:9 tetap (1920x1080), diskalakan agar muat di ukuran komposisi apa pun.
// Pada 9:16 hasilnya letterbox hitam, sama seperti pratinjau di video referensi.
const Stage: React.FC<{children: React.ReactNode}> = ({children}) => {
  const {width, height} = useVideoConfig();
  const scale = Math.min(width / STAGE_W, height / STAGE_H);
  return (
    <AbsoluteFill style={{backgroundColor: 'black'}}>
      <div
        style={{
          position: 'absolute',
          width: STAGE_W,
          height: STAGE_H,
          left: (width - STAGE_W * scale) / 2,
          top: (height - STAGE_H * scale) / 2,
          transform: `scale(${scale})`,
          transformOrigin: 'top left',
          overflow: 'hidden',
        }}
      >
        {children}
      </div>
    </AbsoluteFill>
  );
};

const FadeToBlack: React.FC<{start: number; end: number}> = ({start, end}) => {
  const frame = useCurrentFrame();
  const opacity = interpolate(frame, [start, end], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  return <AbsoluteFill style={{backgroundColor: 'black', opacity}} />;
};

export const ClipVideo: React.FC<ClipProps> = (p) => {
  const t = computeTimeline(p);
  return (
    <Stage>
      {/* 1. Intro: hero wide shot + roll tahun */}
      <Sequence durationInFrames={t.drop} name="Intro">
        <Footage src={p.hero} />
        <YearRoll
          fromYear={p.fromYear}
          toYear={p.toYear}
          labelBefore={p.labelBefore}
          labelAfter={p.labelAfter}
          subtitle={p.subtitle}
        />
      </Sequence>

      {/* 2. Montase: klip pendek berdurasi tetap, hard cut */}
      <Sequence from={t.drop} durationInFrames={t.montageEnd - t.drop} name="Montage">
        <Montage clips={p.clips} clipFrames={p.clipFrames} />
      </Sequence>

      {/* 3. Outro: satu klip ditahan lama */}
      <Sequence from={t.montageEnd} name="Outro">
        <Footage src={p.outro} />
      </Sequence>

      {/* Gradien gelap kanan untuk keterbacaan kredit (hanya setelah drop) */}
      <Sequence from={t.drop} name="Shade">
        <AbsoluteFill style={{background: `linear-gradient(to right, ${LAYOUT.shadeStops})`}} />
      </Sequence>

      {/* Kredit bergulir */}
      <Sequence from={t.creditsStart} durationInFrames={t.creditsEnd - t.creditsStart} name="Credits">
        <CreditRoll lines={p.credits} durationInFrames={t.creditsEnd - t.creditsStart} />
      </Sequence>

      <FadeToBlack start={t.fadeStart} end={t.fadeEnd} />

      {p.music ? (
        <Audio
          src={staticFile(p.music)}
          trimBefore={Math.round((p.musicStartSec ?? 0) * FPS)}
          volume={(f) =>
            interpolate(f, [t.fadeStart, t.total], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'})
          }
        />
      ) : null}
    </Stage>
  );
};

