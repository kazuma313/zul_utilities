import React from 'react';
import {AbsoluteFill, Easing, Img, interpolate, staticFile, useCurrentFrame} from 'remotion';
import {Media} from './Media';
import {Layer} from './types';

// Tema full: momen muncul dengan pop singkat dari 0,88 ke 1. Foto yang tampil
// cukup lama membesar pelan ke 1,045, berpusat di orang yang ada di gambar.
const POP = 4;

export const FullLayer: React.FC<{layer: Layer}> = ({layer}) => {
  const frame = useCurrentFrame();
  const [x, y, w, h] = layer.box;
  const [ox, oy] = layer.origin ?? [x + w / 2, y + h / 2];
  const zoom = layer.zoom ? interpolate(frame, [0, layer.to - layer.from], [1, 1.045]) : 1;
  return (
    <AbsoluteFill>
      {layer.bg ? (
        <Img src={staticFile(layer.bg)} style={{width: '100%', height: '100%', objectFit: 'cover'}} />
      ) : null}
      <div
        style={{
          position: 'absolute',
          left: x,
          top: y,
          width: w,
          height: h,
          transformOrigin: `${ox - x}px ${oy - y}px`,
          scale:
            interpolate(frame, [0, POP], [0.88, 1], {
              extrapolateRight: 'clamp',
              easing: Easing.out(Easing.cubic),
            }) * zoom,
        }}
      >
        <Media layer={layer} />
      </div>
    </AbsoluteFill>
  );
};
