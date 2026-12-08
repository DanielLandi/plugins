---
name: setup
description: Use once per computer before making explainer videos, or whenever explainer-videos says a tool, the explainers folder or a key is missing. Checks the tools and installs the video engine, creates the explainers folder, and saves the ElevenLabs and Gemini API keys without ever showing them in the chat. Also use it when the person says they copied a key and want it saved.
---

# explainer-videos setup

Explain each step in one or two plain sentences, do the technical work yourself, and ask the person only to choose
folders, sign in on websites and copy keys.

Every command is the plugin's CLI: `uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" <command>`. If `uv`
itself is missing, ask the person to install it from https://docs.astral.sh/uv/getting-started/installation/ and
then restart Claude Code.

**Never ask for an API key in the chat, and never read or print the keys file.** If the person pastes a key into
the chat anyway, tell them the safest thing is to delete that key on the service's website and create a new one.

## 1. Doctor

The first run installs the video engine (Remotion and its packages) into the plugin's install folder and can take
several minutes: run it with a long timeout, and simply run it again if it times out.

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" doctor --no-keys
```

Each line starts with `ok`, `fix` (must be fixed before making videos), `todo` (a step not done yet) or `note`
(optional or for information). For each `fix`, do what the line says; the usual ones are Node.js 20 or newer and
ffmpeg (on macOS `brew install ffmpeg`), which the person installs. Optional: Blender (only for 3D shots) and the
local speech model for transcript checks (fetched by itself on a Mac with Apple Silicon).

Tell the person once: the video engine is Remotion, free for individuals and companies of up to three people;
larger companies need a Remotion company licence (the plugin's README links it).

## 2. The explainers folder

Ask where their explainers should live, with defaults: the project folder (documents and scene code, small; default
`~/Documents/Explainer Videos`) and the results folder (finished films and paid media, large; default
`~/Movies/Explainers`). Then:

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" init --path "<project folder>" --results-dir "<results folder>"
```

Leave out `--results-dir` to take the default. The folder's `config.yaml` can later name a `house_style` (a
`style.md` copied into every new video), a `keys_file` (a keys file the person already keeps elsewhere) and a
`work_dir` (working files; the system's cache folder by default).

## 3. Keys

Two services, both paid, both in the person's own accounts:

- **ElevenLabs** (narration): https://elevenlabs.io/app/developers/api-keys. A restricted key needs Text to Speech
  and, to list voices and show the remaining credits, Voices and User read access. Suggest a credit limit on the
  key.
- **Gemini** (generated pictures and music beds): https://aistudio.google.com/api-keys. It needs billing turned on
  in Google AI Studio; suggest a monthly spend cap there.

Either can wait: a film needs ElevenLabs only from the recording stage, and Gemini only for generated pictures or
music. To save a key, the person copies it on the website and you run (the key is read from the clipboard, checked
for its shape, saved, and the clipboard cleared; it is never shown):

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" keys paste elevenlabs
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" keys paste gemini
```

Or they paste it into the keys file themselves: this prints the file's path (creating it, private to them) and
which keys are set, masked:

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" keys
```

Ask them to open that file in a text editor, paste each key right after its `=`, save and close it, and tell you.

## 4. Check

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" keys check
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" doctor
```

`keys check` calls each service once, free, and says in plain words whether the key works. Read the result to the
person. A key not set yet is fine for now; say which stages will need it.

## 5. Done

Summarise what is ready, what was skipped, and the next step: `/explainer-videos:make` with the topic they have in
mind.
