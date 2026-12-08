// The compositions of one video, registered by its generated entry (.entries/<slug>/index.ts):
//   Film          the whole film with its narration
//   Scene-NN      one scene alone with its narration (NN = the scene number, two digits)
//   Thumb-<key>   each thumbnail in the video's thumbs.tsx (one frame)
// In the language being built (EV_LANG). Without that language's timeline, Film is a card naming the command.
import React from 'react';
import { AbsoluteFill, Composition } from 'remotion';
import { FPS } from '@ev/video-data';
import { Film, H, LANG, SceneWithAudio, Theme, ThemeProvider, W, hasTimeline, timeline } from './kit';

export type VideoModule = { scenes: React.FC[]; theme: Theme; thumbs?: React.ReactElement[] };

const NoTimeline: React.FC<{ message: string }> = ({ message }) => (
  <AbsoluteFill style={{ background: '#101418', color: '#eef1f4', fontFamily: 'sans-serif', fontSize: 44, padding: 120,
    alignItems: 'center', justifyContent: 'center', textAlign: 'center' }}>
    {message}
  </AbsoluteFill>
);

const pad = (n: number): string => String(n).padStart(2, '0');
const thumbId = (key: string | null, i: number): string => `Thumb-${(key ?? String(i + 1)).replace(/[^a-zA-Z0-9-]/g, '-')}`;

export const makeRoot = ({ scenes, theme, thumbs = [] }: VideoModule): React.FC => {
  const themed = (node: React.ReactNode) => () => <ThemeProvider theme={theme}>{node}</ThemeProvider>;
  return () => {
    const thumbComps = thumbs.map((el, i) => (
      <Composition key={`t${i}`} id={thumbId(el.key, i)} component={themed(el)} width={W} height={H} fps={FPS} durationInFrames={1} />
    ));
    if (!hasTimeline()) {
      let message = `no timeline for ${LANG} yet`;
      try {
        timeline();
      } catch (e) {
        message = (e as Error).message;
      }
      return (
        <>
          <Composition id="Film" component={() => <NoTimeline message={message} />} width={W} height={H} fps={FPS} durationInFrames={FPS} />
          {thumbComps}
        </>
      );
    }
    const tl = timeline();
    return (
      <>
        <Composition id="Film" component={themed(<Film scenes={scenes} />)} width={W} height={H} fps={tl.fps}
          durationInFrames={Math.max(1, tl.total)} />
        {tl.scenes.map((s, i) => (
          <Composition key={s.id} id={`Scene-${pad(s.id)}`} component={themed(<SceneWithAudio id={s.id} Comp={scenes[i]} />)}
            width={W} height={H} fps={tl.fps} durationInFrames={Math.max(1, s.dur)} />
        ))}
        {thumbComps}
      </>
    );
  };
};
