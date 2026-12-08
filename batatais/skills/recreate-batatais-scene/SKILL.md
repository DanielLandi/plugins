---
name: recreate-batatais-scene
description: Old name of the Batatais reconstruction skill, kept so existing installs keep working. Use when asked to recreate, rebuild or extend the Batatais scene (Igreja Matriz de Batatais, its praças and streets) or for "recreate-batatais-scene"; it forwards to the reconstruct-building skill of the building-reconstruction plugin.
---

# Recreate the Batatais scene (renamed)

The Batatais plugin is now **building-reconstruction**: a general method for
reconstructing any building and its surroundings in Blender from maps and photographs,
with the Igreja Matriz de Batatais as its worked example. This skill only forwards.

1. If the `reconstruct-building` skill is available (the `building-reconstruction`
   plugin, or a skill folder of that name), use it for this request, and read its
   `references/example-batatais.md` for the site's sources, frame, coordinate guides
   and features.
2. If it is not installed, tell the user the plugin was renamed and how to add it,
   without installing anything yourself unless they ask:
   - Claude Code: `/plugin marketplace update daniellandi`, then
     `/plugin install building-reconstruction@daniellandi`
   - Codex: `codex plugin add building-reconstruction@daniellandi`
   - Other agents (macOS, Linux):
     `curl -fsSL https://raw.githubusercontent.com/DanielLandi/plugins/main/building-reconstruction/install.sh | bash`
3. If the user wants to go on without installing, read the public skill and follow it:
   https://github.com/DanielLandi/plugins/blob/main/building-reconstruction/skills/reconstruct-building/SKILL.md
   and its worked example
   https://github.com/DanielLandi/plugins/blob/main/building-reconstruction/skills/reconstruct-building/references/example-batatais.md

The `batatais` plugin will keep this pointer; it receives no further method changes.
