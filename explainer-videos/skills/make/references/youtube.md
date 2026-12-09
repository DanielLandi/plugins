# The YouTube package (stage 8)

The package is everything the person pastes or uploads, built and checked against YouTube's rules, in the film's
folder beside `video.mp4` (see `references/finish.md`: one folder per finished film), with a page that lists it all
with Copy buttons. It needs the finished film: run it after `render <slug> final`. The person uploads it themselves:
never upload, publish or schedule anything.

## `youtube.md`: the words, written by you

The video's `youtube.md` has three parts (the template explains each in comments):

- `## Title options`: one `- ` line each, the recommended one first, each at most 100 characters. The title names the
  topic; a hook can follow it ("The Moon is leaving: what every tide costs it").
- `## Description`: two or three sentences in the film's own voice, what it shows and why it is worth the time. Keep
  it under about 3,500 characters: the chapters and credits are added below it, and the whole must stay under 5,000.
- `## Notes on simplifications`: one line per place where the film rounded, simplified, left something out, or drew
  its own inference, with the sources it rests on. When a claim cannot be sourced exactly as worded and the person
  does not want to change the film, the note is how the film stays honest.

Never write `<` or `>` in `youtube.md` or in a source's title in `sources.md`: YouTube refuses angle brackets.
Write "less than", "more than" or "to" instead.

## Building it

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" youtube <slug> all
```

`all` runs `captions`, `description`, `thumbs` and `page` in turn (each can be run alone), into the newest folder
of the language that holds `video.mp4`:

- **Captions**, `captions.srt` and `captions.vtt`, from the narration's own word timings, at most two lines each
  of the style's caption width. They are uploaded beside the film, never burned in, so viewers can switch them off
  and YouTube can translate them.
- **Description** (`description.txt`): your text, then the chapters (one per scene, from the timeline: the first at
  0:00, at least three, each at least ten seconds), then the credits from `_source/credits.json` (every Commons
  picture, generated picture, model and dataset with its author and licence). It checks YouTube's limits first (5,000
  characters, no angle brackets, valid chapters, titles of at most 100 characters) and writes nothing when one is
  broken.
- **Pinned comment** (`pinned-comment.txt`): every source in full, with its link, then the notes on
  simplifications. The person pins it under the video; the description stays short.
- **Thumbnails**: each composition in `thumbs.tsx`, as a 1280×720 JPG under 2 MB (YouTube's limit), in the order of
  `THUMBS`: the first is `thumbnail.jpg`, the others `thumbnail-b.jpg`, `thumbnail-c.jpg` and so on. Their previews,
  at the sizes a viewer meets them (320 and 168 pixels wide), go in `youtube/`.
- **The page**: `youtube/index.html` in the film's folder, offline, with every text and a Copy button, the caption
  files and the thumbnails with their previews (each named with its key from `thumbs.tsx`). Give the person its
  path.

## Credits

`commons get` and `art` write their own credits into `_source/credits.json`. Anything you add by hand (a 3D model,
a dataset, a sound) is one more object in that list, with exactly these keys: the description reads only these,
and a link under any other name is lost.

```json
{"file": "models/sailing-ship.glb", "title": "Sailing ship", "author": "A. Modeller", "licence": "CC0", "source_url": "https://example.org/models/sailing-ship", "kind": "model"}
```

`file` is the path inside `_source`; `kind` is `model`, `dataset`, `sound` or the like. Keep the file valid JSON (a
list of such objects): `youtube description` refuses to run on a broken one rather than drop the credits.

`music` writes no credit, because it makes several beds to compare: once the person has picked the film with music,
add by hand the one bed actually used, as in `{"file": "music/bed-2.mp3", "title": "Music bed", "author": "Lyria 3.5",
"licence": "generated", "source_url": "", "kind": "music"}`.

## Thumbnails

Make three or four candidates the person can compare side by side, and recommend one:

- One subject that still reads at 168 pixels wide, high contrast, few words (the title, or a question the film
  answers). A frame of the film's most striking moment often works best.
- Save frames of the finished film to use as pictures (each `--frame` is a second of the film; they land in
  `_source/images/thumb-frame-<second>.png`):

  ```bash
  uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" youtube <slug> thumbs --frame <seconds> --frame <seconds>
  ```

- Each candidate is one element of `THUMBS` in `thumbs.tsx`, for example `<Thumb key="tide"
  title="The Moon is leaving" kicker="what every tide costs it" image="images/thumb-frame-42.png" />`.
- Put the one you recommend first in `THUMBS`: it becomes `thumbnail.jpg`.
- No brand, logo or real person's face. If the person turns a round down, ask what it should promise and make a
  new round: `thumbs` moves the previous round to the folder's `youtube/earlier-thumbs/`, named by their keys
  (`thumb-<key>.jpg`; a later round replaces a file of the same name there), so the folder and the page hold only
  the current round.
- Thumbnails are 16:9 (the engine renders them at the film's size); `thumbs` refuses any other shape rather than
  stretch it.

## A second language

Each language is its own upload with its own title, description, captions and thumbnails: run the commands with
`--lang <code>` after writing that language's section in `youtube.md` (`## pt-BR` with `### Title options`,
`### Description` and `### Notes on simplifications`), as `references/languages.md` explains. Each goes into that
language's own film folder.

## Handing over

Tell the person: the film folder's path (it holds everything to upload), the page's path, the recommended title and
thumbnail, the film to upload (`video.mp4`, or `video.music.mp4` if they chose the music version), and that every
claim is either sourced in the pinned comment or covered by a note on simplifications. Then stop: the upload is
theirs.
