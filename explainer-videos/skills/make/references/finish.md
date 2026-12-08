# Finishing (stage 7)

The finish makes the file that will be published: full size, loudness to the target, optionally a music bed, and a
last check that the film says what the script says.

## Checks first

Every check below passes before the final render (for a film in one language, see the note on `strings check`):

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" sources check <slug>
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" names check <slug>
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" numbers check <slug>
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" cues check <slug>
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" strings check <slug>
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" typecheck <slug>
```

`strings check` lists every on-screen string not wrapped in `t()`, `tr()` or `same()` and exits with an error
when it finds one, whatever the number of languages. A film in **one language** does not need its strings wrapped:
there it adds "(one language: these matter once you add a second)" to its count, its failure does not block the
final render, and you record the count in `report.md` as the size of the job if a second language is ever added.
With two or more languages it must print 0.

## The final render

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" render <slug> final
```

It renders 1920×1080 at 30 frames a second, then sets the loudness in two passes to the style's target (−14 LUFS
by default) with a limiter that keeps the true peak at or below −1.5 dBTP, and prints the result and the contact
sheets. Look at every sheet.

The published name is `<slug>.mp4` (`<slug>.<code>.mp4` for another language): it is the file the person uploads,
and `youtube <slug> thumbs --frame` and `render <slug> music` without `--as` read it. An approved file there is
never overwritten: `render … final`, `audio` and `music` refuse to write over a published film or music film
(whatever `--as` name leads there), and only `--replace` overwrites it (use it only when the person said to replace
that file, never to get past the refusal). Every render writes `<name>.part.mp4` first and takes the name only when
it succeeded, so a failed render leaves the earlier file as it was. So once a `<slug>.mp4` has been approved, a new
version is rendered under its own name, as in `render <slug> final --as <slug>-round-3`, and when the person
approves it the old file is moved aside before the new one takes the name:

1. In the results folder (`where <slug>`), rename `<slug>.mp4` to `<slug>.v<n>.mp4`, with `n` the next free
   number, and its `<slug>.music.mp4` to `<slug>.v<n>.music.mp4` if there is one. Nothing is deleted.
2. Rename the approved round's `<slug>-round-3.mp4` (and `.music.mp4`) to `<slug>.mp4` (and `<slug>.music.mp4`).

For another language the same steps take its code before `.mp4`: `<slug>.<code>.mp4` becomes
`<slug>.v<n>.<code>.mp4` (and `.music.mp4` likewise), and `<slug>-round-3.<code>.mp4` becomes `<slug>.<code>.mp4`.
Do the renames with your file tools, and list both in `report.md`.

- `render <slug> audio` redoes only the loudness pass on the last render (after a change of target), without
  rendering the picture again. Over the published film it needs `--replace` (or the round's `--as <name>`).
- `measure <file>` prints any file's length, loudness and true peak.
- The film's length should equal the timeline's total; a large difference means a scene failed to render.

## Music (optional, a second file)

The voice-only film is the main file; a version with a quiet music bed is offered beside it for the person to
compare, because nobody can judge a bed from a description.

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" music <slug> 1 "calm ambient bed, soft strings and piano, steady level, no percussion, nothing that competes with speech"
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" render <slug> music <bed>
```

- `music` (paid) makes `_source/music/bed-<n>.mp3`; make two or three beds with different prompts to compare, each
  under a new number. A service can refuse a prompt; the failed call still counts as spent, so change the prompt
  rather than retrying it unchanged.
- `render … music` takes the bed's full path (`where <slug>` prints the source folder) and the same `--as <name>`
  as the film it goes under, if any, and writes `<name>.music.mp4`: the bed skips its opening silence and its
  ending, loops with crossfades, sits well under the voice, rises where nobody speaks for a few seconds (eased in
  and out), and ends in the same limiter. Measure each version and give the person the files to compare.

## Hearing the film against the script

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" transcribe-film <slug> <film>
```

It transcribes the finished film and compares it with the whole script: the counts of words written and heard,
and every difference. Expect numbers, names and spellings. Anything else (a missing word, a different word) is
listened to at its time in the film, and either explained in `report.md` or fixed with a new take.

## What to give the person

The film's path, its length, loudness and true peak, the music versions with their measurements, the transcript
result, what was spent in all against the cap, and what nobody has done yet (watched it through, listened to it
through). A second language now follows `references/languages.md`.
