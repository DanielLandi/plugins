# explainer-videos Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A third public plugin, `explainer-videos`, that guides a person from an idea to a finished, sourced,
narrated, animated YouTube explainer, built on a shared engine like music-video's.

**Architecture:** A PEP 723 Python CLI (`scripts/explainer-videos.py` → `scripts/explainer/`) does every mechanical
step; a Remotion 4 project (`engine/`) is synced to an install folder and installed once, and a video's folder
(scene code and documents only) is linked into it at render time. Three skills (`make`, `research`, `setup`) carry
the eight-stage method. Paid media live in the video's results folder `_source/`, which is also Remotion's public
folder.

**Tech Stack:** Python 3.11+ (uv, pytest), Node ≥ 20, Remotion 4.0.534, React, TypeScript, KaTeX, ffmpeg, Blender
(optional), mlx-whisper (optional), ElevenLabs and Gemini HTTP APIs.

**Spec:** `docs/superpowers/specs/2026-12-07-explainer-videos-design.md`

**Reference code (read, never copy project content):** the two reference films' toolchains live in the private
projects repo. The 8-minute film's copy is the newer one for `timeline`, `narration`, `sections`, `strings-check`;
the 17-minute film's copy has the filled `captions` and `youtube` logic, the Blender `common.py`, the KaTeX kit and
the second-language plumbing. Their paths are in the private ledger, not here. music-video's `studio.py`,
`sections.py`, `doctor.py`, `cli.py` and its tests, and lesson-videos' `keys.py`, are the patterns to follow.

## Global Constraints

- Plugin folder `explainer-videos/`; name `explainer-videos`; version `0.1.0` in `explainer-videos/.claude-plugin/plugin.json`, the `.claude-plugin/marketplace.json` entry (category `education`) and `explainer-videos/scripts/explainer/__init__.py`.
- Skills call only `uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" <command>`; no `$(`, `&&`, `||`, `cd`, `export` or line-continuation backslashes in skill shell lines.
- Every text read/write and text subprocess passes `encoding="utf-8"`; subprocesses use argument lists.
- Entry script sets `sys.dont_write_bytecode = True` before importing the package; inline deps are a subset of the root `pyproject.toml` dependencies.
- Errors: one `EVError(message)` type; `main()` prints `error: <message>` on one line to stderr and returns 2.
- Environment overrides used by tests: `EV_SETTINGS` (settings file), `EV_INSTALL_DIR` (engine install), `EV_CACHE_DIR` (work default), `EXPLAINER_VIDEOS_HOME` (project folder).
- Defaults: install `~/Library/Application Support/explainer-videos`, results `~/Movies/Explainers`, work `~/Library/Caches/explainer-videos/work`, keys `~/.explainer-videos/keys.env` (mode 600).
- Remotion and @remotion/* pinned to `4.0.534` (music-video's pin); fps 30; 1920×1080; h264 CRF 18 final, AAC 192k.
- Languages are BCP 47 codes from `video.yaml` `languages:` (first is primary). Non-primary files carry `.<code>`: `script.pt-BR.md`, `timeline.pt-BR.json`, `cues.pt-BR.json`, `<slug>.pt-BR.mp4`; takes in `_source/narration/<code>/`. Render env `EV_LANG`.
- Loudness default −14 LUFS integrated, true peak ≤ −1.5 dBTP after a 4×-oversampled limiter at −2 dBFS (style file can change the target).
- Paid calls: a `spend.md` line is written before every call and closed `done` or `failed` after; failed counts as charged; a call that would pass the cap raises `EVError` before any network I/O.
- Never print, log or put a key in an exception message; HTTP error bodies go through `keys.redact`.
- No owner name, home paths, private project names, voice IDs of the reference films, or reference-film content anywhere under `explainer-videos/` or in `tests/test_ev_*`/`tests/ev_*`.
- The design's public-facing docs and the reference films are never named in this repo; the rebuild tasks (14, 15) work in the private projects repo and record results there.

## Review Focus

1. **A respelling that changes the word count** ("2,318" sent as seven words): the timeline must fold the spoken words back to the script's word so cues and captions still find "2,318" — test `test_timeline_folds_multiword_respelling` (Task 6).
2. **A paid batch that crosses the cap midway** (three scenes, cap reached at the second): the second call must be refused before any HTTP request, the first stays `done`, nothing is half-written — `test_record_refuses_when_cap_would_pass` (Task 5).
3. **An HTTP error whose body echoes the key** (ElevenLabs 401 with the header quoted back): the CLI error line must not contain the key — `test_http_error_never_prints_key` (Task 3).
4. **Paths with spaces and accents** (a project in `~/Vídeos/My Explainers`): `init`, `new`, `narration extract`, `timeline` and `render` command lines must work — fixture `ev_ws` builds its workspace in such a path and every CLI test uses it (Task 2).
5. **A second-language cue phrase that the translation no longer says**: `cues check --lang pt-BR` must exit 1 naming the scene and phrase, not silently fall back to frame 0 — `test_cues_check_second_language_missing` (Task 6).

---

### Task 1: Plugin skeleton, packaging and repo files

**Files:**
- Create: `explainer-videos/.claude-plugin/plugin.json`, `explainer-videos/{README.md,CHANGELOG.md,LICENSE,SECURITY.md,THIRD_PARTY_NOTICES.md,.gitattributes,.gitignore}`
- Create: `explainer-videos/scripts/explainer-videos.py`, `explainer-videos/scripts/explainer/{__init__.py,cli.py,errors.py}`
- Modify: `.claude-plugin/marketplace.json`, `README.md`, `AGENTS.md` (intro list + an `## explainer-videos` section like music-video's: macOS-first, version bump, privacy, folders, engine gate), `SERVICES.md` (ElevenLabs, Gemini rows for `explainer-videos/scripts/explainer/…`; Wikimedia Commons), `pyproject.toml` (`pythonpath` += `explainer-videos/scripts`; deps; marker `engine`)
- Test: `tests/test_ev_packaging.py`, `tests/test_ev_repo_files.py`, `tests/test_ev_privacy.py`, `tests/ev_fixtures.py`, `tests/conftest.py` (add `ev_fixtures` to `pytest_plugins`)

**Interfaces:**
- Produces: `explainer.errors.EVError`; `explainer.cli.build_parser() -> argparse.ArgumentParser`, `HANDLERS: dict[str, Callable[[Namespace], int]]`, `main(argv: list[str] | None = None) -> int`. Every later task registers its commands by adding a `cmd_<name>` and a `HANDLERS` entry (sub-subcommands via a second positional `action`).
- Produces: fixtures `ev_isolated` (autouse for `test_ev_*`: `EV_SETTINGS`, `EV_INSTALL_DIR`, `EV_CACHE_DIR` into tmp, network sockets blocked), `run_ev(*args) -> CompletedProcess` (runs the entry script with `uv run`-equivalent `sys.executable`).

- [ ] **Step 1: Write the failing tests** — mirror `test_mv_packaging.py` and `test_mv_repo_files.py`:

```python
def test_versions_agree():
    assert plugin_json["version"] == marketplace_entry["version"] == explainer.__version__ == "0.1.0"
def test_help_runs(): assert run_ev("--help").returncode == 0
def test_error_is_one_line(): r = run_ev("no-such"); assert r.returncode == 2 and r.stderr.count("\n") <= 2
def test_entry_sets_dont_write_bytecode(): ...  # AST: assignment precedes the package import
def test_every_subcommand_has_handler(): assert set(subcommands(build_parser())) == set(HANDLERS)
def test_text_io_names_encoding(): ...  # AST scan of explainer-videos/scripts, as music-video's
def test_required_files_exist(): ...    # the seven root files above
def test_root_docs_mention_plugin(): ... # README install line, AGENTS.md section, SERVICES.md rows
```
`test_ev_privacy.py`: copy `test_mv_privacy.py`'s mechanism with scope `explainer-videos/**` + `tests/test_ev_*.py` + `tests/ev_*.py`, env `EV_PUBLISH`, its own `ALLOW` set.

- [ ] **Step 2: Run** `uv run pytest -q tests/test_ev_packaging.py tests/test_ev_repo_files.py tests/test_ev_privacy.py` — Expected: FAIL (files missing).
- [ ] **Step 3: Implement** the skeleton: `cli.py` with `--version` and a `doctor` placeholder that prints `ok explainer-videos 0.1.0`; root edits. README: what it does, install lines, the eight stages in one table, requirements, Remotion licence note (as music-video's README), the paid services and their keys.
- [ ] **Step 4: Run** the same tests and `uv run pytest -q` — Expected: PASS, whole suite green.
- [ ] **Step 5: Commit** `explainer-videos 0.1.0: skeleton, packaging and repo files`.

### Task 2: Workspace, settings and a new video

**Files:**
- Create: `explainer-videos/scripts/explainer/{workspace.py,video.py}`, `explainer-videos/engine/template/` (`video.yaml`, `brief.md`, `sources.md`, `script.md`, `plan.md`, `report.md`, `spend.md`, `style.md`, `theme.ts`, `parts.tsx`, `scenes/S01.tsx`, `thumbs.tsx`, `holds/.keep`, `blender/.keep`, `notes/.keep`, `.gitignore`)
- Test: `tests/test_ev_workspace.py`

**Interfaces:**
- Produces: `Workspace(root: Path, explainers_dir: Path, results_dir: Path, work_dir: Path, house_style: Path | None, keys_file: Path | None)`; `init_workspace(path: Path, results_dir: Path | None) -> Workspace` (writes `config.yaml`, remembers the home in `EV_SETTINGS`); `load_workspace() -> Workspace` (env `EXPLAINER_VIDEOS_HOME` → settings → error "run init").
- Produces: `Video(slug, dir, results, source, work, cfg)` with `cfg` from `video.yaml` (`slug`, `title`, `plugin_version`, `fps: 30`, `languages: [en]`, `voice: {id, name, speed}`, `cap: 0.0`, `takes: {}`); helpers `Video.lang_suffix(code) -> str` ("" for primary, ".pt-BR" otherwise), `Video.script_path(lang)`, `Video.timeline_path(lang)`, `Video.takes_dir(lang)`, `Video.film(lang, name=None) -> Path`; `load_video(ws, slug) -> Video`; `new_video(ws, slug, title) -> Video` (copies template, fills `__SLUG__`/`__TITLE__`/`__VERSION__`, copies `house_style` over `style.md` if set, creates `results/_source/{narration,music,images,generated,clips}`).
- Produces: fixture `ev_ws` (in `tests/ev_fixtures.py`): a workspace under `tmp/Vídeos/My Explainers` with results under `tmp/Filmes finais`.

- [ ] **Step 1: Failing tests:** `test_init_writes_config_and_remembers_home`, `test_load_without_init_says_run_init` (EVError text contains "init"), `test_new_video_copies_template_and_fills_slug`, `test_new_video_refuses_existing_slug`, `test_new_video_copies_house_style`, `test_slug_must_be_kebab` (`"Sky Blue"` refused), `test_lang_suffix_and_paths` (primary "" and `pt-BR` → `script.pt-BR.md`, `timeline.pt-BR.json`, `_source/narration/pt-BR`), `test_cli_init_and_new_in_accented_path` (via `run_ev`).
- [ ] **Step 2: Run** `uv run pytest -q tests/test_ev_workspace.py` — Expected: FAIL.
- [ ] **Step 3: Implement**; CLI `init --path P [--results-dir R]`, `new <slug> --title T`, `where <slug>` (prints the video's folders).
- [ ] **Step 4: Run** — Expected: PASS; suite green.
- [ ] **Step 5: Commit** `explainer-videos: workspace and new video`.

### Task 3: Keys, prices and the spend ledger

**Files:**
- Create: `explainer-videos/scripts/explainer/{keys.py,prices.py,spend.py,http.py}`
- Test: `tests/test_ev_keys.py`, `tests/test_ev_spend.py`

**Interfaces:**
- Produces: `keys.get(var: str, required=True) -> str` (env → workspace `keys_file` → default file); `mask`, `redact(text) -> str` (replaces every known key value with `…<last4>`); `store`, `paste(service)`, `check(request=None) -> list[tuple[str, bool, str]]` — port of lesson-videos' `keys.py` with this plugin's paths.
- Produces: `http.request(method, url, *, headers=None, json=None, timeout=120) -> bytes` raising `EVError(redact(...))` on HTTP errors; tests inject a fake via `http.set_transport(fn)`.
- Produces: `prices.py` constants `ELEVENLABS_PER_1K_CHARS = 0.30`, `GEMINI_IMAGE = 0.07`, `LYRIA_TRACK = 0.08` and `cost_of(service, units) -> float` (rounded up to the cent).
- Produces: `Ledger(path: Path, cap: float)` with `total() -> float`, `open(service, what, units, cost) -> int` (row number; raises `EVError("cap $X would be passed: …")` if `total()+cost > cap`, before writing), `close(row: int, state: Literal["done","failed"])`. Format: the reference films' table `| Time | Service | What | Units | Cost | Running total | State |` with a `Running total before it: $0.00` line.

- [ ] **Step 1: Failing tests:** `test_env_wins_over_file`, `test_keys_file_from_config`, `test_check_reports_without_leaking`, `test_paste_refuses_non_key_without_echo`, `test_http_error_never_prints_key` (fake transport returns 401 with the key in the body; `run_ev` stderr lacks the key and contains `…` + last 4), `test_ledger_writes_before_and_closes`, `test_ledger_failed_counts`, `test_ledger_refuses_over_cap_before_writing` (file unchanged), `test_cli_spend_prints_total`.
- [ ] **Step 2: Run** `uv run pytest -q tests/test_ev_keys.py tests/test_ev_spend.py` — Expected: FAIL.
- [ ] **Step 3: Implement**; CLI `keys`, `keys check`, `keys paste <service>`, `spend <slug>`.
- [ ] **Step 4: Run** — Expected: PASS; suite green.
- [ ] **Step 5: Commit** `explainer-videos: keys, prices, spend ledger`.

### Task 4: Script and sources documents, and their checks

**Files:**
- Create: `explainer-videos/scripts/explainer/{scriptdoc.py,checks.py,style.py}`
- Test: `tests/test_ev_scriptdoc.py`, `tests/test_ev_checks.py`

**Interfaces:**
- Produces: `parse_script(path) -> Script` with `Script.scenes: list[Scene(n:int, title:str, part:str|None, paras:list[str], show:list[str], cites:list[str])]`, `Script.pronunciation: dict[str,str]` (from `## Pronunciation`, lines `- word → respelling`), `Script.on_screen: list[Row(item, sources)]` (from `## Every number and name on screen` table). Scene headings `## Scene N. Title` or the localised word followed by `N.` (any language); narration paragraphs are `> ` lines; `**Show:**` lines end `Sources: [S1][S3]`; parts from the scene table's Part column.
- Produces: `parse_sources(path) -> dict[str, Source(id, citation, url, read, supports, note)]` from lines `- **[S#]** citation. URL — Read: … . Supports: "…". Correction:/Caveat: …`.
- Produces: `load_style(path) -> Style(banned_terms: list[str], banned_words: list[str], pace: tuple[int,int], loudness: float, caption_chars: int, narrator: str)` from `style.md` sections `## Banned terms`, `## Banned words`, and a `## Numbers` key: value list.
- Produces: `sources_check(video) -> list[str]` (problems), `script_check(video, lang) -> Report(words, minutes_at_pace, scenes, problems)`, `names_check(video) -> list[str]` (scans narration, `**Show:**`, every string literal in the video's `.tsx/.ts`, `youtube.md`), `numbers_check(video) -> list[str]` (every digit group spoken or in a string literal appears in the on-screen table, and every table row cites a known source).

- [ ] **Step 1: Failing tests** with small fixture documents written in the test: `test_parse_scenes_paras_show_cites`, `test_parse_localised_heading` (`## Cena 2. …` with `languages: [en, pt-BR]`), `test_parse_pronunciation`, `test_parse_sources_entry`, `test_sources_check_flags_missing_and_unread` (a `[S9]` cited but absent; a source without `Read:`), `test_sources_check_lists_unused`, `test_script_check_estimates_length` (300 words at pace 150 → 2.0 min), `test_script_check_chapters_rule` (fewer than 3 scenes → problem), `test_names_check_finds_banned_term_in_tsx`, `test_numbers_check_flags_unsourced_number`.
- [ ] **Step 2: Run** `uv run pytest -q tests/test_ev_scriptdoc.py tests/test_ev_checks.py` — Expected: FAIL.
- [ ] **Step 3: Implement**; CLI `sources check <slug>`, `script check <slug> [--lang]`, `names check <slug>`, `numbers check <slug>` — each exit 1 with one problem per line.
- [ ] **Step 4: Run** — Expected: PASS; suite green.
- [ ] **Step 5: Commit** `explainer-videos: script and sources checks`.

### Task 5: Narration and transcript checks

**Files:**
- Create: `explainer-videos/scripts/explainer/{narration.py,transcribe.py}`, `explainer-videos/scripts/whisper_run.py` (PEP 723, deps `mlx-whisper`; run only through `uv run`)
- Test: `tests/test_ev_narration.py`

**Interfaces:**
- Consumes: `parse_script`, `Ledger`, `http.request`, `keys.get("ELEVENLABS_API_KEY")`, `Video`.
- Produces: `extract(video, lang) -> Path` (writes `narration[.<lang>].json`: `[{id, title, paragraphs[]}]` in the video folder); `voices() -> list[(id, name, labels)]`; `sample(video, voice_ids, line, cap) -> list[Path]` (one mp3 per voice in `_source/narration/samples/`); `record(video, n, lang, *, voice, speed, respell, cap) -> Path` (POST `/v1/text-to-speech/{voice}/with-timestamps?output_format=mp3_44100_128`, model `eleven_multilingual_v2`, settings `{stability: .55, similarity_boost: .8, style: .15, use_speaker_boost: true}` overridable in `video.yaml`; writes `scene-NN.take-K.mp3` + `.json` `{text, sent, characters, starts, ends, settings}`; never overwrites; respellings applied to `sent` only); `check(video, lang) -> list[str]` (coverage, pace vs style, level via ffmpeg volumedetect); `use(video, n, lang, take=None)` (pins the take in `video.yaml` `takes`, default newest).
- Produces: `transcribe(video, lang)` and `transcribe_film(video, mp4, lang)` → word-level differences printed; models `mlx-community/whisper-small.en-mlx` for English, `mlx-community/whisper-small-mlx` otherwise.

- [ ] **Step 1: Failing tests** (fake transport returning a 3-word alignment and a tiny mp3 from `make_mp3`): `test_extract_writes_paragraphs`, `test_record_writes_take_and_json`, `test_record_never_overwrites` (take-2 after take-1), `test_record_applies_respelling_to_sent_only`, `test_record_refuses_when_cap_would_pass` (Review Focus 2: three calls, cap passes at the second, transport called once, ledger rows `done` then nothing), `test_failed_call_marked_failed`, `test_check_pace_out_of_range`, `test_use_pins_take`, `test_transcribe_skips_cleanly_without_mlx` (no Apple Silicon → clear EVError naming the optional dependency).
- [ ] **Step 2: Run** `uv run pytest -q tests/test_ev_narration.py` — Expected: FAIL.
- [ ] **Step 3: Implement**; CLI `narration extract|voices|sample|record|check|use`, `transcribe`, `transcribe-film`.
- [ ] **Step 4: Run** — Expected: PASS; suite green.
- [ ] **Step 5: Commit** `explainer-videos: narration and transcript checks`.

### Task 6: Timeline and cues

**Files:**
- Create: `explainer-videos/scripts/explainer/{timeline.py,cues.py}`, `explainer-videos/engine/blender/cuelib.py` (Blender-side reader of the timeline, standard library only)
- Test: `tests/test_ev_timeline.py`, `tests/test_ev_cues.py`

**Interfaces:**
- Consumes: takes and their `.json`, `video.yaml` `takes`, `holds[/<lang>]/sNN.json` (`{"lead":0.4,"after":{"2":1.5},"tail":1.0}`).
- Produces: `build(video, lang) -> dict` written to `timeline[.<lang>].json` in the video folder: `{fps, total, scenes:[{id, title, part, audio, take, start, dur, paras:[{n,start,end,audioFrom,audioFrames,srcStart,srcEnd,text}], words:[{w,f,e,p}]}]}`; `audio` is relative to `_source` (`narration/scene-01.take-3.mp3`); cut at the middle of each inter-paragraph silence; `align_words(script_words, sent_words)` as the 8-minute film's version (difflib fold).
- Produces: `cues.calls(video, scene) -> list[(phrase, nth)]` (regex over `scenes/S{NN}.tsx` and `scenes/s{NN}/*`: `cue|cueEnd|c|ce(` with optional `ID,` and `, n`); `cues.check(video, lang) -> list[str]`; second languages map phrases through `cues.<lang>.json` (`{"<scene>": {"phrase[#n]": "frase[#n]", "end:phrase": "…"}}`) and report `MISSING` or `LOOK`.

- [ ] **Step 1: Failing tests:** `test_timeline_cuts_at_silence_middle`, `test_timeline_applies_holds_and_lang_holds`, `test_timeline_words_relative_to_scene`, `test_timeline_folds_multiword_respelling` (Review Focus 1: script "2,318 bolts", sent "two thousand, three hundred and eighteen bolts" → words `["2,318","bolts"]`, first word's `f` = first sent word's start, `e` = last sent word's end), `test_timeline_uses_pinned_take`, `test_cues_check_finds_missing_phrase`, `test_cues_check_nth_occurrence`, `test_cues_check_second_language_missing` (Review Focus 5), `test_cuelib_reads_timeline` (Blender helper returns the same frame as `cues`).
- [ ] **Step 2: Run** `uv run pytest -q tests/test_ev_timeline.py tests/test_ev_cues.py` — Expected: FAIL.
- [ ] **Step 3: Implement**; CLI `timeline <slug> [--lang]`, `cues check <slug> [--lang] [--all] [scene…]`.
- [ ] **Step 4: Run** — Expected: PASS; suite green.
- [ ] **Step 5: Commit** `explainer-videos: timeline and cues`.

### Task 7: The engine, the kit and building a video

**Files:**
- Create: `explainer-videos/engine/{package.json,package-lock.json,tsconfig.json,remotion.config.ts,webpack-override.ts}`, `engine/src/kit/{index.ts,anim.ts,Shell.tsx,Clip.tsx,Film.tsx,SceneAudio.tsx,timeline.ts,lang.ts,parts.tsx,Tex.tsx}`, `engine/src/Root.tsx` (registers `Film`, `Scene-NN` and thumbnail compositions from the linked video), `engine/tools/{stills.mts,strings-check.mjs}`
- Create: `explainer-videos/scripts/explainer/{engine.py,build.py,doctor.py}`
- Test: `tests/test_ev_engine.py` (no install needed), `tests/test_ev_engine_e2e.py` (`pytestmark = pytest.mark.engine`)

**Interfaces:**
- Consumes: `Video`, `timeline[.<lang>].json`, `_source/` as Remotion's `--public-dir`.
- Produces (Python): `engine.install_dir()`, `runtime_dir()`, `sync_runtime()`, `install(rt)`, `is_installed(rt)`, `ensure_ready() -> Path`, `engine_lock(rt)`, `write_entry(rt, video) -> Path` (links the video folder at `.entries/<slug>/video`, writes the entry that imports `video/scenes/index.ts`, `video/theme.ts`, the timeline JSONs and `video.yaml` languages), `tool_env(rt, video, lang) -> dict` (`EV_LANG`, `NODE_OPTIONS=--preserve-symlinks`) — music-video's `studio.py` pattern without lanes, avatars or song context; `seed_modules` may hard-link music-video's installed `node_modules` when versions match.
- Produces (Python): `build.typecheck(video)`, `build.studio(video, lang)`, `build.stills(video, scene, lang, cues: bool, every: int|None) -> Path` (sheets under work dir), `build.strings_check(video) -> list[str]`; `doctor.run(no_install: bool, no_keys: bool) -> int` (uv, node ≥ 20, ffmpeg, ffprobe, optional blender and mlx-whisper reported as `note`, workspace, engine install, keys check).
- Produces (TS, `@ev/kit`): `prog(f, at, dur, ease?)`, `span(f, from, to, fade)`, `keys(f, pairs)`, `mix(a, b, t)`, `pulse`; `Scene`, `Svg`, `Txt`, `LowerThird`, `Arrow`; `Clip({name, from, rateToLast?, hold?, fallback?})` reading `clips.json`; `Film`, `SceneAudio`; `cue(scene, phrase, nth=1)`, `cueEnd`, `para`, `sceneDur`; `LANG`, `t(strings: Record<string,string>)`, `tr(primary, second)`, `same(s)`, `num(x, digits)`; `Say`, `Chip`, `Stamp`, `Spoken`, `Photo`, `Shot`, `Title`, `Glow`, `Cut`, `img(path)`; `Tex`, `Formula` (KaTeX). Generalise from the reference films' kits and parts; nothing film-specific.

- [ ] **Step 1: Failing tests** (no install): `test_sync_copies_engine_and_skips_node_modules`, `test_write_entry_links_video_with_accented_path`, `test_tool_env_sets_lang`, `test_strings_check_flags_unwrapped_literal` (runs `node tools/strings-check.mjs` if node exists, else skip), `test_doctor_reports_missing_ffmpeg` (PATH without ffmpeg → `fix` line). E2E (`-m engine`): `test_new_video_typechecks_and_renders_still_at_cue` (template video + a fake 2-second take + timeline → `stills --cues` writes a PNG), `test_two_language_still` (`EV_LANG=pt-BR` renders the `t()` string).
- [ ] **Step 2: Run** `uv run pytest -q tests/test_ev_engine.py` then `uv run pytest -q -m engine tests/test_ev_engine_e2e.py` — Expected: FAIL.
- [ ] **Step 3: Implement**; `npm install` once in `engine/` to produce `package-lock.json` with exact pins; CLI `doctor [--no-install] [--no-keys]`, `typecheck`, `studio`, `stills`, `strings check`.
- [ ] **Step 4: Run** both — Expected: PASS; suite green.
- [ ] **Step 5: Commit** `explainer-videos: engine, kit, build commands`.

### Task 8: Render, loudness and music mix

**Files:**
- Create: `explainer-videos/scripts/explainer/finish.py`
- Test: `tests/test_ev_finish.py`, `tests/test_ev_finish_e2e.py` (`engine` marker)

**Interfaces:**
- Consumes: `engine.ensure_ready`, `write_entry`, `tool_env`; timeline.
- Produces: `render(video, kind: Literal["rough","final","audio"], lang, name: str | None) -> Path` (rough: scale 0.5, CRF 28; final: CRF 18; output `<results>/<name or slug><lang suffix>.mp4`; then two-pass loudnorm to the style target and the limiter `aresample=192000,alimiter=limit=0.794:attack=5:release=50:level=false,aresample=48000`); `music(video, bed: Path, lang, name) -> Path` (`<name>.music.mp4`; bed looped with 8 s qsin crossfades at −36 LUFS under the voice, +12 dB swell in voice gaps ≥ 2.5 s, as the reference films); `sheets(mp4) -> list[Path]` (one frame per 10 s, 4×3); `voice_gaps(timeline) -> list[(start, end)]` and `swell_filter(gaps) -> str` as pure functions; `measure(mp4) -> (lufs, true_peak)`.

- [ ] **Step 1: Failing tests:** `test_voice_gaps_from_timeline`, `test_swell_filter_shape` (expression contains each gap), `test_output_names_with_lang_and_as` (`sky.pt-BR.music.mp4`, `--as sky.next`), `test_render_refuses_without_timeline`. E2E: `test_final_render_meets_loudness` (3-second fixture film: −14 ± 0.5 LUFS, TP ≤ −1.5).
- [ ] **Step 2: Run** — Expected: FAIL.
- [ ] **Step 3: Implement**; CLI `render <slug> rough|final|audio [--lang] [--as NAME]`, `render <slug> music <bed> [--lang] [--as NAME]`, `render <slug> sheets [--lang] [--as NAME]`, `measure <mp4>`.
- [ ] **Step 4: Run** — Expected: PASS; suite green.
- [ ] **Step 5: Commit** `explainer-videos: render, loudness, music mix`.

### Task 9: Assets — generated images, music beds, Commons, Blender

**Files:**
- Create: `explainer-videos/scripts/explainer/{art.py,music.py,commons.py,blender.py}`, `explainer-videos/engine/blender/common.py`
- Test: `tests/test_ev_assets.py`

**Interfaces:**
- Consumes: `Ledger`, `http.request`, `keys.get("GEMINI_API_KEY")`.
- Produces: `art.make(video, name, prompt, style, cap) -> Path` (Gemini `gemini-3.1-flash-image` via `https://generativelanguage.googleapis.com/v1beta/interactions`, header `Api-Revision: 2026-05-20`, 16:9 at 1K; prompts read from the video's `plan.md` `## Pictures` section as `- name: prompt`; output `_source/generated/<name>.take-K.png`; credit line appended to `_source/credits.json` as generated); `music.make(video, n, prompt, cap) -> Path` (Lyria `lyria-3.5`, same endpoint, `_source/music/bed-N.mp3` + prompt `.txt`); `commons.search(q) -> list[dict]`, `commons.get(video, title) -> Path` (public domain or CC0 only, else EVError; `_source/images/` + credits); `blender.run(video, script, mode: "still"|"render", lang) -> int` (`blender -b -P <video>/blender/<script> -- <mode>` with `PYTHONPATH` = engine `blender/`, env `EV_VIDEO`, `EV_SOURCE`, `EV_LANG`). `common.py` provides `main(name, frames, render_fn)`: renders to the work dir, encodes BT.709-tagged mp4 to `_source/clips/<name>[-<lang>].mp4`, writes `{frames, w, h}` into the video's `clips.json` atomically.
- Model IDs, endpoint and prices only in `prices.py` / one `services.py` constants block.

- [ ] **Step 1: Failing tests:** `test_art_writes_take_logs_spend_and_credit`, `test_art_refuses_over_cap`, `test_music_writes_bed_and_prompt`, `test_commons_refuses_cc_by_sa`, `test_commons_writes_credit`, `test_blender_command_line` (fake runner sees the argument list and env), `test_common_writes_clips_json_atomically` (import `common.py` with a fake `bpy`).
- [ ] **Step 2: Run** `uv run pytest -q tests/test_ev_assets.py` — Expected: FAIL.
- [ ] **Step 3: Implement**; CLI `art <slug> <name> [--cap]`, `music <slug> <n> [--cap]`, `commons search <query>`, `commons get <slug> <title>`, `blender <slug> <script> still|render [--lang]`.
- [ ] **Step 4: Run** — Expected: PASS; suite green.
- [ ] **Step 5: Commit** `explainer-videos: assets`.

### Task 10: The notes page

**Files:**
- Create: `explainer-videos/scripts/explainer/{notes.py,notes.html}`
- Test: `tests/test_ev_notes.py`

**Interfaces:**
- Consumes: the timeline (scene ids, titles, starts), the newest film in results (or `--video`).
- Produces: `serve(video, lang, mp4, port=8655, open_browser=False)` — adapted from music-video's `video/sections.py` + `sections.html`: scenes from the timeline, posters and filmstrip via ffmpeg into the work dir, byte-range video serving, 127.0.0.1 only with the host check, `POST /api/notes` storing `notes/notes.json` and `notes/frames/n<N>.jpg`; song wording, lyrics, variant requests and legacy notes removed. `read_notes(video) -> list[dict]`.

- [ ] **Step 1: Failing tests** (port the relevant ones from `test_mv_sections.py`): `test_scenes_from_timeline`, `test_rejects_foreign_host`, `test_range_request`, `test_post_note_saves_frame_and_json`, `test_notes_cli_lists`.
- [ ] **Step 2: Run** `uv run pytest -q tests/test_ev_notes.py` — Expected: FAIL.
- [ ] **Step 3: Implement**; CLI `notes <slug> serve [--video] [--port] [--open]`, `notes <slug> [--json]`.
- [ ] **Step 4: Run** — Expected: PASS; suite green.
- [ ] **Step 5: Commit** `explainer-videos: notes page`.

### Task 11: YouTube package

**Files:**
- Create: `explainer-videos/scripts/explainer/youtube.py`, `explainer-videos/engine/template/youtube.md`
- Test: `tests/test_ev_youtube.py`

**Interfaces:**
- Consumes: timeline, `parse_sources`, `_source/credits.json`, the video's `youtube.md` (`## Title options`, `## Description`, `## Notes on simplifications`, per language sections), `thumbs.tsx` compositions.
- Produces: `captions(video, lang) -> (srt, vtt)` (cues from word timings, at most 2 lines of `style.caption_chars`); `description(video, lang) -> (description_txt, pinned_txt)` (chapters from scene starts rounded down, first at 0:00; credits; sources go to the pinned comment); `check_limits(desc, chapters, total)` raising with every problem (5,000 characters and bytes, no `<` or `>`, title ≤ 100, ≥ 3 chapters each ≥ 10 s, the `[S#]` list equals `sources.md`'s); `thumbs(video, lang)` (renders each `Thumb*` composition at 1280×720 over film frames, < 2 MB, previews at 320 and 168 px); `page(video) -> Path` (offline `youtube/index.html` with Copy buttons).

- [ ] **Step 1: Failing tests:** `test_srt_and_vtt_from_words`, `test_caption_lines_respect_limit`, `test_chapters_start_at_zero_and_round_down`, `test_limits_reject_angle_brackets`, `test_limits_reject_short_chapter`, `test_sources_go_to_pinned_comment`, `test_sources_mismatch_detected`, `test_page_lists_files`.
- [ ] **Step 2: Run** `uv run pytest -q tests/test_ev_youtube.py` — Expected: FAIL.
- [ ] **Step 3: Implement**; CLI `youtube <slug> captions|description|thumbs|page|all [--lang]`.
- [ ] **Step 4: Run** — Expected: PASS; suite green.
- [ ] **Step 5: Commit** `explainer-videos: YouTube package`.

### Task 12: Skills and their references

**Files:**
- Create: `explainer-videos/skills/make/SKILL.md`, `explainer-videos/skills/make/references/{brief,research,script,visuals,remotion,blender,narration,review,finish,youtube,languages,style,spending}.md`, `explainer-videos/skills/research/SKILL.md`, `explainer-videos/skills/setup/SKILL.md`
- Test: `tests/test_ev_skills.py`

**Interfaces:**
- Consumes: every CLI command from Tasks 1–11.
- Produces: `make` walks the eight stages and their gates (spec table), resumes from the files present, records decisions in `report.md`, writes every paid step to `spend.md` first, never uploads; `research` builds `sources.md` (open and read every source, record how much was read and the supporting words, list what could not be verified); `setup` runs doctor, init and keys. References carry the spec's "Skill guidance" list, generalised and with no reference-film content.

- [ ] **Step 1: Failing tests** (port `test_mv_skills.py`): frontmatter `name` matches folder and `description` starts with "Use "; every `uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" <cmd>` names a real subcommand; no bash-only syntax; reference links resolve; `test_make_names_every_stage` (the eight stage names appear in `make/SKILL.md`).
- [ ] **Step 2: Run** `uv run pytest -q tests/test_ev_skills.py` — Expected: FAIL.
- [ ] **Step 3: Write** the skills and references.
- [ ] **Step 4: Run** — Expected: PASS; suite green; `EV_PUBLISH=1 uv run pytest -q tests/test_ev_privacy.py` PASS once Task 13's denylist exists.
- [ ] **Step 5: Commit** `explainer-videos: skills`.

### Task 13: Privacy denylist covers the reference films (private repo)

**Files (private projects repo, its own branch, its Tier B flow):**
- Modify: `scripts/private-terms.py` to read the `explainers/` folder: titles, slugs, `## Scene` titles, distinctive phrases (narration sentences of eight or more words), source URLs and their host-specific paths, file names under `video/public` and `_source` listings; never single common words.
- Then rebuild `~/Projects/plugins/.private-terms.txt` and run `EV_PUBLISH=1 uv run pytest -q tests/test_ev_privacy.py tests/test_mv_privacy.py` in the plugin worktree.

- [ ] **Step 1:** Add a test in the private repo (its own test style) that the denylist built from a fixture `explainers/x/` folder contains the slug and a long phrase and not the word "light".
- [ ] **Step 2:** Run it — Expected: FAIL.
- [ ] **Step 3:** Implement; rebuild the denylist.
- [ ] **Step 4:** Run it, then both privacy tests with `EV_PUBLISH=1` — Expected: PASS. A hit on a common word the plugin needs goes into `ALLOW` with a comment; a hit on real reference-film content is removed from the plugin.
- [ ] **Step 5:** Commit in the private repo; merge to its `main` (Tier B, private, a check-only script change).

### Task 14: Acceptance — rebuild the 8-minute reference film (private repo, $0)

Work on a new private branch off the film's commit named in the spec. Never merged; deleted after the result is recorded in the private ledger.

- [ ] **Step 1:** Copy the version-2 renders aside under a frozen name (`*.v2-frozen.*`) and record their duration and loudness with `measure`.
- [ ] **Step 2:** `init` a scratch project folder in the private repo's worktree; `new` the film's slug; move in its `script.md` (sources section split into `sources.md`), holds, `style.md` with its rules, theme, parts and scenes changed to import `@ev/kit`; point `_source` at the existing paid media by a link (no copies, no paid calls); pin the takes the version-2 render used.
- [ ] **Step 3:** Run `script check`, `sources check`, `names check`, `numbers check`, `timeline`, `cues check`, `typecheck`, `stills --cues` for every scene — Expected: all clean.
- [ ] **Step 4:** `render final --as <slug>.ev`, `render music <bed-3>`, `measure` — Expected: duration within 0.1 s and loudness within 0.5 LU of the frozen render; stills at every cue compared side by side with the frozen film's frames at the same times; every visible difference is listed and explained as a deliberate kit change, or fixed in the plugin.
- [ ] **Step 5:** Record the result (numbers, the list of differences) in the private ledger; delete the branch.

### Task 15: Acceptance — slice of the 17-minute reference film (private repo, $0)

- [ ] **Step 1:** Choose one scene that has a Blender clip timed to the narration and typeset maths, from the published `main` of the private repo, in both its languages.
- [ ] **Step 2:** Port that scene, its takes (both languages, linked), its holds, its `cues.pt-BR.json` entries and its Blender script (changed to `common.py` and `cuelib.py` from the engine) into a scratch video.
- [ ] **Step 3:** `blender … render` for both languages, `timeline --lang` both, `cues check --lang pt-BR`, `strings check`, `stills --cues` both languages — Expected: clean.
- [ ] **Step 4:** `render final` for the scene alone in both languages; compare stills with the published film at the same narration words — Expected: no unexplained difference.
- [ ] **Step 5:** Record in the private ledger; delete the scratch branch.

### Task 16: Acceptance — the 1-minute sample, "Why the sky is blue" (cap $3.00)

The builder stands in for the owner at every gate and records each decision in the sample's `report.md`, except the voice.

- [ ] **Step 1:** `new sky-blue`; write the brief (1 minute, general audience, English, neutral style file, cap 3.00).
- [ ] **Step 2:** Research through the `research` skill: public-domain or openly licensed sources, each opened and read; `sources check` clean.
- [ ] **Step 3:** Script (about 150 words: a hook in the first seconds, three short scenes, chapters); `script check`, `names check`, `numbers check` clean.
- [ ] **Step 4:** Plan: drawn graphics, Commons PD/CC0 pictures, one simple Blender shot (sunlight through a slab of air, blue scattered), at most 4 generated pictures; prices written against the cap.
- [ ] **Step 5:** `narration sample` with three ElevenLabs library voices on the opening line (about $0.10) and **ask the owner to pick** (the only stop). Then `narration record` per scene, `check`, `transcribe`, `use`.
- [ ] **Step 6:** Scenes in Remotion, the Blender clip, `timeline`, `cues check`, `stills --cues`, `render rough`, notes reviewed by the builder against the brief, `render final`, `music` (one Lyria bed), `measure`, `transcribe-film`, `youtube all`.
- [ ] **Step 7:** Copy the sample's text and scene code (no media) into `explainer-videos/examples/sample/`; privacy test with `EV_PUBLISH=1`; the spend total in its `report.md` (≤ $3.00).
- [ ] **Step 8:** Commit `explainer-videos: 1-minute sample`.

### Task 17: Final review, merge and push

- [ ] **Step 1:** `uv run pytest -q`, `uv run pytest -q -m engine tests/test_ev_*`, `EV_PUBLISH=1 uv run pytest -q tests/test_ev_privacy.py tests/test_mv_privacy.py` — Expected: all PASS.
- [ ] **Step 2:** Whole-branch review by a fresh reviewer on the most capable model; fix Critical and Important findings in one pass, each with a failing test first.
- [ ] **Step 3:** Merge `explainer-videos` into `main` (Tier B: direct merge, no PR) and push. CI on GitHub runs `uv run pytest -q` on macOS and Windows — Expected: green; a Windows-only failure in a macOS-first test is marked skip-on-Windows with a reason, not ignored.
- [ ] **Step 4:** Remove the worktree; final message lists rulings, deferred minors, spend, and where the sample film is for the owner to watch.
