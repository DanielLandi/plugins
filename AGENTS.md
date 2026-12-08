# plugins

Public Claude Code marketplace `daniellandi`. It holds `lesson-videos` (narrated study videos), `music-video`
(theme → Suno song → code-rendered music video), `explainer-videos` (topic → narrated explainer video), `terrain-3d`
(terrain and vegetation studies from a coordinate, plus a portable bicycle for the pages that present them) and
`building-reconstruction` (a Blender reconstruction workflow for a building and its surroundings, also usable in
Codex; renamed from Batatais in December 2026, with no alias left). Users install with
`/plugin marketplace add DanielLandi/plugins` then
`/plugin install lesson-videos@daniellandi`.

## Contribution flow

This is a **Tier B repo** (solo dev tool): work on a short-lived branch off
`main`, run the local test gates below, merge back to `main` directly (no PR
needed), and push. PRs are optional and only opened when asked.

Teachers only receive a change when `lesson-videos/.claude-plugin/plugin.json`
`version` (and the matching entry in `.claude-plugin/marketplace.json` and
`lesson-videos/scripts/lv/__init__.py`) is bumped. Bump it for every
teacher-visible change; `tests/lesson-videos/test_packaging.py` checks the three agree.

**slide2video.com is retired for `lesson-videos`** (since 1.0.7). The website now works with the `slide2video`
plugin (repo slide2video/slide2video-plugin, contract 2) and answers lesson-videos computers with a 426 naming the
switch. `lesson-videos` stays 1.0.x (the website recognises it by version); `pair` and `worker` only print the
move notice. `lesson-videos/site-contract/` is frozen at contract 1 for reference: do not update it or deploy the
website from here.

## Rules

- **Public repo.** Never commit class material (slides, worksheets, student
  work, teacher photos), student data, or API keys. Examples are generated or
  written for the purpose, never copied from real material.
- **Windows and macOS.** Skills call only
  `uv run "${CLAUDE_PLUGIN_ROOT}/scripts/lesson-videos.py" <command>`; no
  bash-only syntax in skills. Python passes `encoding="utf-8"` on every file
  read/write and uses argument lists for subprocesses.
- **Engine API is frozen** (`lesson-videos/engine/engine.js`): skills,
  `guide.md` and existing chapters depend on it. Add helpers, never rename.
- **Model IDs and prices** live only in `lesson-videos/scripts/lv/config.py`.

## Work tracking

GitHub Issues is the single source of truth for pending work. Capture
follow-ups with the `inbox` skill. For sandboxed sessions pass
`-R DanielLandi/plugins` to `gh`.

## Build & test

```bash
# setup (once): uv installs Python and deps on first run
uv run lesson-videos/scripts/lesson-videos.py doctor --no-keys
uv run python -m playwright install chromium   # same browser for the test env
# test (THE gate before merging):
uv run pytest -q
# one plugin's tests:
uv run pytest -q tests/music-video
# run a command the way the skills do:
uv run lesson-videos/scripts/lesson-videos.py --help
```

Tests live in one folder per plugin: `tests/lesson-videos/`, `tests/music-video/`, `tests/explainer-videos/`,
`tests/building-reconstruction/` and `tests/terrain-3d/`. `tests/conftest.py` is shared (`REPO`, the isolated
lesson-videos home, the fixture modules); `pyproject.toml` puts every test folder on the import path, so test file
names must stay unique across folders (keep the plugin prefixes `test_mv_`, `test_ev_`, `test_br_`, `test_t3_`;
lesson-videos' files have none).

## External services

See [`SERVICES.md`](./SERVICES.md) — update it in the same commit whenever a
service dependency is added, removed, or re-keyed.

## building-reconstruction ownership

`building-reconstruction/` is the canonical public package (renamed from Batatais; the old folder is gone). Keep its
skill and compatibility installer here; do not maintain recipe copies in Blender or HAIK. Bump both manifests
(`.claude-plugin/plugin.json` and `plugin.json`) and its marketplace version together when the package changes;
`tests/building-reconstruction/test_br_packaging.py` checks them.

- **Building-agnostic method.** `skills/reconstruct-building/SKILL.md` and its `references/` describe the general
  method; place names belong only in `references/example-batatais.md`, the worked example (the test enforces it).
- **Installer file list.** `install.sh` fetches the files named in `SKILL_FILES`; add a new skill file there too.
- **POSIX installer.** HAIK's old Batatais installer URL redirects to `install.sh` and runs it as `curl ... | sh`
  with no arguments, so keep it plain POSIX sh (no bash arrays or `pipefail`);
  `tests/building-reconstruction/test_br_install.py` runs it under `sh` and `dash`. It removes a leftover
  `recreate-batatais-scene` skill folder where it installs.
- **Privacy:** the method came from a private Blender project. Copy no private assets, paths, names or sites from
  it; `tests/building-reconstruction/test_br_privacy.py` scans the package and its tests (with `.private-terms.txt`
  when present).

## music-video

- **macOS-first.** The published commands avoid bash-only syntax so Windows can follow, but only macOS is tested.
  Skills call only `uv run "${CLAUDE_PLUGIN_ROOT}/scripts/music-video.py" <command>`.
- **Version bump:** `music-video/.claude-plugin/plugin.json`, its `.claude-plugin/marketplace.json` entry and
  `music-video/scripts/musicvideo/__init__.py` agree; `tests/music-video/test_mv_packaging.py` checks them.
- **Privacy:** the plugin and its tests (`tests/music-video/`) contain nothing personal and no seasonal-holiday
  references. `tests/music-video/test_mv_privacy.py` scans them with the local, gitignored
  `.private-terms.txt` (kept by the maintainer, never committed) plus generic checks for home paths,
  emails and tokens. A publish runs `MV_PUBLISH=1 uv run pytest -q`, which fails without the denylist.
- **Vendored code:** `music-video/studio/transitions/` is MIT code from remotion-transitions. Never edit it;
  re-vendor with `music-video/studio/tools/vendor-transitions.sh`.
- **Folders:** project (specs, albums, video code), install (`~/Library/Application Support/music-video/`: the
  engine and models), work (`~/Library/Caches/music-video/work/`), results (`results_dir`). Nothing is written into
  the plugin folder.
- **The engine's own gate** (needs the engine installed once):
  `uv run music-video/scripts/music-video.py doctor`, then `npm test` in the engine folder it prints, and
  `uv run pytest -m studio -q` (a fresh workspace renders a still). The plain `uv run pytest -q` skips it.

## explainer-videos

- **macOS-first.** Skills call only `uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" <command>`; no
  `$(`, `&&`, `||`, `cd`, `export` or line-continuation backslashes in skill shell lines.
- **Version bump:** `explainer-videos/.claude-plugin/plugin.json`, its `.claude-plugin/marketplace.json` entry and
  `explainer-videos/scripts/explainer/__init__.py` agree; `tests/explainer-videos/test_ev_packaging.py` checks them.
- **Privacy:** the plugin and its tests (`tests/explainer-videos/`) contain nothing personal: no owner name, home
  paths, private project names or reference-film content. `tests/explainer-videos/test_ev_privacy.py` scans them
  with the local, gitignored `.private-terms.txt` plus generic checks for home paths, emails and tokens. A publish
  runs `EV_PUBLISH=1 uv run pytest -q`, which fails without the denylist.
- **Folders:** project (`EXPLAINER_VIDEOS_HOME`), install (`~/Library/Application Support/explainer-videos/`: the
  engine), work (`~/Library/Caches/explainer-videos/work/`), results (`~/Movies/Explainers`). Nothing is written
  into the plugin folder. Test overrides: `EV_SETTINGS`, `EV_INSTALL_DIR`, `EV_CACHE_DIR`.
- **The engine's own gate** (needs the engine installed once): `uv run pytest -m engine -q`. The plain
  `uv run pytest -q` skips it.

## terrain-3d

- **Moved from the private Unity repo** (2026-12-07): only the general engine lives here (the study builder, the skill
  and its field guide, the bicycle). Each place's coordinates, outlines, renders and page content stay in the project
  that models it; Unity calls this plugin from `~/Projects/plugins/terrain-3d` or the installed copy.
- **Version bump:** `terrain-3d/.claude-plugin/plugin.json`, `terrain-3d/plugin.json` (portable, for Codex), its
  `.claude-plugin/marketplace.json` entry and `__version__` in `terrain-3d/scripts/terrain-3d.py` agree;
  `tests/terrain-3d/test_t3_packaging.py` checks them.
- **Privacy:** `tests/terrain-3d/test_t3_privacy.py` scans the plugin and its tests with the local, gitignored
  `.private-terms-terrain.txt` (place, property, owner and file names and coordinates from the private projects),
  plus home paths, emails, tokens and any latitude/longitude pair with three or more decimals (public examples use two).
  A publish runs `T3_PUBLISH=1 uv run pytest -q tests/terrain-3d/test_t3_privacy.py`, which fails without the
  denylist.
- **Tests:** `uv run pytest -q tests/terrain-3d`; the bicycle tests need Node (skipped without it).
