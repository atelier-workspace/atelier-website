"""Records a new release of the app in `src/release.json`: the version and
the date the download buttons and the home page show.

The release workflow (`.github/workflows/app-release.yml`) runs it when
`atelier-desktop` publishes a release; it can also be run by hand. The tag
and the date come from outside the repository, so both are checked before
anything is written.

The release notes aren't stored here: the build reads them from
`atelier-desktop` at each release's tag (`release_notes.gather_notes`,
ADR 0050).

Usage: python3 scripts/set-release.py v0.1.0 2026-12-14
"""

from __future__ import annotations

import datetime
import json
import re
import sys
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent / "src"
RELEASE_FILE = SOURCE / "release.json"
# The tags of `atelier-desktop`: v0.1.0, v0.1.0-rc.1, v0.0.1-alpha…
TAG = re.compile(r"v\d+\.\d+\.\d+(-[0-9A-Za-z.]+)?")


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit("usage: set-release.py <tag> <date as YYYY-MM-DD>")
    tag, date = sys.argv[1], sys.argv[2]
    if not TAG.fullmatch(tag):
        sys.exit(f"error: '{tag}' doesn't look like a release tag (v0.1.0, v0.1.0-rc.1…)")
    try:
        datetime.date.fromisoformat(date)
    except ValueError:
        sys.exit(f"error: '{date}' isn't a date written YYYY-MM-DD")
    RELEASE_FILE.write_text(json.dumps({"tag": tag, "date": date}, indent=2) + "\n", encoding="utf-8")
    print(f"release.json: {tag}, {date}")


if __name__ == "__main__":
    main()
