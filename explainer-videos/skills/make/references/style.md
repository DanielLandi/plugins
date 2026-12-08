# The style file

Each video has a `style.md`: how its narrator sounds and the rules its words follow. `new` copies it from the
plugin's neutral template, or from the person's house style when their project's `config.yaml` names one
(`house_style: styles/house.md`), so a channel's rules carry into every video without being retyped.

## What it holds

```text
pace: 140-175
loudness: -14
caption_chars: 42
narrator: we
```

- `pace`: the range of words a minute a take must fall in (`narration check`), and the basis of `script check`'s
  length estimate until the voice's own pace is measured.
- `loudness`: the film's integrated loudness target in LUFS (YouTube plays most videos at about −14).
- `caption_chars`: the longest caption line.
- `narrator`: the narrator's person: `we` (the film and the viewer, or the makers), `I`, or `none`.
- `## Banned terms`: phrases that must never appear, one per line (a company name, a product, a phrase the person
  dislikes). `names check` looks for them in the narration, the Show lines, every on-screen string in the scene code
  and `youtube.md`.
- `## Banned words`: single words, matched as whole words, the same way.
- `## Numbers`: how figures are written in narration (for example, one to nine in words, 10 and up in digits).
- Anything else the person wants kept is free text under its own heading: palette notes, sourcing rules ("no
  source older than ten years for a statistic"), words to prefer.

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" names check <slug>
```

## Defaults the plugin starts from

These are the plugin's defaults, offered at the brief; the person changes any of them in `style.md` or by saying so.

- **Narration for adults:** dry, plain and conversational, joined sentences rather than runs of fragments, sparse
  understated humour, no classroom jokes. The narrator never talks down.
- **The person picks the voice** from short samples of the same line; it is never chosen for them.
- **Real assets over simple drawn figures:** archive photographs, public models and generated pictures for people,
  vehicles and places; drawings for diagrams and graphs.
- **Claims are challenged, not illustrated:** when the request or a note says something the sources do not, the
  film says what is true and the report says what changed and why.
- **Sources in full in the pinned comment**, the description kept short, notes on simplifications for what was
  rounded or inferred.
- **Captions as files**, never burned in.
- **Music, if any, as a second version** of the film, never forced onto the main one.

When the person states a rule that should hold for all their videos, offer to write it into their house style
(the file `house_style` names) as well as this video's `style.md`.
