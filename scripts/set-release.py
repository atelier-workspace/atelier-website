"""Records a new release of the app in `src/release.json`, and its
release notes in `src/release-notes/` (ADR 0050).

The release workflow (`.github/workflows/app-release.yml`) runs it when
`atelier-desktop` publishes a release; it can also be run by hand. The tag
and the date come from outside the repository, so both are checked before
anything is written.

The notes are `atelier-desktop/release-notes/X.Y.Z.md` at the release's
tag. They are stored as `src/release-notes/X.Y.Z.md`, with the release's
date written under their title, and checked by the build like every other
version.

Usage: python3 scripts/set-release.py v0.1.0 2026-12-14 [release notes file]
"""

from __future__ import annotations

import datetime
import json
import re
import sys
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent / "src"
RELEASE_FILE = SOURCE / "release.json"
NOTES_FOLDER = SOURCE / "release-notes"
# The tags of `atelier-desktop`: v0.1.0, v0.1.0-rc.1, v0.0.1-alpha…
TAG = re.compile(r"v\d+\.\d+\.\d+(-[0-9A-Za-z.]+)?")


def store_notes(notes_file: Path, tag: str, date: str) -> None:
    """Copies the release's notes into `src/release-notes/`, with its date
    on the line after the title, where the page reads it."""
    version = tag.removeprefix("v")
    lines = notes_file.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0] != f"# Atelier {version}":
        sys.exit(f"error: {notes_file} must start with '# Atelier {version}'")
    NOTES_FOLDER.mkdir(exist_ok=True)
    stored = NOTES_FOLDER / f"{version}.md"
    stored.write_text("\n".join([lines[0], f"Date: {date}", *lines[1:]]) + "\n", encoding="utf-8")
    print(f"release-notes/{stored.name}: the notes of {tag}")


def main() -> None:
    if len(sys.argv) not in (3, 4):
        sys.exit("usage: set-release.py <tag> <date as YYYY-MM-DD> [release notes file]")
    tag, date = sys.argv[1], sys.argv[2]
    if not TAG.fullmatch(tag):
        sys.exit(f"error: '{tag}' doesn't look like a release tag (v0.1.0, v0.1.0-rc.1…)")
    try:
        datetime.date.fromisoformat(date)
    except ValueError:
        sys.exit(f"error: '{date}' isn't a date written YYYY-MM-DD")
    RELEASE_FILE.write_text(json.dumps({"tag": tag, "date": date}, indent=2) + "\n", encoding="utf-8")
    print(f"release.json: {tag}, {date}")
    if len(sys.argv) == 4:
        store_notes(Path(sys.argv[3]), tag, date)


if __name__ == "__main__":
    main()
