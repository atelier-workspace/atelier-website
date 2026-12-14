"""Assembles the website from its readable sources in `src/` into `dist/`.

What it does:

- copies each page of `src/` (`index.html`, `release-notes.html`) into
  `dist/`, with every local stylesheet
  (`<link rel="stylesheet" href="styles/…">`) and every local script
  (`<script src="scripts/…">`) written inside the page, so the browser
  fetches one file instead of seven;
- puts the SVG sprite of the icons in `src/icons/` where the page has its
  `<!-- icons … -->` comment, keeping only the icons the page uses;
- writes the latest release of the app (`src/release.json`) where the
  page says `{{release.tag}}` or `{{release.date}}`;
- writes the install script, `src/install.sh`, with the same release's
  addresses and checksums;
- puts the release notes where the page has its
  `<!-- release notes … -->` comment: read from `atelier-desktop` at each
  release's tag, plus the files of `src/release-notes/`
  (`scripts/release_notes.py`; needs the network, or set
  `RELEASE_NOTES_OFFLINE=1`);
- copies the other files the page needs (images, fonts, licences) as
  they are.

It does not compress anything: `scripts/build.sh` runs `minify` on the
result. Only the Python standard library is used.

Usage: python3 scripts/build.py [output folder, default dist]
"""

from __future__ import annotations

import datetime
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

from release_notes import gather_notes, release_notes_html

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "src"

STYLESHEET = re.compile(r'<link rel="stylesheet" href="(styles/[^"]+)">\n?')
SCRIPT = re.compile(r'<script src="(scripts/[^"]+)"></script>\n?')
ICONS_SLOT = re.compile(r"<!-- icons\b.*?-->\n?")
RELEASE_NOTES_SLOT = re.compile(r"<!-- release notes\b.*?-->\n?")
# The pages of the site, each built on its own.
PAGES = ["index.html", "release-notes.html"]
USED_ICON = re.compile(r'href="#i-([a-z0-9-]+)"')
RELEASE_FIELD = re.compile(r"\{\{release\.([a-z0-9_]+)\}\}")
# The script `curl … | sh` runs, filled with the release like the pages.
INSTALL_SCRIPT = "install.sh"
# What a value written into the install script may look like.
SHA256 = re.compile(r"[0-9a-f]{64}")
RELEASE_TAG = re.compile(r"v\d+\.\d+\.\d+(-[0-9A-Za-z.]+)?")
# Files the page uses, copied as they are: path in src/ -> path in the site.
# The licences of the icons and the font travel with them.
ASSETS = {
    "icon.png": "icon.png",
    "grain.png": "grain.png",
    # The list of pages search engines read.
    "sitemap.xml": "sitemap.xml",
    "fonts": "fonts",
    "icons/LICENSE": "licences/lucide.txt",
}


def inline_stylesheet(match: re.Match[str]) -> str:
    """The stylesheet's content in a <style> element. Its paths, written
    from `styles/`, become paths from the page."""
    css = (SOURCE / match.group(1)).read_text(encoding="utf-8")
    css = css.replace("url(../", "url(")
    return f"<style>\n{css}</style>\n"


def inline_script(match: re.Match[str]) -> str:
    """The script's content in a <script> element."""
    script = (SOURCE / match.group(1)).read_text(encoding="utf-8")
    return f"<script>\n{script}</script>\n"


def icon_sprite(page: str) -> str:
    """One hidden <svg> holding a <symbol> for every icon the page uses,
    taken from the Lucide files in `src/icons/`."""
    symbols = []
    for name in sorted(set(USED_ICON.findall(page))):
        icon_file = SOURCE / "icons" / f"{name}.svg"
        if not icon_file.exists():
            sys.exit(f"error: the page uses the icon '{name}', but src/icons/{name}.svg is missing")
        drawing = re.search(r"<svg[^>]*>(.*)</svg>", icon_file.read_text(encoding="utf-8"), re.S)
        symbols.append(f'<symbol id="i-{name}" viewBox="0 0 24 24">{" ".join(drawing.group(1).split())}</symbol>')
    return (
        "<!-- Lucide icons (ISC licence), the same set as the app -->\n"
        '<svg width="0" height="0" style="position:absolute" aria-hidden="true">'
        + "".join(symbols)
        + "</svg>\n"
    )


# Where GitHub serves a release's files. The download buttons point straight
# at them, so a visitor gets the file, not the release's page.
RELEASE_DOWNLOADS = "https://github.com/atelier-workspace/atelier-desktop/releases/download"


def release_fields() -> dict[str, str]:
    """The latest release of the app, as the site shows it: its tag
    (`v0.1.0`) and version (`0.1.0`), its date in British English
    ("2 December 2026"), the address of its macOS and Linux files, and the
    checksums the install script compares its download with. The files are
    named by `atelier-desktop/scripts/bundle-macos.sh`, `bundle-linux.sh`
    and the release workflow (`Atelier-0.1.0-macos-arm64.dmg`); if they
    change, change them here and in `scripts/set-release.py`.
    `src/release.json` is updated by the release workflow (ADR 0040)."""
    release = json.loads((SOURCE / "release.json").read_text(encoding="utf-8"))
    tag = release["tag"]
    checksums = release["sha256"]
    # The install script quotes these values: nothing unexpected gets in.
    if not RELEASE_TAG.fullmatch(tag):
        sys.exit(f"error: release.json: '{tag}' isn't a release tag")
    for system in ("macos", "linux"):
        if not SHA256.fullmatch(checksums.get(system, "")):
            sys.exit(f"error: release.json: no SHA-256 for {system} (run scripts/set-release.py)")
    version = tag.removeprefix("v")
    day = datetime.date.fromisoformat(release["date"])
    files = f"{RELEASE_DOWNLOADS}/{tag}/Atelier-{version}"
    return {
        "tag": tag,
        "version": version,
        "date": f"{day.day} {day:%B %Y}",
        "macos": f"{files}-macos-arm64.dmg",
        # What the install script unpacks: the app's updater uses it too.
        "macos_zip": f"{files}-macos-aarch64.zip",
        "macos_sha256": checksums["macos"],
        "linux": f"{files}-linux-x86_64.AppImage",
        "linux_sha256": checksums["linux"],
    }


def fill_release(page: str, fields: dict[str, str] | None = None) -> str:
    """Replaces every `{{release.…}}` in the text; an unknown field stops
    the build rather than reach the site. The tests pass their own
    `fields`."""
    fields = fields or release_fields()

    def field_value(match: re.Match[str]) -> str:
        if match.group(1) not in fields:
            sys.exit(f"error: the site uses {match.group(0)}, but release.json gives only {sorted(fields)}")
        return fields[match.group(1)]

    return RELEASE_FIELD.sub(field_value, page)


def assemble(page_name: str) -> str:
    """One page of `src/`, with everything it needs written inside it."""
    page = (SOURCE / page_name).read_text(encoding="utf-8")
    page = STYLESHEET.sub(inline_stylesheet, page)
    page = SCRIPT.sub(inline_script, page)
    page = fill_release(page)
    if RELEASE_NOTES_SLOT.search(page):
        with tempfile.TemporaryDirectory() as notes_folder:
            gather_notes(SOURCE / "release-notes", Path(notes_folder))
            notes = release_notes_html(Path(notes_folder))
        page = RELEASE_NOTES_SLOT.sub(lambda _: notes, page, count=1)
    # The sprite is built last, so icons used by the scripts count too.
    return ICONS_SLOT.sub(lambda _: icon_sprite(page), page, count=1)


def main() -> None:
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist"
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)

    for page_name in PAGES:
        (output / page_name).write_text(assemble(page_name), encoding="utf-8")
    script = (SOURCE / INSTALL_SCRIPT).read_text(encoding="utf-8")
    (output / INSTALL_SCRIPT).write_text(fill_release(script), encoding="utf-8")

    for source_path, site_path in ASSETS.items():
        source, destination = SOURCE / source_path, output / site_path
        destination.parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir():
            shutil.copytree(source, destination)
        else:
            shutil.copy2(source, destination)
    print(f"built {output.relative_to(ROOT) if output.is_relative_to(ROOT) else output}")


if __name__ == "__main__":
    main()
