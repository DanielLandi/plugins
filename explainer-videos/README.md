# explainer-videos

Turn a topic into a researched, sourced, narrated explainer video with Claude Code. You get a script in your wording
with chapters, scenes drawn in Remotion and (optionally) Blender, ElevenLabs narration, an optional second language,
and a YouTube package: captions, description with chapters and credits, a pinned comment with every source,
thumbnail candidates. You approve every stage, and nothing is ever uploaded: you upload it yourself.

> **Licences to know first.** The videos are rendered with [Remotion](https://www.remotion.dev). Remotion is free
> for individuals and companies of up to 3 people; larger companies need a Remotion company licence
> ([remotion.dev/license](https://www.remotion.dev/license)). The licence is between you and Remotion. Narration
> and music are made in your own ElevenLabs and Gemini accounts under their terms. The plugin itself is MIT; see
> [THIRD_PARTY_NOTICES.md](./THIRD_PARTY_NOTICES.md).

## Made with this plugin

Educational explainer films on higher derivatives of motion, published on YouTube:

|   |   |   |
|---|---|---|
| <a href="https://www.youtube.com/watch?v=oRii_3jSc7A"><img src="https://img.youtube.com/vi/oRii_3jSc7A/mqdefault.jpg" width="320" alt="Jerk, Snap, Crackle, Pop: the ladder of cause and effect"></a><br>[Jerk, Snap, Crackle, Pop: the ladder of cause and effect (English)](https://www.youtube.com/watch?v=oRii_3jSc7A) | <a href="https://www.youtube.com/watch?v=iKs0uBFwxw8&t=213s"><img src="https://img.youtube.com/vi/iKs0uBFwxw8/mqdefault.jpg" width="320" alt="Jerk, Snap, Crackle, Pop: a escada de causa e efeito"></a><br>[Jerk, Snap, Crackle, Pop: a escada de causa e efeito (Portuguese)](https://www.youtube.com/watch?v=iKs0uBFwxw8&t=213s) | <a href="https://youtu.be/dW6x6bS94Dc"><img src="https://img.youtube.com/vi/dW6x6bS94Dc/mqdefault.jpg" width="320" alt="Jerk, Snap, Crackle, Pop: a escada de causa e efeito"></a><br>[Jerk, Snap, Crackle, Pop: a escada de causa e efeito (Portuguese, simpler telling)](https://youtu.be/dW6x6bS94Dc) |

## Install

```
/plugin marketplace add DanielLandi/plugins
/plugin install explainer-videos@daniellandi
```

Then ask Claude to make an explainer; the `setup` skill runs first on a new computer.

## Requirements

- macOS (the only tested system), [Node.js](https://nodejs.org) 20 or newer, [uv](https://docs.astral.sh/uv/) and
  ffmpeg (`brew install ffmpeg`).
- [Blender](https://www.blender.org), only if you want 3D clips. Checking takes against the script uses
  mlx-whisper, which needs Apple Silicon; uv fetches it when first needed.
- An ElevenLabs API key (narration) and a Gemini API key (generated pictures and music beds), both in your own
  accounts. `doctor` checks all of this.

## Keys and spending

Keys are read from the environment, then from the `keys_file` your explainers folder names, then from
`~/.explainer-videos/keys.env`. The `setup` skill saves them from your clipboard (`keys paste`) so they never
appear in the chat, and the plugin never prints one.

You set a spending cap for each video at the brief. Every paid call (voice samples, narration takes, pictures,
music beds) writes its line to the video's `spend.md` before it runs, and a failed call counts as charged. A call
that would pass the cap is refused. `spend` prints the total. Nothing paid runs before the gate that approved it.

## The eight stages

| # | Stage | What you get | Your gate |
|---|---|---|---|
| 1 | Brief | your request word for word, audience, length, languages, cap, style | approve the brief and cap |
| 2 | Research | `sources.md`: each source opened and read, supporting quotes, a "Not verified" list | none |
| 3 | Script | `script.md`: hook, parts, scenes with narration and sources | approve sources and script |
| 4 | Visual plan | what each scene shows, the tool for it, paid items priced | approve plan and spend |
| 5 | Recording | voice samples, then one take per scene, checked for pace, level and words | pick the voice |
| 6 | Build | scenes timed to the narration, a rough cut, a notes page | leave notes until ready |
| 7 | Finish | final render, loudness, optional music bed versions, optional second language | approve the final |
| 8 | YouTube package | captions, description, pinned comment, thumbnails, a copy page | none: you upload it |

Between gates Claude decides and records each decision in `report.md` ("Decided without you", with what it costs
if wrong). A video resumes from its files, so you can stop and come back.

## Skills

- `make`: the whole pipeline above, and resuming an unfinished video.
- `research`: stage 2 alone: find and read sources, correct claims, list what could not be verified.
- `setup`: once per computer: `doctor`, the explainers folder, the engine install, the keys.

All of them call one command line: `uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" <command>`
(`--help` lists the commands).

## Where things go

Your video's documents and scene code live in your explainers folder; its results in `~/Movies/Explainers/<slug>/`:
rough cuts, every paid or downloaded file and `credits.json` in its `_source/` folder, and one folder per finished
film with everything about that film inside, under the same names every time:

```text
2026-12-08_pt-BR_Lucas_casual/     <render date>_<language>_<voice>_<tag> (the tag is optional)
  video.mp4                        the film to upload
  video.music.mp4                  the same film with a music bed, if you chose one
  captions.srt, captions.vtt
  description.txt, pinned-comment.txt
  thumbnail.jpg                    the recommended thumbnail; thumbnail-b.jpg, thumbnail-c.jpg … the others
  youtube/                         the copy page (index.html) and the thumbnails' previews
```

A final rendered on another day gets a new folder; earlier ones are never touched. A language's own narrator name
and tag go in `video.yaml`, as `films: {pt-BR: {voice: Lucas, tag: casual}}`. Videos made before 0.2.0 keep their
flat layout and keep working; `tidy <slug> --apply` moves one into film folders (moves only, logged in `MOVES.md`).
Takes, pictures and beds are never overwritten. The engine is installed in
`~/Library/Application Support/explainer-videos/`. Nothing is written into the plugin folder. `where <slug>` prints
all four folders and each language's newest film folder.

## Sample

[`examples/sample/`](./examples/sample) is the text and scene code of a one-minute "Why the sky is blue" video:
brief, sources, script, plan, report, spend, style, scenes and a Blender script. The media is not shipped. The
pictures and takes are re-fetched or re-generated (`commons get`, `art`, `narration record`), and `credits.json` is
rebuilt by `commons get` and `art`.

## Contributing

From the repository root, `uv run pytest -q` runs the tests. The engine tests need the engine installed
(`doctor`) and run with `uv run pytest -m engine -q`. A change that teachers or viewers would notice bumps the
version in `plugin.json`, the marketplace entry and `scripts/explainer/__init__.py`. Keep the plugin free of
personal names, home paths and keys; `tests/explainer-videos/test_ev_privacy.py` checks this.
