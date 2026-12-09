"""Turns the release notes in `src/release-notes/` into the HTML of the
release notes page (ADR 0050).

Each file is the notes of one version, written in `atelier-desktop`
(`release-notes/X.Y.Z.md`) and copied here by the "App release" workflow,
which adds the release's date under the title:

    # Atelier 0.0.6
    Date: 2026-12-14

    An optional paragraph saying what this release is about.

    ## Added
    - One sentence per change,
      which may go on over the next lines, indented by two spaces.

    ## Improved
    ## Fixed
    ## Known issues

Only these four sections, in this order. A section may be split into
topics (`### Dates`): then every item is under a topic. Inside the text, only `code`,
**bold** and [links](https://…). Anything else stops the build, so a
mistake never reaches the site. `atelier-desktop/scripts/release-notes.py`
checks the same format; a change of the format changes both.

Only the Python standard library is used.
"""

from __future__ import annotations

import datetime
import html
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

SECTIONS = ["Added", "Improved", "Fixed", "Known issues"]
DESKTOP_REPOSITORY = "https://github.com/Atelier-BrainHelper/atelier-desktop"

TITLE = re.compile(r"# Atelier (\d+)\.(\d+)\.(\d+)")
DATE_LINE = re.compile(r"Date: (\d{4}-\d{2}-\d{2})")
SECTION_HEADING = re.compile(r"## (.+)")
TOPIC_HEADING = re.compile(r"### (.+)")
ITEM_START = re.compile(r"- (\S.*)")
ITEM_CONTINUATION = re.compile(r"  (\S.*)")
INLINE_CODE = re.compile(r"`([^`]+)`")
BOLD = re.compile(r"\*\*(.+?)\*\*")
LINK = re.compile(r"\[([^\]]+)\]\((https://[^)\s]+)\)")


@dataclass
class Release:
    """One version's notes, as read from its file."""

    version: tuple[int, int, int]
    date: datetime.date
    intro: str = ""
    # Section name -> its groups of items, in the order of `SECTIONS`. A
    # group is its topic (`None` when the section has no topics) and its
    # items.
    sections: dict[str, list[tuple[str | None, list[str]]]] = field(default_factory=dict)

    @property
    def name(self) -> str:
        """The version as people read it: `0.0.6`."""
        return ".".join(str(part) for part in self.version)


def read_release(notes_file: Path) -> Release:
    """Reads one file of notes; stops the build, naming the file and the
    line, at the first thing outside the format."""

    def fail(line_number: int, message: str) -> None:
        sys.exit(f"error: {notes_file.name}, line {line_number}: {message}")

    lines = notes_file.read_text(encoding="utf-8").splitlines()
    title = TITLE.fullmatch(lines[0]) if lines else None
    if not title:
        fail(1, "the first line must be '# Atelier X.Y.Z'")
    version = tuple(int(part) for part in title.groups())
    if f"{'.'.join(title.groups())}.md" != notes_file.name:
        fail(1, f"the title says {'.'.join(title.groups())}, but the file is named {notes_file.name}")
    date_line = DATE_LINE.fullmatch(lines[1]) if len(lines) > 1 else None
    if not date_line:
        fail(2, "the second line must be 'Date: YYYY-MM-DD' (the release's date)")
    release = Release(version=version, date=datetime.date.fromisoformat(date_line.group(1)))

    intro_lines: list[str] = []
    current_items: list[str] | None = None
    current_groups: list[tuple[str | None, list[str]]] | None = None
    for line_number, line in enumerate(lines[2:], start=3):
        if not line.strip():
            continue
        if heading := SECTION_HEADING.fullmatch(line):
            section = heading.group(1)
            if section not in SECTIONS:
                fail(line_number, f"unknown section '{section}' (allowed: {', '.join(SECTIONS)})")
            if section in release.sections or any(
                SECTIONS.index(seen) > SECTIONS.index(section) for seen in release.sections
            ):
                fail(line_number, f"'{section}' is repeated or out of order ({', '.join(SECTIONS)})")
            current_groups = release.sections.setdefault(section, [])
            current_items = None
        elif topic := TOPIC_HEADING.fullmatch(line):
            if current_groups is None:
                fail(line_number, "a topic ('### …') must be inside a section")
            if any(name == topic.group(1) for name, _ in current_groups):
                fail(line_number, f"topic '{topic.group(1)}' is repeated in its section")
            if current_groups and current_groups[0][0] is None:
                fail(line_number, "items before the first topic: put every item of a section under a topic")
            current_items = []
            current_groups.append((topic.group(1), current_items))
        elif current_groups is None:
            intro_lines.append(line.strip())
        elif item := ITEM_START.fullmatch(line):
            if current_items is None:
                # Items straight under the section heading: a group
                # with no topic. A topic coming later is refused above.
                current_items = []
                current_groups.append((None, current_items))
            current_items.append(item.group(1))
        elif (continuation := ITEM_CONTINUATION.fullmatch(line)) and current_items:
            current_items[-1] += " " + continuation.group(1)
        else:
            fail(line_number, "only items ('- …') may follow a section heading")
    release.intro = " ".join(intro_lines)
    if not any(items for groups in release.sections.values() for _, items in groups):
        fail(len(lines), "no item: a release says at least one thing")
    return release


def inline_html(text: str) -> str:
    """The text of an item or an intro, escaped, with its `code`, **bold**
    and [links](https://…) turned into HTML. Code is kept apart first, so
    a star or a bracket inside it stays as typed."""
    pieces = INLINE_CODE.split(text)
    rendered = []
    # split() alternates: text, code, text, code…
    for index, piece in enumerate(pieces):
        if index % 2 == 1:
            rendered.append(f"<code>{html.escape(piece)}</code>")
            continue
        escaped = html.escape(piece, quote=False)
        escaped = BOLD.sub(r"<strong>\1</strong>", escaped)
        escaped = LINK.sub(lambda link: f'<a href="{html.escape(link.group(2))}">{link.group(1)}</a>', escaped)
        rendered.append(escaped)
    return "".join(rendered)


def read_releases(folder: Path) -> list[Release]:
    """Every release in the folder, newest first."""
    releases = [read_release(notes_file) for notes_file in folder.glob("*.md")]
    return sorted(releases, key=lambda release: release.version, reverse=True)


def release_html(release: Release, older: Release | None, is_latest: bool) -> str:
    """One version: its name, date and links on the left, its notes on
    the right. `older` is the version shown below it, for the link to the
    changes in between."""
    tag = f"v{release.name}"
    links = [f'<a href="{DESKTOP_REPOSITORY}/releases/tag/{tag}">GitHub Release</a>']
    if older:
        links.append(f'<a href="{DESKTOP_REPOSITORY}/compare/v{older.name}...{tag}">Changes since {older.name}</a>')
    latest = '<span class="latest">Latest</span>' if is_latest else ""
    parts = [
        f'<article class="band release" id="{tag}">',
        '  <header class="release-head">',
        f'    <h2><a href="#{tag}">{release.name}</a></h2>{latest}',
        f'    <time datetime="{release.date.isoformat()}">{release.date.day} {release.date:%B %Y}</time>',
        f'    <p class="release-links">{"".join(links)}</p>',
        "  </header>",
        '  <div class="release-body">',
    ]
    if release.intro:
        parts.append(f'    <p class="lead">{inline_html(release.intro)}</p>')
    for section, groups in release.sections.items():
        css_class = section.lower().replace(" ", "-")
        parts.append(f'    <section class="change {css_class}"><h3>{section}</h3>')
        for topic, items in groups:
            if topic:
                parts.append(f"    <h4>{inline_html(topic)}</h4>")
            parts.append("    <ul>")
            parts += [f"      <li>{inline_html(item)}</li>" for item in items]
            parts.append("    </ul>")
        parts.append("    </section>")
    parts += ["  </div>", "</article>"]
    return "\n".join(parts) + "\n"


def release_notes_html(folder: Path) -> str:
    """The whole list of versions, with a line of links to jump to each
    one, ready to go into the page."""
    releases = read_releases(folder)
    if not releases:
        return '<section class="band"><p class="lead">No release notes yet.</p></section>\n'
    jump_links = "".join(f'<a class="mono" href="#v{release.name}">{release.name}</a>' for release in releases)
    blocks = [f'<div class="versions"><span>Versions</span>{jump_links}</div>\n']
    for index, release in enumerate(releases):
        older = releases[index + 1] if index + 1 < len(releases) else None
        blocks.append(release_html(release, older, is_latest=index == 0))
    return "".join(blocks)
