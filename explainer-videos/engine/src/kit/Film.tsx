// The whole film: every scene of the timeline, in order, each with its narration. The scene code's SCENES list is
// in the script's order: SCENES[i] draws the timeline's i-th scene.
import React from 'react';
import { AbsoluteFill, Sequence } from 'remotion';
import { SceneWithAudio } from './SceneAudio';
import { useTheme } from './theme';
import { timeline } from './timeline';

export const Film: React.FC<{ scenes: React.FC[] }> = ({ scenes }) => {
  const th = useTheme();
  return (
    <AbsoluteFill style={{ background: th.background }}>
      {timeline().scenes.map((s, i) => (
        <Sequence key={s.id} from={s.start} durationInFrames={s.dur}>
          <SceneWithAudio id={s.id} Comp={scenes[i]} />
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};
