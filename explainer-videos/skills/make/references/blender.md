# Blender shots (stage 6)

A Blender shot is a short clip of objects in space, rendered headless and dropped into a scene with `<Clip>`.
Blender is optional: only 3D shots need it (`doctor` says whether it is installed), and every shot has a 2D
fallback in its scene so the film never waits on it.

## The script

One Python script per shot in the video's `blender/` folder. It builds the scene with `bpy`, defines how the scene
looks at frame `f`, and ends by handing over to the plugin's helpers:

```python
import bpy
from common import main          # the plugin's helpers are importable when run through `blender`
from cuelib import Narration     # the narration's timing, the same phrase rules as the scene code

n = Narration(4)                 # scene 4, in the language being rendered
GRAB = n.cue("the crane lifts")  # frame, from the scene's start, at which the phrase starts

def pose(f):
    crane = bpy.data.objects["Crane"]
    crane.location.z = 0.0 if f < GRAB else min(3.0, (f - GRAB) / 30)

main("crane-lift", 240, pose)    # the clip's name and its length in frames (30 a second)
```

- `main(name, frames, pose)` renders as the command line asks and, for a full render, writes
  `_source/clips/<name>.mp4` and records its frames and size in the video's `clips.json`, which `<Clip>` reads.
- Code several shots share (a model, the film's materials and lights) goes in a module of its own in the same
  `blender/` folder, which scripts import by name (`from shapes import drone`). Do not call it `common`, `cuelib`
  or the name of a Python module (`random`, `json`): those names are taken first.
- Clips are encoded and tagged BT.709 by the helper. An untagged clip plays a few levels darker than the page
  around it, so never encode a clip by hand.
- Frames render to the work folder, never into the project. Use EEVEE for speed; lower samples before resolution.
- Use the film's palette from `theme.ts` for materials, so the shot sits in the same world as the drawings.

## Run it

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" blender <slug> <script> still --frame 120
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py" blender <slug> <script> render
```

`still` renders one frame (`--frame`, from 0 to the clip's last frame; default 0) into the work folder and prints
its path: look at a frame where something happens before paying the time of a full `render`. After the render,
look at the clip in place with the scene's stills (`stills <slug> <scene> --cues` and `--every 30`): its start,
middle and end. A long render can run in the background. A script that uses `Narration` needs the timeline, so run
`timeline <slug>` first. `cues check` reads the scripts too: a script that opens one scene's narration
(`Narration(4)`) has its `cue` and `cue_end` phrases checked with that scene's.

A transparent still for `<Cut>` (a 3D model standing on a 2D frame): the script sets
`bpy.context.scene.render.film_transparent = True` and `scene.render.image_settings.color_mode = 'RGBA'`, `still`
renders it, and the printed PNG is copied into `_source/images/<name>.png`, where `Cut src="images/<name>.png"`
finds it. Credit the model in `_source/credits.json` as for a clip.

## Making it look real

- **Models:** build simple objects from primitives; for anything a viewer knows well (a ship, a bicycle, an
  animal), use a model whose licence allows reuse, such as CC0 model libraries or models an agency publishes for
  free. Add each one to `_source/credits.json`, in the shape `references/youtube.md` gives (kind `model`), so the
  description credits it with its link.
- **Physics, not keyframes, where the eye knows the motion:** a falling object, a bouncing ball, a flag in the
  wind. A small simulation in plain Python (a few masses and springs, gravity, collisions with the floor) reads as
  real where a hand-keyed curve reads as a cartoon. When the film teaches the physics, the shot must obey it.
- **A little life:** a hovering or idling object drifts slightly; a camera that is perfectly still for long reads
  as a diagram.
- **Share the data with the 2D drawing:** when a graph and a shot show the same motion, both read the same data
  file, so they cannot disagree.

## When the narration changes

A shot timed with `Narration` follows the take it was rendered for. After a new take of its scene, or in another
language, render it again (`--lang <code>` renders `<name>-<lang>`, which the scene code picks by itself). Keep a
list in `report.md` of the clips that follow the narration and the ones that do not, so a retake re-renders only
what it must.

If a shot fails twice (a crash, the wrong look, or far too slow), use its 2D fallback, say so in `report.md`, and
move on.
