#!/usr/bin/env bash
#
# Runs every check that must pass before a commit in atelier-website, on
# the pages assembled from src/ (not compressed, so errors stay readable):
#
#   1. files   every local file the page points to exists
#   2. icons   every icon the page uses is in its SVG sprite
#   3. hosts   the page loads nothing from hosts other than the allowed ones
#   4. script  the install script is valid shell
#   5. tests   the tests of the build's scripts (the release notes) and of
#              the install script
#
# Usage, from anywhere in the repository:
#
#   scripts/check.sh

set -euo pipefail
cd "$(dirname "$0")/.."

# The checks never need the network: the release notes of atelier-desktop are
# read by the real build only.
export RELEASE_NOTES_OFFLINE=1

assembled=$(mktemp -d)
trap 'rm -rf "$assembled"' EXIT

printf '\n\033[1m==> %s\033[0m\n' "Pages"
python3 scripts/build.py "$assembled" >/dev/null
for page in "$assembled"/*.html; do
    python3 scripts/check-page.py "$page"
done

printf '\n\033[1m==> %s\033[0m\n' "Install script"
sh -n "$assembled/install.sh"
echo "$assembled/install.sh: valid"

printf '\n\033[1m==> %s\033[0m\n' "Script tests"
python3 scripts/test-release-notes.py
python3 scripts/test-install.py

printf '\n\033[1;32mAll checks passed.\033[0m\n'
