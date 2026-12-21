import React from 'react';
import {AbsoluteFill, Audio, interpolate, Sequence, staticFile, useVideoConfig} from 'remotion';
import {Card} from './Card';
import {Credits} from './Credits';
import {FullLayer} from './FullLayer';
import {Flash, Label} from './Overlays';
import {Stamp} from './Stamp';
import {BACKGROUND} from './theme';
import {Plan} from './types';

// Semua posisi dan waktu sudah dihitung oleh scripts/build_dump.py di plan.json.
// Komponen ini hanya menyusun lapisannya: momen urut tumpukan, label, kredit,
// judul, kilat putih, lalu lagu yang memudar di 14 frame terakhir.
export const DumpVideo: React.FC<{plan: Plan}> = ({plan}) => {
  const {durationInFrames} = useVideoConfig();
  const layers = [...plan.layers].sort((a, b) => a.z - b.z);
  return (
    <AbsoluteFill style={{background: BACKGROUND[plan.theme], overflow: 'hidden'}}>
      {layers.map((layer) => (
        <Sequence
          key={`${layer.z}-${layer.src}`}
          from={layer.from}
          durationInFrames={layer.to - layer.from}
          name={layer.src}
        >
          {plan.theme === 'full' ? (
            <FullLayer layer={layer} />
          ) : (
            <Card layer={layer} stampLeft={plan.theme === 'credits'} />
          )}
        </Sequence>
      ))}
      {plan.labels.map((label) => (
        <Sequence
          key={`${label.from}-${label.text}`}
          from={label.from}
          durationInFrames={label.to - label.from}
          name={`Label ${label.text}`}
        >
          <Label text={label.text} />
        </Sequence>
      ))}
      {plan.credits ? <Credits credits={plan.credits} /> : null}
      {plan.titles.map((title, index) => (
        <Stamp key={index} title={title} />
      ))}
      {layers
        .filter((layer) => layer.flash)
        .map((layer) => (
          <Sequence key={`flash-${layer.z}`} from={layer.from} durationInFrames={5} name="Flash">
            <Flash />
          </Sequence>
        ))}
      {plan.music ? (
        <Audio
          src={staticFile(plan.music)}
          trimBefore={plan.musicStartFrame}
          volume={(f) =>
            interpolate(f, [durationInFrames - 14, durationInFrames], [1, 0], {
              extrapolateLeft: 'clamp',
              extrapolateRight: 'clamp',
            })
          }
        />
      ) : null}
    </AbsoluteFill>
  );
};
