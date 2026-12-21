import React from 'react';
import {Img, OffthreadVideo, staticFile} from 'remotion';
import {Layer} from './types';

// Kotak kartu sudah seukuran gambar, jadi cover di sini tidak memotong apa pun.
const FILL: React.CSSProperties = {width: '100%', height: '100%', objectFit: 'cover', display: 'block'};

export const Media: React.FC<{layer: Layer}> = ({layer}) =>
  layer.kind === 'video' ? (
    <OffthreadVideo src={staticFile(layer.src)} muted style={FILL} />
  ) : (
    <Img src={staticFile(layer.src)} style={FILL} />
  );
