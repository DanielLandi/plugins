---
name: research
description: Use when the person wants the facts behind an explainer researched and sourced ("find sources for…", "fact-check this script", "is this claim true?"), on its own or as stage 2 of the make skill. Opens and reads every source, records in sources.md how much was read and the exact words that support each claim, corrects what the sources contradict, and lists what could not be verified.
---

# Research and sources

Every claim an explainer makes rests on a source that was opened and read. This skill builds the video's
`sources.md` and checks the script against it. It spends nothing.

Every command is the plugin's CLI: `uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" <command>`. Read
`../make/references/research.md` first: it has the method and the exact format `sources check` reads.

## Rules

1. **Open and read every source** you cite. A search snippet, a summary or your memory is not a source: a claim
   with nothing better goes under "Not verified".
2. **Record what you read** (`Read:` the whole page, the abstract only, sections 2 and 3) and **the exact words**
   that support the claim (`Supports: "…"`).
3. **Say when a source disagrees** with the request or the script (`Correction:`), or settles only part of it
   (`Caveat:`). Tell the person; never illustrate a claim you know is wrong.
4. **Quotations are found word for word** in a primary source, or they lose their quotation marks.
5. **List what could not be verified**, why, and what would settle it.

## Steps

1. **Find the video.** Sources live in a video's folder. If the person has none yet, ask before you start one:
   to check one claim or a few, answer in the conversation with the sources you opened, and make no folder. When
   they want a video, or a `sources.md` to keep, start one (free; it needs the setup skill's `init` first):

   ```bash
   uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" new <slug> --title "<working title>"
   uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" where <slug>
   ```

2. **List the claims** from `brief.md` and, if it exists, `script.md`: every number, date, name, quotation, cause,
   "first" and "only".
3. **Research each claim** as the reference describes: primary sources first, read, quoted, checked for
   disagreement, the link itself confirmed to be the work you name.
4. **Write `sources.md`**: one numbered line per source, then `## Not verified`.
5. **Tie the script to it**, if there is a script: each scene's `**Show:**` line ends with `Sources: [S#]`, and each
   figure or name on screen is in the "Every number and name on screen" table with its source. Then:

   ```bash
   uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" sources check <slug>
   uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" numbers check <slug>
   ```

   Fix what they print: a citation with no source, a source with no link or no `Read:`, a source never cited, a
   number not in the on-screen table.

6. **Report to the person** in a few lines: the corrections, the claims not verified with what you propose for
   each (drop, soften, or keep with a note on simplifications), and where a source says something close to, but not
   exactly, what the film says. Within the make skill, this is shown at the script gate.
