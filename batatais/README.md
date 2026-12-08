# batatais (renamed to building-reconstruction)

This plugin is now [`building-reconstruction`](../building-reconstruction/README.md): a
general method for reconstructing a building and its surroundings in Blender from maps
and photographs, with the Igreja Matriz de Batatais as its worked example.

`batatais` stays in the marketplace as a small alias so existing installs keep working.
Its only skill, `recreate-batatais-scene`, forwards to `reconstruct-building` and says
how to install it. Install the new plugin instead:

```text
/plugin marketplace update daniellandi
/plugin install building-reconstruction@daniellandi
```

```sh
codex plugin add building-reconstruction@daniellandi
```

You can then remove the alias (`/plugin uninstall batatais@daniellandi`).

`install.sh` stays at its old address because older links point to it. It runs the
[new installer](../building-reconstruction/install.sh) with `--batatais-alias`, which
installs `reconstruct-building` and keeps `recreate-batatais-scene` as a pointer.
