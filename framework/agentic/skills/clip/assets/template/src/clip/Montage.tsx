import React from 'react';
import {AbsoluteFill, interpolate, OffthreadVideo, Sequence, staticFile, useCurrentFrame} from 'remotion';
import {TIMING} from './config';

export const Footage: React.FC<{src: string}> = ({src}) => (
  <OffthreadVideo
    src={staticFile(src)}
    muted
    style={{width: '100%', height: '100%', objectFit: 'cover'}}
  />
);

// Klip pertama setelah drop masuk dengan motion blur horizontal 2 frame (seperti whip yang
// mendarat). Setelah itu semua potongan adalah hard cut.
const BlurIn: React.FC<{children: React.ReactNode}> = ({children}) => {
  const frame = useCurrentFrame();
  const sd = interpolate(frame, [0, TIMING.blurInFrames], [70, 0], {extrapolateRight: 'clamp'});
  if (sd <= 0) return <>{children}</>;
  return (
    <AbsoluteFill>
      <svg width={0} height={0} style={{position: 'absolute'}}>
        <filter id="clip-hblur" x="-10%" y="0" width="120%" height="100%">
          <feGaussianBlur stdDeviation={`${sd} 0`} edgeMode="duplicate" />
        </filter>
      </svg>
      <AbsoluteFill style={{filter: 'url(#clip-hblur)', transform: `scale(${1 + sd / 1000})`}}>{children}</AbsoluteFill>
    </AbsoluteFill>
  );
};

export const Montage: React.FC<{clips: string[]; clipFrames: number}> = ({clips, clipFrames}) => (
  <AbsoluteFill>
    {clips.map((src, i) => (
      <Sequence key={i} from={i * clipFrames} durationInFrames={clipFrames} premountFor={15}>
        {i === 0 ? (
          <BlurIn>
            <Footage src={src} />
          </BlurIn>
        ) : (
          <Footage src={src} />
        )}
      </Sequence>
    ))}
  </AbsoluteFill>
);
