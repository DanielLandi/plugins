// Narration for one scene: the pinned take, split at the pauses between paragraphs and placed where the timeline
// puts each paragraph (holds widen the pauses). A separate module from Film, so a single-scene build stays small.
import React from 'react';
import { AbsoluteFill, Html5Audio, Sequence, staticFile } from 'remotion';
import { useTheme } from './theme';
import { sceneT, timeline } from './timeline';

export const SceneAudio: React.FC<{ id: number }> = ({ id }) => {
  const s = sceneT(id);
  const fps = timeline().fps;
  return (
    <>
      {s.paras.map((p) => (
        <Sequence key={p.n} from={p.audioFrom} durationInFrames={p.audioFrames} layout="none">
          <Html5Audio src={staticFile(s.audio)} trimBefore={Math.round(p.srcStart * fps)} />
        </Sequence>
      ))}
    </>
  );
};

/** Drawn for a scene the timeline has but the code does not yet. */
export const MissingScene: React.FC<{ id: number }> = ({ id }) => {
  const th = useTheme();
  const s = sceneT(id);
  return (
    <AbsoluteFill style={{ background: th.background, color: th.dim, fontFamily: th.font, fontSize: th.size.head,
      alignItems: 'center', justifyContent: 'center' }}>
      {`${id}. ${s.title}`}
    </AbsoluteFill>
  );
};

export const SceneWithAudio: React.FC<{ id: number; Comp?: React.FC }> = ({ id, Comp }) => {
  const th = useTheme();
  return (
    <AbsoluteFill style={{ background: th.background }}>
      <SceneAudio id={id} />
      {Comp ? <Comp /> : <MissingScene id={id} />}
    </AbsoluteFill>
  );
};
