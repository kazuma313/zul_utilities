import React from 'react';
import {CalculateMetadataFunction, Composition} from 'remotion';
import {ClipVideo} from './clip/ClipVideo';
import {ClipProps, computeTimeline, FPS, LAYOUT, STAGE_H} from './clip/config';
import {creditsHeight} from './clip/CreditRoll';
import {defaultCredits} from './clip/credits';
import footage from './clip/footage.json';

// Isi proyek. footage.json ditulis oleh scripts/prepare_footage.py.
export const defaultProps: ClipProps = {
  hero: footage.hero,
  clips: footage.clips,
  outro: footage.outro,
  music: footage.music ?? undefined,
  musicStartSec: footage.musicStartSec ?? 0,
  fromYear: '2026',
  toYear: '2027',
  labelBefore: '365/365 GOODBYE',
  labelAfter: '365/365 WELCOME',
  subtitle: 'A NEW BEGINNING',
  introFrames: 154, // 5,13 dtk: jatuh di awal frasa lirik kedua / beat drop
  clipFrames: 12, // 0,4 dtk per klip
  credits: defaultCredits('2026'),
};

const calculateMetadata: CalculateMetadataFunction<ClipProps> = ({props}) => {
  const t = computeTimeline(props);
  // Kecepatan gulir referensi ≈ 0,31 tinggi frame per detik. Di luar 0,22–0,42 terasa salah.
  const travel = STAGE_H + creditsHeight(props.credits);
  const speed = travel / STAGE_H / ((t.creditsEnd - t.creditsStart) / FPS);
  if (speed < 0.22 || speed > 0.42) {
    console.warn(
      `[clip] kecepatan kredit ${speed.toFixed(2)} H/dtk (referensi 0,31). ` +
        `Tambah/kurangi baris kredit atau jumlah klip. Tinggi baris = ${LAYOUT.creditLineH} H.`,
    );
  }
  return {durationInFrames: t.total};
};

export const RemotionRoot: React.FC = () => (
  <>
    <Composition
      id="ClipLandscape"
      component={ClipVideo}
      width={1920}
      height={1080}
      fps={FPS}
      durationInFrames={900}
      defaultProps={defaultProps}
      calculateMetadata={calculateMetadata}
    />
    <Composition
      id="ClipVertical"
      component={ClipVideo}
      width={1080}
      height={1920}
      fps={FPS}
      durationInFrames={900}
      defaultProps={defaultProps}
      calculateMetadata={calculateMetadata}
    />
  </>
);
