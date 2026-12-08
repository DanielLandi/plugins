#!/usr/bin/env bash
# The batatais plugin was renamed building-reconstruction. This installer URL stays for old links
# (HAIK's former installer URLs redirect here): it runs the new installer with --batatais-alias, which
# installs the reconstruct-building skill and keeps recreate-batatais-scene as a pointer to it.
# Options are passed through: --claude, --gemini, --codex, --all, --project, --help.

set -euo pipefail

BASE_URL="${BUILDING_RECONSTRUCTION_BASE_URL:-https://raw.githubusercontent.com/DanielLandi/plugins/main}"
INSTALLER_URL="$BASE_URL/building-reconstruction/install.sh"

printf '\033[1;33m[!] %s\033[0m\n' "Batatais was renamed building-reconstruction. Installing it, with recreate-batatais-scene kept as a pointer."

script=$(mktemp)
trap 'rm -f "$script"' EXIT
if command -v curl >/dev/null 2>&1; then
  curl -fsSL "$INSTALLER_URL" -o "$script"
elif command -v wget >/dev/null 2>&1; then
  wget -qO "$script" "$INSTALLER_URL"
else
  echo "error: curl or wget is required" >&2
  exit 1
fi

bash "$script" --batatais-alias "$@"
