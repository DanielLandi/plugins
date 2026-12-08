#!/bin/sh
# Install the "reconstruct-building" skill into agent CLIs that read skills from a folder
# (Claude Code, Codex, Gemini/Antigravity), for agents without plugin support.
#
# Usage:
#   curl -fsSL https://raw.githubusercontent.com/DanielLandi/plugins/main/building-reconstruction/install.sh | sh
#   ... | sh -s -- --project          # into ./.claude/skills and ./skills of the current folder
#   ... | sh -s -- --claude | --gemini | --codex | --all
#
# Plain POSIX sh, so it also runs when piped to sh (dash on Linux).
# A folder that still holds the old recreate-batatais-scene skill (this plugin's former name) has it
# removed, so an outdated copy of the old recipe does not linger beside the new skill.
# BUILDING_RECONSTRUCTION_BASE_URL overrides where files are fetched from (tests use a file:// URL).

set -eu

BASE_URL="${BUILDING_RECONSTRUCTION_BASE_URL:-https://raw.githubusercontent.com/DanielLandi/plugins/main}"
SKILL_NAME="reconstruct-building"
SKILL_URL="$BASE_URL/building-reconstruction/skills/$SKILL_NAME"
SKILL_FILES="SKILL.md references/evidence.md references/modelling.md references/example-batatais.md"
OLD_NAME="recreate-batatais-scene"

say() { printf '\033[1;32m==> %s\033[0m\n' "$*"; }
info() { printf '    %s\n' "$*"; }
warn() { printf '\033[1;33m[!] %s\033[0m\n' "$*"; }

usage() {
  echo "Install the building-reconstruction skill ($SKILL_NAME) into your agent CLI."
  echo "Usage: curl -fsSL https://raw.githubusercontent.com/DanielLandi/plugins/main/building-reconstruction/install.sh | sh -s -- [options]"
  echo "Options:"
  echo "  --claude, --gemini (--antigravity), --codex (--chatgpt), --all   choose the CLI (default: every CLI found)"
  echo "  --project          install into the current folder instead of your home folder"
}

target="auto"
project_mode=0

for arg in "$@"; do
  case "$arg" in
    --claude) target="claude" ;;
    --gemini|--antigravity) target="gemini" ;;
    --codex|--chatgpt) target="codex" ;;
    --all) target="all" ;;
    --project) project_mode=1 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "error: unknown option $arg (see --help)" >&2; exit 2 ;;
  esac
done

fetch() {
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL "$1" -o "$2"
  elif command -v wget >/dev/null 2>&1; then
    wget -qO "$2" "$1"
  else
    echo "error: curl or wget is required" >&2
    exit 1
  fi
}

say "Downloading the building-reconstruction skill..."
STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT
for rel in $SKILL_FILES; do
  mkdir -p "$STAGE/$SKILL_NAME/$(dirname "$rel")"
  fetch "$SKILL_URL/$rel" "$STAGE/$SKILL_NAME/$rel"
done

installed_any=0

install_to() {
  root="$1"
  mkdir -p "$root"
  rm -rf "${root:?}/$SKILL_NAME"
  cp -R "$STAGE/$SKILL_NAME" "$root/$SKILL_NAME"
  info "Installed for $2: $root/$SKILL_NAME"
  if [ -d "$root/$OLD_NAME" ]; then
    rm -rf "${root:?}/$OLD_NAME"
    info "Removed the old $OLD_NAME skill (now $SKILL_NAME): $root/$OLD_NAME"
  fi
  installed_any=1
}

wants() {
  [ "$target" = "$1" ] || [ "$target" = "all" ] || { [ "$target" = "auto" ] && [ -d "$HOME/.$1" ]; }
}

if [ "$project_mode" = 1 ]; then
  install_to ".claude/skills" "Claude Code (project)"
  install_to "skills" "Codex / Gemini / other agents (project)"
else
  if wants claude; then install_to "$HOME/.claude/skills" "Claude Code"; fi
  if wants gemini; then install_to "$HOME/.gemini/skills" "Antigravity / Gemini"; fi
  if wants codex; then install_to "$HOME/.codex/skills" "Codex"; fi
  if [ "$installed_any" = 0 ]; then
    warn "No agent CLI folder found in your home folder. Installing into the current folder..."
    install_to ".claude/skills" "Claude Code (local)"
    install_to "skills" "Portable skills (local)"
  fi
fi

say "Done!"
echo ""
echo "Restart your agent session, then ask it, for example (Blender MCP is optional; background Blender also works):"
echo ""
echo '  "Use the reconstruct-building skill to reconstruct <building, town> in Blender from maps and photographs."'
echo ""
