# Building and reviewing (stage 6)

The build turns the script, the takes and the plan into a film, and the review loop turns the person's notes into
the next cut. Two habits carry it: look at stills instead of watching renders, and never touch the file the person
last approved.

## Build complete-first

1. Write every scene in its simplest honest form first (`references/remotion.md`): the right picture at the right
   word, Blender shots as their 2D fallbacks.
2. Render a rough cut of the **whole** film at half size before polishing any one scene, so a watchable film exists
   from start to finish whenever the work stops:

   ```bash
   uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" render <slug> rough
   ```

   It writes `<slug>.rough.mp4` in the results folder and prints the contact sheets (a frame every ten seconds) it
   made in the work folder: look at all of them.
3. Then polish scene by scene, the film's centre first, and add the Blender shots.

## Looking at stills

For each scene, after every change:

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" stills <slug> <scene> --cues
```

Look at every sheet and check, at each cue: the thing the narration names is on screen at that word; no text
overlaps other text, touches a line, a dot or a panel's edge, or runs off the frame; nothing is cut off at the edges;
the palette and type sizes follow the theme; nothing is left empty for long (no stretch of three seconds or more
with nothing new); every number on screen is in the script's table; in a second language, nothing is left in the
first. Use `--every 15` around moments that move fast. Look at a still of every scene you changed, not only the
one a note named.

## The notes page

After a render, open the notes page for the person in the background (it serves until stopped, on 127.0.0.1 only)
and give them the address it prints:

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" notes <slug> serve --open
```

It shows the newest film of the language scene by scene, and each note the person leaves carries the frame it was
left on (and a drawing, if they made one). Read them with:

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" notes <slug> --json
```

## Answering a round of notes

- **Find the cause before the fix.** For each note, work out what produces what the person saw: is it the drawing,
  or the value being drawn? A sudden jump in a picture may be a rendering glitch or a real jump in the data, and
  the fix differs. Say which it was.
- **Decide, don't ask, on an unclear note.** Take the most sensible reading, act on it, and say how you read it
  under **Decided without you**. Ask only when the readings would cost money or undo approved work.
- **Challenge a note that would make the film wrong**, with the source; propose what is true and do that unless the
  person insists.
- **A note that needs a paid step** (a reworded line is a new take of its scene) is drafted in the script and
  priced, and waits for the person's yes.
- **Things left alone on purpose:** if a similar problem exists elsewhere and the note did not name it, say so and
  ask whether to change it too.
- **Render the round under a new name** that starts with the slug, so the approved film is untouched and the notes
  page (which shows the newest film whose name starts with the slug, or the one `--video` names) finds it:

  ```bash
  uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" render <slug> final --as <slug>-round-2
  ```

- Answer the round in `report.md`, one row per note:

  ```text
  | Note | Cause | Change |
  |---|---|---|
  | n3, 1:42: the label covers the curve | the label sat at a fixed height; the curve rises past it in the longer scene | the label follows the curve's top, 40 px above it |
  ```

  Then the checks you ran, the files rendered (with their length and loudness), what was spent, what was not
  checked, and what is worth the person's eye at full speed.

## Before showing anything

Run the checks that apply (`typecheck`, `cues check`, `strings check`, `names check`, `numbers check`), look at the
stills of every changed scene and the new render's contact sheets, and say in `report.md` what nobody has done yet
(watched in motion, listened through). Never show a render you have not looked at.
