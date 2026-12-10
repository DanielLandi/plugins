---
name: make
description: Use when the person wants a narrated educational explainer video, for YouTube or elsewhere ("make an explainer about…", "a video that explains…"), or wants to continue one. Walks eight stages (brief, research with sources that were opened and read, script, visual plan, recording, build, finish, YouTube package) with the person approving at each gate, every paid call logged and capped, and nothing uploaded. Resumes an unfinished video from its files.
---

# Make an explainer video

One topic → one researched, narrated, animated explainer, made with the person, who approves at each gate.

Every command is the plugin's CLI, run exactly as written from any folder:
`uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" <command>`. Renders, the engine install, Blender and
transcription can take many minutes: give them a long timeout, or run them in the background and wait for the
completion notice. `<slug>` is the video's short name (`tide-clock`), chosen at stage 1.

## Hard rules

1. **Stop at every gate (✋) and wait** for the person's answer. Ask each question with a default they can accept.
2. **Never upload**, publish or post anything. The person uploads the finished package themselves.
3. **Money:** every paid call goes through the CLI (`narration sample`, `narration record`, `art`, `music`), which
   writes its line in the video's `spend.md` before the call and refuses a call that would pass the cap. Never run
   a paid step before the gate that approved its spend. Never raise `cap` in `video.yaml` past the number the
   person gave. Read `references/spending.md` before the first paid step.
4. **Every claim has a read source.** A claim in the narration or on screen cites a source in `sources.md` that
   was opened and read, never one cited from memory or from a search snippet (`references/research.md`).
5. **Never show the person a render** whose stills or contact sheets you have not looked at yourself.
6. **Keys:** never ask for a key in the chat, never read or print the keys file. The setup skill
   (`../setup/SKILL.md`) saves keys without showing them.
7. **Pictures you may use:** your own drawings and renders, Wikimedia Commons files that are public domain or CC0
   (through `commons get`), generated pictures (through `art`), and 3D models whose licence allows it, each credited.
   No brand artwork, logos, mascots or a real person's likeness.
8. **Nothing is overwritten:** takes, pictures and music beds get new numbers; each review round renders under a
   new name with `--as`, so the file the person approved stays as it was. `render` refuses to overwrite a published
   film; `--replace` is only for when the person asked for exactly that.

## Folders and the record

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" where <slug>
```

prints the video's four folders: **project** (its documents and scene code: `brief.md`, `sources.md`, `script.md`,
`plan.md`, `report.md`, `spend.md`, `style.md`, `youtube.md`, `video.yaml`, `scenes/`, `holds/`, `blender/`,
`notes/`), **results** (rough cuts, and one folder per finished film, `<date>_<language>_<voice>[_<tag>]/`, holding
the film and its YouTube package: see `references/finish.md`), **source** (`_source/` in results: every paid or
downloaded file, and `credits.json`) and **work** (stills, raw renders: all regenerable). It also prints each
language's newest film folder.

`report.md` is the video's record. Under its title, two lines say where the video is: `Stage: <n. name>` and
`Waiting for: <what the person is asked for now>`; update them at every gate. Below them, one dated section per
round: what was made, the checks and their results, what was spent this round and the running total against the
cap, **what was not checked** (for example: nobody has listened to the narration yet), and a **Decided without
you** list: each decision you took between gates, why, and what it costs if it is wrong.

## Resuming

Read `report.md` (its `Stage:` and `Waiting for:` lines and its last section), `spend.md` and the notes
(`notes <slug>`). The `Stage:` and `Waiting for:` lines win: a gate counts as passed only when `report.md` records
the person's approval, whatever files exist (a written plan is not an approved plan, and rough cuts and review
rounds are films in the results folder long before a final is approved). Use the files only when `report.md` is
missing or plainly out of date, and then resume at the earliest gate it does not record as passed: a brief still
in the template's words means stage 1; a template `sources.md`, stage 2; a template `script.md`, stage 3; a
template `plan.md`, stage 4; and so on. Whether the video is in review (6) or finishing (7) comes only from
`report.md`. Tell the person in one line where the video stands and continue there. Never pay again for a take,
picture or bed that exists.

## Setup (first run, and whenever a command says a tool, folder or key is missing)

Follow the setup skill, `../setup/SKILL.md`: `doctor`, `init`, keys. Then start the video:

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" new <slug> --title "<working title>"
```

## 1. Brief

Read `references/brief.md` and `references/style.md`. Write `brief.md` with the person's request word for word,
the question the film answers, the audience, the length, the languages, the narrator's voice (chosen at stage 5),
the budget cap and the style. Set `languages:` and `cap:` in `video.yaml` from their answers, and adjust `style.md`.
Flag any claim in the request that looks weak or wrong: it is checked at stage 2, not illustrated.

✋ **Gate:** the person approves the brief, including the cap.

## 2. Research

Read `references/research.md` (the research skill, `../research/SKILL.md`, does this stage on its own too). Find
the sources, then open and read each one; write `sources.md` with each source's link, how much of it was read, the
words that support each claim, any correction, and a "Not verified" list. No gate here: the sources are approved
with the script.

## 3. Script

Read `references/script.md`. Write `script.md`: the hook in the first ten seconds, an optional teaser, the intro,
parts and chapters, the recap; scenes as `## Scene N. Title` with `> ` narration and `**Show:**` lines citing
`[S#]`; the Pronunciation section; the "Every number and name on screen" table. Write `youtube.md`'s title options
and notes on simplifications as you go. Then:

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" sources check <slug>
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" script check <slug>
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" names check <slug>
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" numbers check <slug>
```

Fix everything they print before the gate. Show the person the script's length at the voice's pace, the claims
you corrected or could not verify, and where the film departs from their request.

✋ **Gate:** the person approves the sources and the script.

## 4. Visual plan

Read `references/visuals.md`. Write `plan.md`: per scene, what is seen and which tool makes it (Remotion drawing,
Blender shot, Commons picture, generated picture); the `## Pictures` list that `art` reads; and the cost estimate,
every paid item priced against the cap (voice samples, one take per scene plus retakes, pictures, music beds).

✋ **Gate:** the person approves the plan and its spend.

## 5. Recording

Read `references/narration.md`. Offer voices (`narration voices`), record the same short line in a few of them
(`narration sample`), and give the person the samples: never choose the voice for them.

✋ **Gate:** the person picks the voice. Nothing more is recorded until they do.

Put the voice in `video.yaml`, then record each scene with `narration record`, check pace, level and transcript,
retake with respellings where a word comes out wrong, pin the takes and build the timeline.

## 6. Build

Read `references/remotion.md` before writing scene code, `references/blender.md` before any 3D shot and
`references/review.md` before showing anything. First fetch the archive pictures the plan names (free) and make
its generated ones (`art` is paid, so only after the plan's gate, and only the names in `plan.md`'s `## Pictures`):

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" commons get <slug> "File:<title>"
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" art <slug> <name>
```

`commons get` saves to `_source/images/` and `art` to `_source/generated/<name>.take-<k>.png` (a new take on each
call, never overwritten); both record the credit. Then build every scene timed to the narration's words, look at
stills at every cue, render a rough cut of the whole film before polishing any one scene, and open the notes page
for the person. Answer each round of notes in `report.md` (note, cause, change) and render the next round under a
new name.

✋ **Gate:** the person leaves notes on the notes page; repeat until they say the cut is ready to finish.

## 7. Finish

Read `references/finish.md`. Run every check again, render the final, measure its loudness, offer music bed
versions, and transcribe the finished film against the script. A second language follows `references/languages.md`.

✋ **Gate:** the person approves the final film (and the music version, if any).

## 8. YouTube package

Read `references/youtube.md`. Fill `youtube.md`, then build the captions, the description with chapters and
credits, the pinned comment with every source, the thumbnail candidates and the copy page:

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" youtube <slug> all
```

Give the person the page's path and the recommended title and thumbnail. They upload it themselves.

✋ **Gate:** none after this: the video is theirs to publish.
