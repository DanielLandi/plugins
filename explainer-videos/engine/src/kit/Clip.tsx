// Video made in Blender (`blender <slug> <script> render` writes _source/clips/<name>.mp4 and adds it to the video's
// clips.json). While no such clip is listed the `fallback` drawing is shown instead.
//
// When a clip follows the narration it can be rendered once per language as <name>-<lang>. Scene code always uses
// <name>; building in that language picks <name>-<lang> if clips.json has it. hasClip, clipFrames and clipName all
// refer to the file actually chosen.
import React from 'react';
import { Freeze, OffthreadVideo, Sequence, staticFile } from 'remotion';
import { CLIPS } from '@ev/video-data';
import { IS_PRIMARY, LANG } from './lang';
import { Box, H, W } from './theme';

export type ClipEntry = { frames: number; w: number; h: number };
const clips = CLIPS as Record<string, ClipEntry>;

/** The clip that plays for this name in the language being built. */
export const clipName = (name: string): string => (!IS_PRIMARY && `${name}-${LANG}` in clips ? `${name}-${LANG}` : name);
export const hasClip = (name: string): boolean => clipName(name) in clips;
export const clipFrames = (name: string): number => clips[clipName(name)]?.frames ?? 0;
/** The speed at which a clip that starts at `from` plays its last frame by frame `to` (1 when it is long enough). */
export const rateToLast = (name: string, from: number, to: number): number =>
  Math.min(1, (clipFrames(name) - 1) / Math.max(1, to - from));

export const Clip: React.FC<{
  name: string;
  from: number; // the scene frame where the clip starts
  fallback?: React.ReactNode; // shown when clips.json has no such clip
  rateToLast?: number; // a scene frame: slow the clip down so that its last frame plays then (never sped up)
  rate?: number; // playback speed, when not set by rateToLast
  hold?: boolean; // after its last frame, keep that frame on screen
  box?: Box; // its rectangle; the full frame when left out
  startAt?: number; // frames trimmed from the clip's start
  frames?: number; // a limit on how many frames play; all of them when left out
  opacity?: number;
  radius?: number;
}> = ({ name, from, fallback = null, rateToLast: until, rate: given = 1, hold = false, box = { x: 0, y: 0, w: W, h: H },
  startAt = 0, frames, opacity = 1, radius = 0 }) => {
  if (!hasClip(name)) return <>{fallback}</>;
  const rate = until === undefined ? given : rateToLast(name, from, until);
  const n = Math.max(1, Math.min(frames ?? Infinity, Math.ceil((clipFrames(name) - startAt) / rate)));
  const seq = (
    <Sequence from={from} durationInFrames={n} layout="none">
      <OffthreadVideo
        src={staticFile(`clips/${clipName(name)}.mp4`)}
        trimBefore={startAt}
        muted
        {...(rate === 1 ? {} : { playbackRate: rate })}
        style={{ position: 'absolute', left: box.x, top: box.y, width: box.w, height: box.h, objectFit: 'cover', opacity, borderRadius: radius }}
      />
    </Sequence>
  );
  return hold ? <Freeze frame={from + n - 1} active={(f) => f >= from + n}>{seq}</Freeze> : seq;
};
