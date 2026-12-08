# terrain-3d

Build a 3D model of real terrain and vegetation from a coordinate, and the pieces for a web page that presents it.

- **A terrain and vegetation study** around any WGS84 point: a Y-up terrain OBJ with simplified trees, hedges and
  shrubs, projected GeoTIFFs (height, land cover, canopy height, dated imagery) and a `study.json` with the frame,
  sources, credits and hashes. It is made for rural areas, and for Brazil it can tell coffee, sugarcane and planted
  forest apart with the MapBiomas inventory. Another region's crop or forest map can be plugged in.
- **A guide to the detailed recreation**: outlines, planting rows, woodland, buildings at the confidence the sources
  allow, camera paths, and the page where visitors orbit, walk, fly or ride.
- **A portable bicycle simulation** for that page: fixed-step physics on any terrain-height function, a Three.js
  cyclist and a phone thumbstick, with headless tests.

The plugin holds only the general tools. Each place you model (its coordinates, outline, renders, page texts) stays in
your own project folder.

## Made with this plugin

Two rural places in Brazil, built with this workflow and published on haik.world:

- [Sítio Impossíveis da Serra](https://haik.world/models/impossiveis-da-serra/): explore the terrain, buildings and
  farm lanes.
- [Morada da Prata coffee farm](https://haik.world/models/batatais-terrain/): a countryside terrain study and film, with
  a [walk through the coffee farm](https://haik.world/models/batatais-terrain/walk/) and its
  [satellite, planting and canopy maps](https://haik.world/models/batatais-terrain/vegetation/).

## Requirements

- [uv](https://docs.astral.sh/uv/) (it installs Python 3.11+ and the dependencies on first use: NumPy, Rasterio,
  Pillow, certifi).
- Internet access for the public datasets (Copernicus, ESA WorldCover, WRI/Meta canopy heights, Sentinel-2, MapBiomas).
  No account or key.
- Node 20 or newer for the bicycle example and tests.
- Optional: Blender, Unity or a Three.js page to use the results.

macOS and Windows use the same commands.

## Install

Claude Code:

```text
/plugin marketplace add DanielLandi/plugins
/plugin install terrain-3d@daniellandi
```

Codex CLI:

```sh
codex plugin marketplace add https://github.com/DanielLandi/plugins
codex plugin add terrain-3d@daniellandi
```

Then, in any project folder, ask for example: “Use model-terrain-vegetation to build a 2 km study around -21.37,
-45.51 with the Brazilian crop inventory.”

## Use it from another repository

Start Claude Code or Codex in the project that holds your place (a Unity repository, a website, a Blender folder) with
the plugin installed. The skill writes every output there, never into the plugin.

To use a local checkout of this repository instead (for developing the plugin), point the commands at it:

```sh
uv run <plugins checkout>/terrain-3d/scripts/terrain-3d.py paths
uv run <plugins checkout>/terrain-3d/scripts/terrain-3d.py region -21.37 -45.51 gis --width-m 1600 --cell-m 10 --brazil-2021
uv run <plugins checkout>/terrain-3d/scripts/terrain-3d.py bicycle copy <your page folder>
```

`model_region.py` still runs on its own (`uv run --script <plugins checkout>/terrain-3d/scripts/model_region.py
<latitude> <longitude> <new folder>`) for scripts that called it before.

## Commands

| Command | What it does |
|---|---|
| `region <latitude> <longitude> <new folder> [options]` | Builds the study. `--help` lists the options: width and cell size, imagery date or your own imagery, `--brazil-2021`, a regional inventory, `--class-only`, `--no-canopy`. |
| `bicycle copy <folder> [--force]` | Copies `cycle-physics.js`, `cyclist.js` and `thumbstick.js` into a page folder. |
| `bicycle example` / `bicycle test` | Runs the bicycle example (one rider on three slopes) or its tests with Node. |
| `paths` | Prints where the plugin, the region script and the bicycle modules are. |

## Package

- `skills/model-terrain-vegetation/`: the skill and its field guide.
- `scripts/terrain-3d.py`: the command line; `scripts/model_region.py`: the study builder.
- `bicycle/`: the bicycle modules, example, tests, [guide](bicycle/README.md) and [dynamics notes](bicycle/DYNAMICS.md).
- [`CREDITS.md`](CREDITS.md): the datasets and their required notices.

MIT licensed. Datasets keep their own licences; every study lists the credits to carry with it.
