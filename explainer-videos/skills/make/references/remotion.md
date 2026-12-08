# Scene code with the kit (stage 6)

The film is a Remotion project the plugin keeps in its engine. A video's folder holds only its own code: one
component per scene, its theme and its own parts. Everything shared comes from `@ev/kit`.

## The files

- `scenes/S01.tsx`, `scenes/S02.tsx`… one per scene, named by the scene's number. Helpers a scene alone uses go in
  `scenes/s03/` (lower case), next to it. `cues check` and `stills --cues` read the cue calls in both places.
- `scenes/index.ts`: `SCENES`, the components in the script's order (`SCENES[i]` draws scene `i + 1`).
- `theme.ts`: the palette, fonts and type sizes, from the kit's neutral default (`defineTheme`).
- `parts.tsx`: drawings several scenes share (a recurring diagram, a label style).
- `thumbs.tsx`: the thumbnail compositions (`references/youtube.md`).
- `holds/sNN.json`: extra silence in scene NN (below).

## Timing to the words, never to seconds

Each scene's length comes from its narration, so pictures are timed to phrases, never to hard-coded seconds; a
retake or a second language then re-times them by itself.

```tsx
import React from 'react';
import { Scene, Shot, Say, Formula, cue, cueEnd, sceneDur, img } from '@ev/kit';

const ID = 2;
const LAW = 'F \\propto 1/r^2'; // numbers-ok (a formula, not a figure in the on-screen table)

export const S02: React.FC = () => (
  <Scene id={ID}>
    <Shot src={img('images/Harbour_at_low_tide.jpg')} from={0} to={cue(ID, 'tugs the Moon forward')} zoom={[1, 1.08]} />
    <Say x={160} y={820} from={cue(ID, 'about 3.8 centimetres')} to={sceneDur(ID)}>3.8 cm a year</Say>
    <Formula tex={LAW} y={300} from={cueEnd(ID, 'a wider orbit')} />
  </Scene>
);
```

- `cue(ID, 'phrase')` is the frame (from the scene's start) at which the phrase starts; `cueEnd(ID, 'phrase')` the
  frame at which it has just been said. A third argument picks the nth time the phrase is said. `para(ID, n)` gives
  a paragraph's `start` and `end`; `sceneDur(ID)` the scene's length in frames.
- Choose phrases said once in the scene and distinctive enough to survive small rewording.
- Pictures from the source folder go through `img()` with their path inside `_source`: `images/…` (Commons),
  `generated/<name>.take-1.png` (`art`), Blender clips through `<Clip>`.

## Holds: time to look, without re-recording

The recording is cut at the silences between paragraphs. `holds/sNN.json` adds silence: `lead` before the first
word, `after` a paragraph (1 is the first), `tail` after the last word, all in seconds. Use it for a reveal, a
replay or a part card. Run `timeline` again after changing a hold.

```json
{"lead": 0.4, "after": {"2": 1.5}, "tail": 1.0}
```

## The kit

- **Animation helpers:** `prog(f, at, dur)` (0 to 1, eased), `span(f, from, to, fade)` (fade in, hold, fade out),
  `keys(f, [[frame, value], …])`, `mix(a, b, t)`, `pulse(f, period)`.
- **Shell:** `Scene` (background and fades), `Svg`, `Txt`, `LowerThird` (a caption bar for a credit or a name),
  `Arrow`.
- **Parts:** `Say` (text that fades in and out), `Chip` (a small label), `Stamp`, `Spoken` (the narration's words
  lit as they are said; both take `font` for a typeface of their own, such as a typed page), `Photo` (an archive
  picture with a slow push-in and an optional caption), `Shot` (a full-frame picture with zoom, focus, pan, dim and
  blur), `Title` (a part card), `Glow`, `Cut` (a transparent 3D still), `Tex` and `Formula` (typeset maths with
  KaTeX), `Thumb`.
- **Clips:** `Clip` plays a Blender clip with `fallback` drawn while the clip does not exist yet. When a scene
  outlasts its clip (after a slower retake, or in a longer language), use `rateToLast` to slow the clip so its last
  frame lands on a cue, or `hold` to keep its last frame, rather than leaving an empty frame.
- **Languages:** `t({...})`, `tr(primary, second)`, `same(s)`, `byLang({...})`, `num(x)` (`references/languages.md`).

Film-specific drawings stay in the video's folder; the kit is never edited from a video.

## Numbers in code

`numbers check` reads the scene code too, both string literals and the text between JSX tags: a figure shown on
screen must be in the script's on-screen table. SVG geometry (`d`, `points`, `viewBox`, dash patterns) and `${…}`
expressions are skipped. Coordinates and sizes are not on-screen text; a line whose literals are not figures for the
viewer can end with `// numbers-ok` (inside JSX: `{/* // numbers-ok */}`).

## Curves that make a claim

Compute them: a rate of change is worked out from the function itself (in closed form where there is one), a
measured series is drawn from its data file, and the 2D drawing and any Blender shot of the same thing read the
same data, so they always agree.

## The loop for each scene

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" typecheck <slug>
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" cues check <slug> <scene>
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" stills <slug> <scene> --cues
```

`stills --cues` renders one still just after every phrase the scene is timed to, four to a sheet, into the work
folder; `--every 30` adds one a second. Look at every sheet (`references/review.md`) instead of watching renders.
`studio <slug>` opens Remotion Studio for the person if they want to scrub a scene. Each command reads the
video's files when it starts, so a picture or take added while Studio is open shows once Studio is started again.
When something in `_source` is a link, the commands serve a copy of `_source` from the work folder; otherwise Studio
serves `_source` itself, so nobody should drop or delete files through Studio's file panel. The engine keeps a build
cache for each video folder in `node_modules/.cache/webpack` of its install folder (`doctor` prints the folder); it
is never pruned, and deleting that folder is safe: the next build makes what it needs again.
