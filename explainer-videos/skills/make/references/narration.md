# Recording the narration (stage 5)

The narration is recorded with ElevenLabs in the person's own account, one take per scene, and every take is kept.
Each take carries the timing of every character, which the timeline turns into word timings for the cues and the
captions.

## Choosing the voice: the person picks, from samples

An agent cannot hear whether a voice suits a film, and a whole recording in a voice the person then rejects is the
most expensive mistake in the pipeline. So no full recording happens before they choose.

1. List the voices on their account (free):

   ```bash
   uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" narration voices
   ```

2. Pick three to five candidates that fit the brief (accent, age, calm or brisk), and for each further language
   a few that speak it. Offer both female and male voices unless the person said otherwise.
3. Record the same line in each: one sentence from the opening, about 110 characters (about seven seconds, enough
   to judge a voice; at list price about US$0.04 a voice, so three voices cost about US$0.12):

   ```bash
   uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" narration sample <slug> --voice-ids <id1> <id2> <id3> --line "<the first sentence of scene 1>"
   ```

   It prints one line per voice, `Name (id): path`, and the samples go to `_source/narration/samples/` named after
   the voice. Give the person the paths and the voice names, and wait. Note each sample's pace as well: a voice
   that reads well above the style's range suits a `speed:` below 1.0.
4. Put the chosen voice in `video.yaml`: `voice: {id: …, name: …, speed: 1.0}`. If they ask for more options, sample
   again; record nothing else meanwhile.

## Recording

One scene at a time; each call is paid and logged in `spend.md` first, and a take is never overwritten (the next
take number is used):

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" narration record <slug> <scene> --respell
```

- `--respell` sends the script's Pronunciation respellings instead of the written words; the timeline folds them
  back, so captions and cues keep the script's spelling. Use it whenever the Pronunciation section is not empty.
- `--speed 0.95` slows a voice that reads too fast (1.05 speeds it up); set `speed:` in `video.yaml` once a speed
  suits the whole film.
- A take is a whole scene, so rewording one sentence costs a new take of that scene: estimate its characters
  before you offer the change.
- `narration extract <slug>` writes the narration of every scene to a JSON file, which is a quick way to count the
  characters a full pass will cost.

## Checking every take

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" narration check <slug>
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" transcribe <slug>
```

- `narration check` prints, per scene, the take's length, words a minute, mean level and peak, and flags a pace
  outside the style's range (about 140 to 175 words a minute), a take that is too quiet or clips, timings that do
  not cover the text, and a script changed since the take was recorded.
- `transcribe` hears each take with a local speech model (Apple Silicon only) and lists the words that differ from
  the script. Spelling, number-format and split-word differences are normal. A name or a number heard as something
  else is the voice saying it wrong: add a respelling (spell numbers out in words) and record that scene again with
  `--respell`.
- A dense scene can sit a little below the pace range; a scene well above it is hard to follow: record it again at
  a lower speed.
- At most two retakes per scene for the same flaw. After that keep the best take and list the flaw in `report.md`.
- Once the takes are in, add `wpm:` under `voice:` in `video.yaml` with the voice's measured pace, so
  `script check` estimates length from the real voice.

## Pinning takes and building the timeline

The newest take of each scene is used unless you pin another:

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" narration use <slug> <scene> --take <n>
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" timeline <slug>
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" cues check <slug>
```

`timeline` cuts each chosen take at the silences between paragraphs, adds the holds, writes `timeline.json` and
prints each scene's start and length and the film's total. Run it again after every new take or changed hold, then
`cues check`, which lists every phrase the scene code is timed to that is no longer said.

## What to tell the person

Which voice and speed, each scene's pace, the transcript differences worth a listen (with the scene and the
words), what was spent, and that nobody has listened to the full narration yet unless they have.
