# Report: Why the sky is blue

Stage: 8. YouTube package
Waiting for: the person to watch the final film and upload it (nothing after this gate)

## 2026-12-07, round 1: brief, research, script, plan, voice samples

### What was made
- `brief.md`: a 1-minute film for curious adults, English only, the plugin's neutral style, cap US$3.00.
- `sources.md`: four sources, each opened and read: Rayleigh's 1871 paper (public-domain reprint on the Internet
  Archive), Wikipedia's "Rayleigh scattering" (CC BY-SA), and two US government pages (National Weather Service,
  NOAA NESDIS), public domain.
- `script.md`: three scenes, 160 words, about 1.0 minute at the style's pace; chapters "White light, blue sky",
  "Air that prefers blue", "Why not violet, and why sunsets are red".
- `youtube.md`: three title options, a description, four notes on simplifications.
- `plan.md`: per-scene visuals (Commons CC0 and public-domain pictures, one Blender shot of a slab of air, Remotion
  drawings, at most two generated pictures plus one retake each), priced against the cap: worst case US$1.34.
- Three voice samples of the opening line, in `_source/narration/samples/` of the results folder.

### Checks
- `sources check`: clean. `script check`: 160 words, about 1.0 min at pace, 3 scenes, no problems.
- `names check`: clean. `numbers check`: clean.

### Corrections and claims checked
- The topic carries the usual myths; none is in the film. The sky does not reflect the sea; the main scatterers
  are the air's own molecules, not dust or droplets ([S2], [S3]); violet is scattered more than blue, and the sky
  looks blue because sunlight holds less violet and the eye is less sensitive to it ([S2], [S3], [S4]).
- Rayleigh's 1871 paper credited "small suspended particles"; the molecules came in 1899 ([S2]). The film names
  Rayleigh and 1871 for the inverse fourth power law only, which the 1871 paper states.
- "Sixteen times for half the wavelength" is the film's own arithmetic from the inverse fourth power (in the notes
  on simplifications); real red and violet are about 750 and 400 nm, not exactly a factor of two.
- Not verified: nothing.

### Spend
This round: three voice samples (see `spend.md`).

### Not checked
- Nobody has listened to the samples yet; the voice is the person's pick.
- No picture has been downloaded or generated, and no scene is built. The Commons pictures are named from search
  results (title and licence); whether the sunset candidates show a low Sun is checked at the build.

### Decided without you
Each gate below was passed by the builder standing in for the person, as the sample's brief allows. The voice was
not decided.

1. **Brief approved (gate 1).** 1 minute, curious adults, English only, neutral style, cap US$3.00, as requested.
   Added to `style.md`: banned terms "reflection of the ocean" and "reflects the ocean", banned word "basically",
   and a numbers rule (one to nine in words in the narration, digits on screen). If wrong: edit `style.md`; free.
2. **Sources and script approved (gate 3).** 160 words rather than 150, so the film runs about 62 s with holds; the
   third scene carries both "why not violet" and the sunset, since a fourth scene would push chapters under ten
   seconds. The third reason for "not violet" (some violet absorbed high in the atmosphere, [S4]) is left to the
   notes on simplifications. If wrong: rewording before recording is free; after recording, one retake per touched
   scene (US$0.07 to 0.10).
3. **Plan and its spend approved (gate 4).** Worst case US$1.34 of US$3.00, with one full narration pass held back.
   One Blender shot only, with a 2D fallback; one generated picture for the hook's foreground (a person seen from
   behind, no face), a second only if no Commons sunset works. If wrong: dropping `sky-gazer` saves US$0.07; a
   second Blender shot costs time, not money.
4. **Voice candidates.** Three account voices that suit a dry, adult, clear explainer and that no earlier film of
   the person's used or sampled: Sarah (female, American, mature), Charlie (male, Australian, deep), River
   (neutral, American, relaxed and informative). The sample line is the opening paragraph only (110 characters),
   to keep the samples near US$0.10. If wrong: three more samples cost about US$0.12.

## 2026-12-07, round 2: the voice, recording

### The person's decision
- **Voice: Sarah** (`EXAVITQu4vr4xnSDxMaL`), picked by the person from the three samples. Recorded in `video.yaml`.

### Decided without you
5. **Speed 0.9.** The samples ran about 195 words a minute against the style's 140-175, so `speed: 0.9` is set in
   `video.yaml` for every take. If wrong: one retake per scene at another speed (US$0.26 for all three).

### Recording
- Takes: scene 1 take 1 (16.6 s, 163 wpm), scene 2 take 2 (22.8 s, 161 wpm), scene 3 take 2 (20.9 s, 161 wpm),
  at speed 0.9; levels about -16 dB mean, peaks above -1.8 dB. `transcribe`: only "colour/color" differs.
- Pinned with `narration use`; `video.yaml` gets `wpm: 162`. `timeline`: 1957 frames, 1:05.2.

### Decided without you (round 2)
6. **Scene 2 reworded and recorded again.** Take 1 said "Halve the wavelength", which the transcript heard as
   "have", and so might a listener (the two words sound alike in American English). The line is now "Cut the
   wavelength in half". Cost US$0.10. If wrong: the old take 1 is kept; pin it back with `narration use`.
7. **Scene 3 recorded again at speed 0.85.** Take 1 ran 180 words a minute, above the style's 175. Cost US$0.09.
8. **Pictures.** The Grand Canyon candidate was dropped (no low Sun in frame); the Juan Griego sunset is used, so
   `low-sun` was never generated. One generated picture, `sky-gazer` (US$0.07), a person seen from behind, no face.
9. **Music.** One Lyria bed (US$0.08), prompt "calm ambient bed, soft synth pads and light piano, open and airy
   like a clear sky, steady level, no percussion, nothing that competes with speech", as `sky-blue.music.mp4`.
   The voice-only film stays the main file.
10. **Thumbnails.** Two: `main` (the person in the grass) and `limb` (the Earth's edge from orbit). Recommended:
    `limb`, whose title sits cleanly on the black of space.

## 2026-12-07, round 3: build, review, finish, YouTube package

### What was made
- Scenes 1-3 in Remotion (`scenes/S01.tsx`..`S03.tsx`, `parts.tsx`, `theme.ts`), the Blender shot `slab`
  (300 frames, a white beam through a slab of air, blue and violet light scattering out, the beam leaving warm),
  `thumbs.tsx` with two thumbnails.
- `sky-blue.rough.mp4` (half size), then `sky-blue.mp4` and `sky-blue.music.mp4` in the results folder;
  the YouTube package in its `youtube/` folder (captions, description with chapters and credits, pinned comment
  with every source and the notes on simplifications, three-size thumbnails, the copy page).

### Checks
- `sources`, `names`, `numbers`, `cues` check: clean. `typecheck`: clean. `strings check`: 26 strings not ready
  for translation (one language, so they only matter for a second one).
- `stills --cues` for every scene, looked at after each change; the rough and final contact sheets looked at.
- `measure`: `sky-blue.mp4` 1:05.24, -14.0 LUFS, true peak -2.0 dBTP; `sky-blue.music.mp4` the same.
- `transcribe-film`: 162 of 162 words, differences only in spelling ("colour") and number form ("sixteen").

### Review of the rough cut against the brief (the builder, standing in for the person)
| Note | Cause | Change |
|---|---|---|
| Scene 1: the arrows of skylight started on the grass | they were drawn in frame space, outside the zooming picture | drawn inside the picture, from the sky's half circle only |
| Scene 2: the held last frame of the Blender clip showed round the diagram panel | the clip holds under the panel | a full-frame fade to the background under the panel |
| Scene 2: "Lord Rayleigh, 1871" sat across the panel's edge | a lower third at a fixed height | a caption under the formula |
| Scene 3: the inset's labels touched its edge and the noon line | the Earth was drawn too low in the inset | the Earth, rays and labels moved up and apart |
| Scene 3: the closing words were hard to read on the bright photo | plain text on the photograph | set on a chip |
The brief holds: a hook in the first sentence over three quick pictures, the mechanism, why not violet, the
sunset; no myth shown; one simple formula.

### Spend
This round: US$0.07 (one picture), US$0.08 (one music bed). Running total for the film: **US$0.72 of the US$3.00
cap** (samples 0.12, takes 0.45, picture 0.07, music bed 0.08). See `spend.md`.

### Not checked
- Nobody has watched the film in motion at full speed or listened to it end to end with the music bed; the
  checks above are stills, contact sheets, loudness and a speech-model transcript.
- The music bed's level under the voice was measured only as the whole film's loudness.
