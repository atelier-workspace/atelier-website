"""Records a new release of the app in `src/release.json`: the version and
the date the download buttons and the home page show, and the checksums of
the files the install script (`src/install.sh`) downloads, read from the
release's `SHA256SUMS.txt` (needs the network).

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
import urllib.request
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent / "src"
RELEASE_FILE = SOURCE / "release.json"
# The tags of `atelier-desktop`: v0.1.0, v0.1.0-rc.1, v0.0.1-alpha…
TAG = re.compile(r"v\d+\.\d+\.\d+(-[0-9A-Za-z.]+)?")
CHECKSUMS_ADDRESS = "https://github.com/atelier-workspace/atelier-desktop/releases/download/{tag}/SHA256SUMS.txt"
# The end of the name of the file each system installs.
INSTALLED_FILES = {"macos": "-macos-aarch64.zip", "linux": "-linux-x86_64.AppImage"}


def parse_checksums(text: str, tag: str) -> dict[str, str]:
    """The SHA-256 of the macOS and Linux files of release `tag`, from the
    text of its `SHA256SUMS.txt` (`<checksum>  <file name>` lines). Stops
    when one is missing."""
    version = tag.removeprefix("v")
    listed = {}
    for line in text.splitlines():
        checksum, _, name = line.partition("  ")
        if re.fullmatch(r"[0-9a-f]{64}", checksum):
            listed[name.strip()] = checksum
    checksums = {}
    for system, ending in INSTALLED_FILES.items():
        name = f"Atelier-{version}{ending}"
        if name not in listed:
            sys.exit(f"error: SHA256SUMS.txt of {tag} doesn't list {name}")
        checksums[system] = listed[name]
    return checksums


def read_checksums(tag: str) -> str:
    """The `SHA256SUMS.txt` of release `tag`, downloaded from GitHub."""
    try:
        with urllib.request.urlopen(CHECKSUMS_ADDRESS.format(tag=tag), timeout=30) as response:
            return response.read().decode("utf-8")
    except OSError as error:
        sys.exit(f"error: the checksums of {tag} can't be downloaded: {error}")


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
    release = {"tag": tag, "date": date, "sha256": parse_checksums(read_checksums(tag), tag)}
    RELEASE_FILE.write_text(json.dumps(release, indent=2) + "\n", encoding="utf-8")
    print(f"release.json: {tag}, {date}")


if __name__ == "__main__":
    main()
