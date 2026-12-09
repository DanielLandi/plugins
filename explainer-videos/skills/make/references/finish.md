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

- `render <slug> audio` redoes only the loudness pass on the last render (after a change of target), without
  rendering the picture again. Over the published film it needs `--replace` (or the round's `--as <name>`).
- `measure <file>` prints any file's length, loudness and true peak; `measure <slug>` (with `--lang` and `--as`)
  measures the newest finished film.
- The film's length should equal the timeline's total; a large difference means a scene failed to render.

## One folder per finished film

Every final render goes into its own folder in the results folder (`where <slug>` prints the newest one of each
language), and everything about that film goes in it under the same names every time:

| File | What |
|---|---|
| `video.mp4` | the film the person uploads |
| `video.music.mp4` | the same film with a music bed, when one is chosen |
| `<name>.mp4` | a round rendered with `--as <name>` (and its `<name>.music.mp4`) |
| `captions.srt`, `captions.vtt` | the captions (`youtube … captions`) |
| `description.txt`, `pinned-comment.txt` | the text to paste and the comment to pin |
| `thumbnail.jpg`, `thumbnail-b.jpg`, … | the thumbnails, the recommended one first |
| `youtube/` | the copy page (`index.html`), the thumbnails' previews, `earlier-thumbs/` |

The folder is named `<date>_<language>_<voice>_<tag>`, as in `2026-12-08_pt-BR_Lucas_casual`:

- **date**: the local date of the final render. A final rendered on another day goes to a new folder, and the
  earlier folders are left as they were.
- **language**: the language's code from `languages:`.
- **voice**: the narrator's name: `name:` under `voice:` in `video.yaml`, without the library's description
  ("Sarah - Mature, Reassuring" gives `Sarah`). A language narrated by another voice names it in its own settings
  (below); `render … final` refuses when that language's takes were recorded with another voice and no name is
  given, so a folder never names the wrong narrator.
- **tag**: an optional short word that tells cuts apart (`casual`, `short`); with no tag the name ends at the voice,
  as in `2026-12-08_pt-BR_Lucas`.

Spaces become hyphens and anything but letters, digits and hyphens is dropped. A language's own settings go under
`films:` in `video.yaml`:

```yaml
films:
  pt-BR: {voice: Lucas, tag: casual}
```

Every other command finds the newest folder of the language whose voice and tag match `video.yaml` and that holds
the film it needs: `render … music`, `audio` and `sheets` (with the same `--as <name>` as the film they go with),
`youtube …`, `transcribe-film` and `measure <slug>` (both default to that `video.mp4`), and the notes page (the
newest film of the language in any folder, or a rough cut). After changing the tag or the voice's name in
`video.yaml`, render the final again: the earlier folders keep their names.

## Publishing safely

`video.mp4` is the file the person uploads, and `youtube <slug> thumbs --frame` and `render <slug> music` without
`--as` read it. An approved file is never overwritten: `render … final`, `audio` and `music` refuse to write over a
published film or music film (`video.mp4` and `video.music.mp4` in any film folder, whatever `--as` name leads
there), and only `--replace` overwrites it (use it only when the person said to replace that file, never to get
past the refusal). Every render writes `<name>.part.mp4` first and takes the name only when it succeeded, so a
failed render leaves the earlier file as it was.

A final rendered on a later day goes to a new folder and needs nothing more. On the **same day** a new version is
rendered under its own name, as in `render <slug> final --as round-3`, into the same folder, and when the person
approves it the old file is moved aside before the new one takes the name:

1. In the film folder, rename `video.mp4` to `video.v<n>.mp4`, with `n` the next free number, and its
   `video.music.mp4` to `video.v<n>.music.mp4` if there is one. Nothing is deleted.
2. Rename the approved round's `round-3.mp4` (and `.music.mp4`) to `video.mp4` (and `video.music.mp4`).

A round rendered with `--as` on a later day sits alone in that day's folder until it is approved: then rename it
to `video.mp4` there. Do the renames with your file tools, and list them in `report.md`. Then build the YouTube
package again (`youtube <slug> all`), so it sits beside the approved film.

## Videos made before 0.2.0

A video finished with an earlier version has its films directly in the results folder (`<slug>.mp4`,
`<slug>.<code>.mp4`) and its package in `youtube/`. Every command still reads and writes that layout until the
video gets a film folder; a new final render makes one and leaves the old files alone. To move an old video into
film folders:

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" tidy <slug>
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" tidy <slug> --apply
```

The first lists the moves and changes nothing; `--apply` makes them. Each language's files go to one folder dated
by its film's last change, named with the voice and tag `video.yaml` gives now: `<slug>.mp4` becomes `video.mp4`,
`<slug>.v<n>.mp4` becomes `video.v<n>.mp4`, other rounds keep their names, `pinned.txt` becomes
`pinned-comment.txt` and the thumbnails become `thumbnail.jpg`, `thumbnail-b.jpg` … in the order of their keys. It
only moves, never over an existing file (it lists what it left), keeps rough cuts and `_source/` where they are,
and logs every move in `MOVES.md` in the results folder. Afterwards run `youtube <slug> page` (and `--lang` for
each other language) for each folder's copy page.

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
  as the film it goes under, if any, and writes `video.music.mp4` (or `<name>.music.mp4`) beside it: the bed
  skips its opening silence and its ending, loops with crossfades, sits well under the voice, rises where nobody
  speaks for a few seconds (eased in and out), and ends in the same limiter. Measure each version and give the
  person the files to compare.

## Hearing the film against the script

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" transcribe-film <slug>
```

It transcribes the finished film (the newest `video.mp4` of the language; give a file after `<slug>` to hear
another) and compares it with the whole script: the counts of words written and heard,
and every difference. Expect numbers, names and spellings. Anything else (a missing word, a different word) is
listened to at its time in the film, and either explained in `report.md` or fixed with a new take.

## What to give the person

The film folder's path, its length, loudness and true peak, the music versions with their measurements, the transcript
result, what was spent in all against the cap, and what nobody has done yet (watched it through, listened to it
through). A second language now follows `references/languages.md`.
