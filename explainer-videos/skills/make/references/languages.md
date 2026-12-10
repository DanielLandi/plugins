# A second language (and more)

A video can have any number of languages, listed by code in `video.yaml`, the primary first:
`languages: [en, pt-BR]`. Each further language is its own recording, timeline and film, built from the same scene
code, and its own YouTube upload. Add it after the primary film is approved, so the translation follows the final
wording.

## Files per language

| What | Primary | Another language (`pt-BR` here) |
|---|---|---|
| Script | `script.md` | `script.pt-BR.md` |
| Takes | `_source/narration/` | `_source/narration/pt-BR/` |
| Timeline | `timeline.json` | `timeline.pt-BR.json` |
| Cue phrases | in the scene code | `cues.pt-BR.json`, mapping each phrase |
| Holds | `holds/sNN.json` | `holds/pt-BR/sNN.json` (when it needs its own) |
| Blender clips | `<name>.mp4` | `<name>-pt-BR.mp4` |
| Film folder | `<date>_en_<voice>[_<tag>]/` | `<date>_pt-BR_<voice>[_<tag>]/` |

## Translating the script

- Same scenes, same numbers, **the same paragraphs in each scene** (one `> ` line for each of the primary's): the
  cue table and the checks pair them up. Headings may be in the language (`## Cena 2. Título`), and so may the
  on-screen table's heading, as long as its last column still holds the `[S#]` sources.
- Translate for the ear, not word for word: an idiom translated literally sounds wrong to a native listener (a
  phrase like "it costs an arm and a leg" can come out as a story about limbs). When in doubt, offer the
  person two wordings.
- Numbers, units and dates take the language's form (decimal comma, date order); keep proper names as they are.
- Give the language its own Pronunciation section.
- **A person who speaks the language reads the translation before it is recorded.** Recording is paid; reading is
  not. Until then, say in `report.md` that nobody has read it.

## Recording and timing

Sample voices in that language first (the person picks again; a multilingual voice they already like may work),
then record, check and time with `--lang`. A voice other than `video.yaml`'s is given with `--voice <id>` on each
`narration record`; put its name under the language's `films:` settings, as in
`films: {pt-BR: {voice: Lucas}}`, so the film's folder names it (`render … final` asks for it otherwise):

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" narration record <slug> <scene> --lang pt-BR --respell
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" narration check <slug> --lang pt-BR
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" timeline <slug> --lang pt-BR
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" cues check <slug> --lang pt-BR
```

The scene code names the primary language's phrases. `cues.pt-BR.json` maps each one, per scene, to the phrase
said at the same moment in the other language (`#2` for a second occurrence, `end:` for a `cueEnd`):

```json
{
  "2": {
    "tugs the Moon forward": "puxa a Lua para a frente",
    "about 3.8 centimetres": "cerca de 3,8 centímetros",
    "end:a wider orbit": "uma órbita mais larga"
  }
}
```

`cues check --lang` lists a phrase as MISSING when the table lacks it, when the mapped phrase is not said, or when
it is in a different paragraph, and as LOOK when it sits at a very different place in its paragraph (word order
differs between languages: check it marks the same moment).

## Words on screen

Every string a viewer reads goes through the kit's language helpers:

- `t({en: 'distance', 'pt-BR': 'distância'})` for any number of languages, or `tr('distance', 'distância')` for two;
- `same('CO₂')` for a string that is the same in every language on purpose (a name, a symbol);
- `num(3.8)` writes a number the language's way ("3.8" or "3,8"); `byLang({en: 320, 'pt-BR': 380})` picks a
  non-text value, such as a box wide enough for the longer words.

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" strings check <slug>
```

lists every on-screen string not wrapped yet, and every `t()` missing one of the video's languages.

## Things that break in a second language

- **Scenes get longer** (often by a tenth or more). A Blender clip that ended on time now runs out early: use
  `rateToLast` or `hold` on the `<Clip>`, or, when the clip follows the narration, render it for that language
  with `blender <slug> <script> render --lang pt-BR`.
- **Longer words** overflow boxes, touch arrows and run off panels: look at stills of every scene in that language
  (`stills <slug> <scene> --cues --lang pt-BR`), not only the ones you changed.
- **Leftovers:** a label still in the first language. The contact sheets of the finished film are the last check.

## Finishing it

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" render <slug> final --lang pt-BR
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" transcribe-film <slug> --lang pt-BR
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" youtube <slug> all --lang pt-BR
```

The film and its package go to the language's own film folder (`<date>_pt-BR_<voice>[_<tag>]/`, with a tag
from `films: {pt-BR: {tag: casual}}` if it has one). The YouTube text for that language goes in `youtube.md` under
`## pt-BR`, with `### Title options`, `### Description` and `### Notes on simplifications` written in that
language.
