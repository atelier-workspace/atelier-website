"""Tests of the release notes page's reader (`scripts/release_notes.py`).

Run by `scripts/check.sh`; on its own: `python3 scripts/test-release-notes.py`.
Only the Python standard library is used.
"""

from __future__ import annotations

import os
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from release_notes import gather_notes, inline_html, read_release, release_notes_html

NOTES_0_0_6 = """# Atelier 0.0.6
Date: 2026-12-14

Database views grow up.

## Added
- A side panel for database pages,
  opened from any view.

## Fixed
- Secondary text is easier to read.
"""

NOTES_WITH_TOPICS = """# Atelier 0.0.6
Date: 2026-12-14

## Added
### Dates
- A date panel.
- Reminders.
### Views
- Card sizes.
"""

NOTES_0_0_10 = "# Atelier 0.0.10\nDate: 2027-01-20\n\n## Fixed\n- One fix.\n"


class NotesFolder:
    """A temporary `release-notes/` folder holding the given files."""

    def __init__(self, files: dict[str, str]) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name)
        for name, text in files.items():
            (self.path / name).write_text(text, encoding="utf-8")

    def __enter__(self) -> Path:
        return self.path

    def __exit__(self, *_: object) -> None:
        self.directory.cleanup()


class ReadingTests(unittest.TestCase):
    def test_a_release_gives_its_version_date_intro_and_items(self) -> None:
        with NotesFolder({"0.0.6.md": NOTES_0_0_6}) as folder:
            release = read_release(folder / "0.0.6.md")
        self.assertEqual(release.name, "0.0.6")
        self.assertEqual(release.date.isoformat(), "2026-12-14")
        self.assertEqual(release.intro, "Database views grow up.")
        self.assertEqual(release.sections["Added"], [(None, ["A side panel for database pages, opened from any view."])])

    def test_notes_without_a_date_stop_the_build(self) -> None:
        with NotesFolder({"0.0.6.md": NOTES_0_0_6.replace("Date: 2026-12-14\n", "")}) as folder:
            with self.assertRaises(SystemExit):
                read_release(folder / "0.0.6.md")

    def test_a_title_that_does_not_match_the_file_name_stops_the_build(self) -> None:
        with NotesFolder({"0.0.7.md": NOTES_0_0_6}) as folder:
            with self.assertRaises(SystemExit):
                read_release(folder / "0.0.7.md")

    def test_an_unknown_section_stops_the_build(self) -> None:
        with NotesFolder({"0.0.6.md": NOTES_0_0_6.replace("## Fixed", "## Misc")}) as folder:
            with self.assertRaises(SystemExit):
                read_release(folder / "0.0.6.md")


class TopicTests(unittest.TestCase):
    def test_items_are_grouped_under_their_topic(self) -> None:
        with NotesFolder({"0.0.6.md": NOTES_WITH_TOPICS}) as folder:
            release = read_release(folder / "0.0.6.md")
        self.assertEqual(
            release.sections["Added"],
            [("Dates", ["A date panel.", "Reminders."]), ("Views", ["Card sizes."])],
        )

    def test_a_topic_before_any_section_stops_the_build(self) -> None:
        notes = NOTES_WITH_TOPICS.replace("## Added\n", "")
        with NotesFolder({"0.0.6.md": notes}) as folder:
            with self.assertRaises(SystemExit):
                read_release(folder / "0.0.6.md")

    def test_an_item_before_the_first_topic_stops_the_build(self) -> None:
        notes = NOTES_WITH_TOPICS.replace("### Dates\n", "- Loose.\n### Dates\n")
        with NotesFolder({"0.0.6.md": notes}) as folder:
            with self.assertRaises(SystemExit):
                read_release(folder / "0.0.6.md")

    def test_the_page_shows_a_heading_per_topic(self) -> None:
        with NotesFolder({"0.0.6.md": NOTES_WITH_TOPICS}) as folder:
            page = release_notes_html(folder)
        self.assertIn("<h4>Dates</h4>", page)
        self.assertLess(page.index("<h4>Dates</h4>"), page.index("<h4>Views</h4>"))

    def test_a_section_without_topics_has_no_topic_heading(self) -> None:
        with NotesFolder({"0.0.6.md": NOTES_0_0_6}) as folder:
            self.assertNotIn("<h4>", release_notes_html(folder))


class PageTests(unittest.TestCase):
    def test_versions_are_sorted_as_numbers_newest_first(self) -> None:
        with NotesFolder({"0.0.6.md": NOTES_0_0_6, "0.0.10.md": NOTES_0_0_10}) as folder:
            page = release_notes_html(folder)
        self.assertLess(page.index('id="v0.0.10"'), page.index('id="v0.0.6"'))

    def test_only_the_newest_version_is_marked_latest(self) -> None:
        with NotesFolder({"0.0.6.md": NOTES_0_0_6, "0.0.10.md": NOTES_0_0_10}) as folder:
            page = release_notes_html(folder)
        self.assertEqual(page.count('class="latest"'), 1)
        self.assertLess(page.index('class="latest"'), page.index('id="v0.0.6"'))

    def test_each_version_links_to_the_changes_since_the_one_below(self) -> None:
        with NotesFolder({"0.0.6.md": NOTES_0_0_6, "0.0.10.md": NOTES_0_0_10}) as folder:
            page = release_notes_html(folder)
        self.assertIn("/compare/v0.0.6...v0.0.10", page)
        self.assertNotIn("...v0.0.6", page)

    def test_an_empty_folder_says_so(self) -> None:
        with NotesFolder({}) as folder:
            self.assertIn("No release notes yet", release_notes_html(folder))


RELEASES = """[
  {"tag_name": "v0.0.6", "published_at": "2026-12-09T14:30:00Z", "draft": false, "prerelease": false},
  {"tag_name": "v0.0.5", "published_at": "2026-12-05T10:00:00Z", "draft": false, "prerelease": false},
  {"tag_name": "v0.0.7-rc.1", "published_at": "2026-12-20T10:00:00Z", "draft": false, "prerelease": true},
  {"tag_name": "v0.0.8", "published_at": "2026-12-21T10:00:00Z", "draft": true, "prerelease": false}
]"""
REMOTE_NOTES_0_0_6 = "# Atelier 0.0.6\n\n## Added\n- Read straight from the app's repository.\n"


def fake_github(files: dict[str, str | None]):
    """A `get` that answers from a table instead of the network; an address
    missing from it answers like GitHub's "not found" (None)."""

    def get(url: str) -> str | None:
        return RELEASES if url.endswith("/releases?per_page=100") else files.get(url)

    return get


def raw_notes_url(version: str) -> str:
    return (
        "https://raw.githubusercontent.com/Atelier-BrainHelper/atelier-desktop/"
        f"v{version}/release-notes/{version}.md"
    )


class RemoteNotesTests(unittest.TestCase):
    def setUp(self) -> None:
        # `scripts/check.sh` sets the offline variable: these tests are
        # about reading, so it must not apply to them.
        environment = mock.patch.dict(os.environ)
        environment.start()
        self.addCleanup(environment.stop)
        os.environ.pop("RELEASE_NOTES_OFFLINE", None)

    def test_offline_shows_only_the_notes_written_here(self) -> None:
        os.environ["RELEASE_NOTES_OFFLINE"] = "1"
        get = fake_github({raw_notes_url("0.0.6"): REMOTE_NOTES_0_0_6})
        with NotesFolder({"0.0.5.md": NOTES_0_0_10}) as local, NotesFolder({}) as gathered:
            gather_notes(local, gathered, get)
            self.assertEqual([path.name for path in gathered.iterdir()], ["0.0.5.md"])

    def test_the_notes_of_a_release_are_read_at_its_tag_with_its_date(self) -> None:
        get = fake_github({raw_notes_url("0.0.6"): REMOTE_NOTES_0_0_6})
        with NotesFolder({}) as local, NotesFolder({}) as gathered:
            gather_notes(local, gathered, get)
            release = read_release(gathered / "0.0.6.md")
        self.assertEqual(release.date.isoformat(), "2026-12-09")
        self.assertEqual(release.sections["Added"], [(None, ["Read straight from the app's repository."])])

    def test_a_release_without_notes_is_left_out(self) -> None:
        get = fake_github({raw_notes_url("0.0.6"): REMOTE_NOTES_0_0_6})
        with NotesFolder({}) as local, NotesFolder({}) as gathered:
            gather_notes(local, gathered, get)
            self.assertEqual(sorted(path.name for path in gathered.iterdir()), ["0.0.6.md"])

    def test_candidates_and_drafts_are_never_shown(self) -> None:
        get = fake_github(
            {raw_notes_url(v): f"# Atelier {v}\n\n## Fixed\n- One.\n" for v in ("0.0.6", "0.0.7-rc.1", "0.0.8")}
        )
        with NotesFolder({}) as local, NotesFolder({}) as gathered:
            gather_notes(local, gathered, get)
            self.assertEqual([path.name for path in gathered.iterdir()], ["0.0.6.md"])

    def test_a_file_written_here_wins_over_the_repository(self) -> None:
        get = fake_github({raw_notes_url("0.0.6"): REMOTE_NOTES_0_0_6})
        with NotesFolder({"0.0.6.md": NOTES_0_0_6}) as local, NotesFolder({}) as gathered:
            gather_notes(local, gathered, get)
            text = (gathered / "0.0.6.md").read_text(encoding="utf-8")
        self.assertIn("A side panel for database pages", text)

    def test_notes_not_starting_with_the_right_title_stop_the_build(self) -> None:
        get = fake_github({raw_notes_url("0.0.6"): "# Atelier 0.0.7\n\n## Added\n- One.\n"})
        with NotesFolder({}) as local, NotesFolder({}) as gathered:
            with self.assertRaises(SystemExit):
                gather_notes(local, gathered, get)


class InlineTests(unittest.TestCase):
    def test_html_in_the_text_is_escaped(self) -> None:
        self.assertEqual(inline_html("a <b> & c"), "a &lt;b&gt; &amp; c")

    def test_code_bold_and_links_become_html(self) -> None:
        self.assertEqual(
            inline_html("Press `⌘O` **now**, see [the guide](https://example.org)"),
            'Press <code>⌘O</code> <strong>now</strong>, see <a href="https://example.org">the guide</a>',
        )

    def test_stars_inside_code_stay_as_typed(self) -> None:
        self.assertEqual(inline_html("`**not bold**`"), "<code>**not bold**</code>")

    def test_only_https_links_become_links(self) -> None:
        self.assertNotIn("<a", inline_html("[x](javascript:alert(1))"))


if __name__ == "__main__":
    unittest.main()
