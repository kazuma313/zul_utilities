import React from 'react';
import {CalculateMetadataFunction, Composition} from 'remotion';
import {DumpVideo} from './dump/DumpVideo';
import plan from './dump/plan.json';
import {Plan} from './dump/types';

// plan.json ditulis oleh scripts/build_dump.py. Panjang video mengikuti plan itu.
// Import JSON memberi tipe number[] dan string, bukan tuple dan union di Plan,
// jadi cast lewat unknown. Isinya sudah diperiksa build_dump.py.
type Props = {plan: Plan};

const calculateMetadata: CalculateMetadataFunction<Props> = ({props}) => ({
  durationInFrames: Math.max(1, props.plan.durationInFrames),
});

export const RemotionRoot: React.FC = () => (
  <Composition
    id="PhotoDump"
    component={DumpVideo}
    width={1080}
    height={1920}
    fps={30}
    durationInFrames={90}
    defaultProps={{plan: plan as unknown as Plan}}
    calculateMetadata={calculateMetadata}
  />
);
