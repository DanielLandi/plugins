# explainer-videos: design

Date: 2026-12-07. Status: draft for approval.

## Intent

A third plugin in this marketplace, next to `lesson-videos` (study videos from a slide deck) and `music-video` (a
music video from a song). It guides a person from an idea to a finished educational YouTube explainer: researched,
sourced, scripted, narrated, animated with Remotion and Blender, checked, and packaged for upload.

Two explainer films were made by hand in a private projects repo before this plugin existed (call them **the
reference films**: one 17-minute physics film in two languages with Blender clips and typeset maths, one 8-minute
film on an idea, built on archive pictures, generated pictures and a real dataset). Each copied the same toolchain
by hand, and the copies drifted. The plugin is what those two films taught, made reusable:

- **For the owner:** many more explainer ideas are waiting. Each should start at its research and its scenes, not
  at copying scripts. If either reference film were made again, it would be made with this plugin.
- **For others:** the plugin is public, so other people can install it, make their own explainers and contribute.

The reference films' projects are not changed by this work.

## Goals

1. One plugin, `explainer-videos`, installable with `/plugin install explainer-videos@daniellandi`, that covers the
   whole pipeline in eight stages (below), each with a skill section that guides it and CLI commands that do the
   mechanical work.
2. A **research stage the other plugins lack**: every claim in the narration and on screen tied to a source that
   was opened and read, recorded with its link, how much was read, and the words that support the claim. Checks
   refuse a script whose sources do not line up.
3. Script craft written down: a hook in the first seconds, an optional teaser, an intro, parts and chapters, scene
   boundaries, writing for the ear, pace, length from word count.
4. A shared engine (Approach A, chosen by the owner): the plugin carries the CLI and a Remotion kit; a video's
   folder holds only its own material.
5. Proof that it works, three ways (owner's decision, 2026-12-07):
   - one reference film (the 8-minute one) rebuilt through the plugin from its existing script and paid
     recordings, for $0;
   - a slice of the other reference film (one scene with a Blender clip, typeset maths, and its second language)
     rebuilt the same way, for $0, to prove the features the 8-minute film does not use;
   - a new 1-minute sample explainer made from scratch through the whole pipeline.
6. Pushed to the public repo's `main` once the acceptance checks below pass (the owner asked for the push; Tier B repo).

## Non-goals

- Uploading to YouTube. The plugin builds the package (video, captions, description, pinned comment, thumbnails, a
  copy page); a person uploads.
- Changing or migrating the reference films' own projects.
- Windows testing (macOS-first, like music-video; commands avoid bash-only syntax so Windows can follow later).
- Video generation clips (the service the first film tried answered 404); worktree "lanes"; music-video's variant
  request queue; song features.
- A hosted service or website.

## Anti-goals (would make it a failure even if it works)

- **Any trace of the owner's private projects in the public repo**: project names, titles, scripts, sources,
  pictures, home-folder paths, private repo names, the owner's personal taste rules as hard-coded
  defaults. This design document itself names neither reference film.
- **A claim without a read source** passing the checks silently.
- **Spending money without a ledger line written first**, or past the cap the person set.
- **Printing an API key**, in output, logs or errors.
- A plugin that only works for the two reference films: hard-coded English plus Portuguese, hard-coded palette,
  hard-coded voice.

## Constraints

- Public repo rules (root `AGENTS.md`): no class material, no keys, no personal data; Python passes `encoding=` on
  every text read and write and uses argument lists for subprocesses; skills call only
  `uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" <command>`; `SERVICES.md` changes in the same commit as
  a service; README, AGENTS.md, marketplace entry and version agreement updated.
- Version `0.1.0`, kept equal in `explainer-videos/.claude-plugin/plugin.json`, the marketplace entry and
  `explainer-videos/scripts/explainer/__init__.py`, checked by a packaging test.
- Remotion 4 at the version music-video pins (4.0.534) so the two engines can share installed modules; Node ≥ 20;
  ffmpeg; uv; Blender optional (only for 3D clips); `mlx-whisper` optional (Apple Silicon, for transcript checks).
- Paid services: ElevenLabs (narration), Gemini (Lyria music beds, image generation). Prices live in one config
  module. Free: Wikimedia Commons (public domain and CC0 only), local Whisper, ffmpeg.
- Privacy test: every file under `explainer-videos/` and its tests scanned against `.private-terms.txt` and the
  generic home-path, email and token checks, failing under `EV_PUBLISH=1` without the denylist. The denylist is built
  in the private projects repo (`scripts/private-terms.py`); today it does not contain the reference films' terms,
  so that script is extended to include its `explainers/` folder before the first push.

## Approaches considered

- **A. Shared engine, like music-video (chosen).** CLI and Remotion kit in the plugin, synced to an engine folder
  and installed once; videos hold only documents and scene code and record the plugin version they were made with.
  Fixes reach every video. Risk: a kit change renders an older video differently; guarded by the recorded version
  and by rebuilding the reference film before each release.
- **B. Starter template copied into each video.** Self-contained videos, freely hackable, but it is the duplication
  the reference films already suffer (their caption scripts differ by 174 lines). Rejected.
- **Separate repo or npm package.** Adds a release step for no gain; the marketplace ships every plugin from this
  repo. Rejected.

## The pipeline (eight stages, with the person's approval at the marked gates)

| # | Stage | What the person sees | Gate |
|---|---|---|---|
| 1 | Brief | `brief.md`: the request word for word, audience, length, languages, voice, budget cap, style file | approves the brief |
| 2 | Research | `sources.md`: numbered sources, each with link, how much was read, supporting quotes, corrections; "Not verified" list | — |
| 3 | Script | `script.md`: title options, scene table with parts, hook, teaser, scenes (`## Scene N. Title`, `> ` narration, `**Show:**` with `Sources: [S#]`), pronunciation, "every number and name on screen" table, notes on simplifications | approves sources and script |
| 4 | Visual plan | `plan.md`: per scene what is seen and which tool makes it (Remotion, Blender, archive, generated), the paid items with prices against the cap | approves the plan and spend |
| 5 | Recording | voice samples to choose from; one take per scene; pace, level and transcript checks | picks the voice |
| 6 | Build | scenes in Remotion timed to the narration's words; Blender clips; stills at every cue; a rough cut; the notes page | leaves notes; each round answered in `report.md` |
| 7 | Finish | final render, music bed versions, loudness, transcript of the film against the script, optional second language | approves the final |
| 8 | YouTube package | captions, description with chapters and credits, pinned comment with every source, thumbnail candidates, a copy page | uploads it themselves |

Between gates the agent decides and records each decision in `report.md` ("Decided without you", with what it
costs if wrong). Paid steps never run before the gate that approved their spend.

## The plugin, as decided

### Layout

```
explainer-videos/
  .claude-plugin/plugin.json
  README.md  CHANGELOG.md  LICENSE  SECURITY.md  THIRD_PARTY_NOTICES.md  .gitattributes  .gitignore
  skills/
    make/SKILL.md            the whole pipeline, stage by stage; resumes an unfinished video
    make/references/         brief.md research.md script.md visuals.md remotion.md blender.md narration.md
                             review.md finish.md youtube.md languages.md style.md spending.md
    research/SKILL.md        research and sources alone (also stage 2 of make)
    setup/SKILL.md           doctor, keys, first project folder
  scripts/explainer-videos.py   PEP 723 entry, as music-video's
  scripts/explainer/            cli.py and one module per stage
  engine/                       the Remotion project synced to the install folder
    src/kit/                    the shared kit (below)
    template/                   what `new` writes into a video folder
    tools/                      stills, strings check
  examples/sample/              the 1-minute sample's text and scene code (no media)
```

Tests live in the repo's `tests/` as `test_ev_*.py` with `ev_fixtures.py`, following music-video's conventions
(isolated folders by environment variables, a `studio`-style marker for tests that need the installed engine).

### Folders

- **Project folder:** any folder registered with `init --path <folder>`; `config.yaml` holds `explainers_dir`
  (default `explainers`), `results_dir` (default `~/Movies/Explainers`), `work_dir` (default
  `~/Library/Caches/explainer-videos/work`), optional `house_style` (a style file copied into each new video) and
  optional `keys_file`.
- **A video:** `<explainers_dir>/<slug>/` holds `brief.md`, `sources.md`, `script.md`, `plan.md`, `report.md`,
  `spend.md`, `style.md`, `video.yaml` (slug, plugin version, fps, languages, voice), `holds/`, `scenes/` (TSX),
  `theme.ts`, its own parts, `blender/`, `thumbs.tsx`, `cues.<lang>.json`, and `notes/`.
- **Results:** `<results_dir>/<slug>/`: the films, captions, `youtube/` page, and `_source/` for every paid or
  downloaded asset (narration takes, music beds, images, clips, `credits.json`). Takes are never overwritten.
- **Install:** `~/Library/Application Support/explainer-videos/engine` (overridable by environment variable).

### Keys

The environment wins, then `keys_file` from config, then `~/.explainer-videos/keys.env` (mode 600). Keys:
`ELEVENLABS_API_KEY`, `GEMINI_API_KEY`. Commands `keys`, `keys check` (ElevenLabs subscription and Gemini models,
masked), `keys paste elevenlabs|gemini` (clipboard, shape check, never echoed), following lesson-videos' `keys.py`.
`keys_file` lets a person point at a key file they already manage elsewhere instead of creating a second copy.

### Spending

Every paid command takes `--cap` and writes its line into the video's `spend.md` before the call (columns: time,
service, what, units, cost, running total, state), then marks it done or failed; a failed call counts as charged.
It refuses a call that would pass the cap in `video.yaml`. `spend` prints the total. Prices in one module.

### CLI commands

| Stage | Commands |
|---|---|
| setup | `doctor`, `init`, `keys …`, `new <slug>` |
| research and script | `sources check` (every `[S#]` used in `script.md` exists in `sources.md` with a link, a "Read:" note and a "Supports:" quote; unused sources listed), `script check` (scene structure, word count, estimated length at the voice's pace, chapters valid for YouTube), `names check` (banned terms and words from `style.md`, across narration, on-screen strings and descriptions), `numbers check` (every number spoken or on screen appears in the "every number and name on screen" table with a source) |
| recording | `narration extract | voices | sample | record N | check | use` with `--lang`, `--respell`, `--speed`, `--cap`; respellings come from the script's Pronunciation section; `transcribe` (takes against the script) |
| timing | `timeline` (cut at paragraph silences, holds, respellings folded back to the script's words), `cues check` |
| assets | `art <name>` (Gemini image; prompts and style text in the video's `plan.md`), `commons search | get` (Wikimedia, PD/CC0, credits), `music N` (Lyria bed), `blender <script> still | render` (runs Blender with the plugin's `common.py` helpers; writes `clips.json`) |
| build | `typecheck`, `studio`, `stills <scene> [--cues] [--every N]`, `strings check`, `notes` (the notes page) |
| finish | `render rough | final | audio | music <bed> | sheets` with `--lang` and `--as <name>`; `transcribe-film` |
| package | `youtube captions | description | thumbs | page | all` |

### Engine kit (`@ev/kit`)

Generic pieces both reference films had or needed: `anim` (prog, span, keys, pulse, mix), `Shell` (Scene, Svg,
Txt, LowerThird, Arrow), `Clip` (Blender clips, language variants, hold, 2D fallback), `Film` and `SceneAudio`
(assembly from the timeline), `timeline` (`cue`, `cueEnd`, `para`, `sceneDur`), `lang` (`tr` keyed by any language
code, number formatting per locale), and parts: `Say`, `Chip`, `Stamp`, `Spoken` (words lit as spoken), `Photo`
(archive picture with push-in), `Shot` (full-frame picture with zoom, focus, pan, dim, blur), `Title` (part card),
`Glow`, `Cut` (transparent 3D still), `Tex` and `Formula` (KaTeX). Film-specific pieces stay in the video's folder.
The theme (palette, fonts, minimum type size) is the video's `theme.ts`, starting from a neutral default.

### Notes page

The plugin's own small copy, adapted from music-video's sections page: it reads scene starts straight from the
timeline (no separate scenes file), serves the newest render on 127.0.0.1, and stores timestamped notes with a
frame in the video's `notes/`. Song-only parts are dropped.

### Languages

Any number of languages, named by code in `video.yaml`. Per language: `script.<lang>.md`, its takes, its timeline,
`cues.<lang>.json` mapping the first language's cue phrases, language-specific holds and clips, `tr()` strings
checked by `strings check`, file names with the language suffix.

### Style file

`style.md` in each video: narrator voice and person, banned terms (checked by `names check`), banned words, pace
range, loudness target (default −14 LUFS), caption line length, palette notes, sourcing rules. The plugin's
template is neutral; a person's house style lives in their own project folder and `new` copies it in.

### Skill guidance (what the references teach)

Written from the reference films' reports, generalised: the hook in the first ten seconds with full-frame,
layered, moving pictures; a teaser of the payoff; parts and chapters; one take per scene cut at paragraph ends;
respell numbers and names that the voice garbles and let the timeline fold them back; check pace (about 140–175
words a minute); stills at every cue instead of watching every render; render each round under a new name so the
published file is untouched; tag Blender clips BT.709; loop music with crossfades and lift it in long voice gaps;
limit true peak after loudness normalisation; YouTube's description limits (5,000 characters, no angle brackets,
chapters from 0:00, at least three, each at least ten seconds) with full sources in a pinned comment; credit every
archive picture, model and dataset with its licence.

## Acceptance

1. `uv run pytest -q` green, including the new `test_ev_*` tests (packaging, skills, privacy, CLI commands on
   fixtures, timeline and cue logic, sources and script checks, captions and description limits, spend ledger,
   keys never printed), and the engine tests under their marker.
2. **Rebuild of the 8-minute reference film** in a branch of the private projects repo: its scenes ported to import
   `@ev/kit`, its script, holds and existing takes reused (no paid calls). Matches tonight's render: duration within
   0.1 s, loudness within 0.5 LU, and stills at every cue side by side with no visible difference that is not a
   deliberate kit change (each such change listed). Recorded in the private repo, not in this one.
3. **Slice of the 17-minute reference film**, the same way and for $0: one scene with a Blender clip timed to the
   narration and typeset maths, in both of its languages.
4. **New 1-minute sample**, "Why the sky is blue", made through all eight stages (owner's decisions, 2026-12-07):
   - cap **$3.00**, every call in its `spend.md` first; expected about $1.50;
   - the builder stands in for the owner at every gate and records each decision in the sample's `report.md`,
     except the voice: three ElevenLabs library voices record the same opening line (about $0.10) and the owner
     picks; the build waits only for that answer;
   - public-domain or CC0 sources and pictures, drawn graphics, and one simple Blender shot so the 3D path is
     exercised;
   - its text and scene code go into `examples/sample/`; its media stay out of the repo;
   - the owner watches it after the push; changes are a follow-up release.
5. Privacy test passes with `EV_PUBLISH=1` and a denylist that includes the reference films' terms.
6. Merged to `main` and pushed.

## Calls made for the builder (the designer's, for the owner to check)

- **Baseline of the 8-minute rebuild:** version 2 as rendered on 2026-12-07 (private branch commit 8c4e795). Its
  render files are copied aside under a frozen name before work starts, because each new version reuses the file
  name. The port lives on its own private branch off that commit and is never merged: it is a check, deleted once
  the result is recorded.
- **Slice of the 17-minute rebuild:** its first and second languages as published (private `main`), not the later
  simplified trial on an unmerged branch.
- **Denylist width:** titles, slugs, distinctive phrases from the two scripts, source URLs and file names, private repo
  names. (Library voice IDs are public and are not denied.) Not single common words the plugin itself needs (topic words, "Wikimedia", "NASA" and the
  like); those go into the test's allow-list where needed, as music-video's `ALLOW` does. The sample's topic avoids
  both films' subjects.

## Left to the builder

Module boundaries inside `scripts/explainer/`; how much of music-video's engine code (sync, install, lock) is
shared by import versus copied (copying is acceptable; music-video must not change behaviour); test fixture design;
the exact wording of the skills, within the guidance above; the neutral default theme.
