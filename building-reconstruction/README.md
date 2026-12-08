# building-reconstruction: a scripted Blender reconstruction method

A public workflow for reconstructing a real building and its surroundings (its block,
streets, squares, gardens and nearby frontages) in Blender from maps and photographic
evidence. OpenStreetMap places things, photographs shape them, and Python scripts
generate every object, so the model can be rebuilt, corrected and extended.

The worked example is the Igreja Matriz de Batatais (Brazil), its two praças and the
streets around them; see the [published reconstructions](https://haik.world/models/batatais/about/).
This plugin was called `batatais` until December 2026. The old name has been removed;
install `building-reconstruction` instead (and `/plugin uninstall batatais@daniellandi` if
you still have it).

This plugin contains instructions, not a model, generators, photographs or `.blend`
files. Your agent writes a new reconstruction for your site. Blender and an agent with
file and command access are needed to build; Blender MCP is optional. Installation does
not install Blender or any addon, or start a render.

## Made with this plugin

Two reconstructions of the Igreja Matriz de Batatais from the same brief, published on haik.world:

- [Fable](https://haik.world/models/batatais/about/fable/): building a procedural city in Blender with AI, with a
  flight from the church garden to the town horizon.
- [Astra](https://haik.world/models/batatais/about/astra/): Batatais rebuilt from the references, from the garden to
  the streets around it.

Explore either one in the [3D viewer](https://haik.world/models/batatais/).

## Claude Code

Install directly from the marketplace URL in your terminal:

```sh
claude plugin install building-reconstruction --marketplace https://github.com/DanielLandi/plugins
```

Or, inside Claude Code:

```text
/plugin marketplace add DanielLandi/plugins
/plugin install building-reconstruction@daniellandi
```

Then ask, for example: “Use the reconstruct-building skill to reconstruct the town hall
of <your town> and the square in front of it.”

## Codex CLI

```sh
codex plugin marketplace add https://github.com/DanielLandi/plugins
codex plugin add building-reconstruction@daniellandi
```

Use a current CLI with plugin support. Codex recognizes this repository's Claude
marketplace catalog; the plugin also supplies a portable `plugin.json` manifest.
Restart the agent session if newly installed skills are not yet listed.

## Other agents

Agents that read skills from a folder (macOS, Linux or another Bash environment):

```sh
curl -fsSL https://raw.githubusercontent.com/DanielLandi/plugins/main/building-reconstruction/install.sh | sh
```

Options (after `sh -s --`): `--claude`, `--gemini`, `--codex`, `--all`, `--project` (into
the current folder). It also removes an old `recreate-batatais-scene` skill folder it
finds. Or paste this into an agent with access to public GitHub:

```text
Install the building-reconstruction plugin from https://github.com/DanielLandi/plugins/tree/main/building-reconstruction for this CLI. Read its README and skills/reconstruct-building/SKILL.md, use this CLI's supported plugin or skill installation mechanism, and do not start building yet.
```

## Package

- `skills/reconstruct-building/SKILL.md`: the workflow, in passes, with its checks.
- `skills/reconstruct-building/references/evidence.md`: map data, the site frame,
  photographs and documents, elevation, the source ledger.
- `skills/reconstruct-building/references/modelling.md`: scene structure, lots and
  frontages, massing, facades, roofs, materials, planting, cameras, export.
- `skills/reconstruct-building/references/example-batatais.md`: the worked example.
- `install.sh`: the folder-based installer above.
- `.claude-plugin/plugin.json`: Claude Code manifest; `plugin.json`: portable manifest.

Instructions are MIT licensed. Third-party reference imagery and model or rendered
assets are not included and keep their own licences.

## Single source of truth

Maintain the method only in this package. Other projects reference these files
instead of keeping their own copy. Installed agent packages are distribution copies managed by their host CLI.
