# atelier-website

The public website of [Atelier](../atelier-docs/README.md), a free, native,
local-first app for pages, databases and whiteboards: what it is, a working
sketch of the app, the roadmap, how it compares with other apps, and the
download links.

**For whom**: anyone who changes the site. The reasons behind it are in
[ADR 0040](../atelier-docs/adr/0040-public-website.md).

## Two versions of the same site

- **`src/`, the readable version**: the one we edit. The page is split
  into short files, laid out to be read.
- **`dist/`, the compressed version**: the one GitHub Pages serves. One
  HTML file with its styles, scripts and icons inside it, compressed.
  `scripts/build.sh` makes it from `src/`; it is never committed.

On each push to `main`, GitHub Actions checks the sources, builds `dist/`
and publishes it (`.github/workflows/pages.yml`). Work happens on `proto`,
like in the other repositories.

## The site's address

The favicon, link previews, canonical addresses and `src/sitemap.xml` are
for search engines and shared links. They hold the full address,
`https://atelier-workspace.github.io/atelier-website/`: if the site moves to its own
domain, change it in `src/index.html`, `src/release-notes.html` and
`src/sitemap.xml`.

## When the app is released

The version and the date the site shows are in `src/release.json`; the
build turns them into the links of the download buttons, which point
straight at the release's `.dmg` and `.AppImage`. The same file holds the
checksums of the files that the install script,
`curl -fsSL …/install.sh | sh`, downloads and checks
([ADR 0066](../atelier-docs/adr/0066-installing-from-a-terminal.md)). When
`atelier-desktop` publishes a release (not a release candidate), it sends
a signal here, and the "App release" workflow
(`.github/workflows/app-release.yml`) opens a pull request to `proto`
that updates them, with a list of what to check by hand: the roadmap, the
sketch of the app, the comparison. To record a release by hand:

```bash
python3 scripts/set-release.py v0.1.0 2026-12-14
```

It needs the network: it reads the release's `SHA256SUMS.txt`.

The release notes page, `release-notes.html`, is built from
`atelier-desktop/release-notes/X.Y.Z.md` read at each official release's
tag, with the release's date under the title: nothing is copied into this
repository ([ADR 0050](../atelier-docs/adr/0050-release-notes.md)). The
website workflow builds the site again when the app is released. A file of
`src/release-notes/` with the same name wins, for a version whose notes
are not in `atelier-desktop`. Without the network, set
`RELEASE_NOTES_OFFLINE=1` to build with these files only. Their format is
described at the top of `scripts/release_notes.py`.

## Where to find what

```
src/
  index.html             the page: its structure and its text
  release-notes.html     the release notes page; its versions are read from atelier-desktop
  install.sh             the install script, served at the site's root
  release-notes/         notes written here for versions without notes in atelier-desktop (X.Y.Z.md)
  styles/site.css        the site: the app's palette (Blue), paper, sections
  styles/app-sketch.css  the window drawn in the first screen
  styles/coming-from.css "Coming from …?"
  styles/release-notes.css the release notes page
  scripts/system.js      macOS or Linux, found by itself: the window's buttons, the download buttons
  scripts/app-sketch.js  opening a document; selecting and dragging whiteboard elements, arrows that follow
  scripts/coming-from.js the facts about each app (the `apps` list) and its animation
  scripts/copy-command.js the "Copy" button of the install command
  release.json           the latest release of the app: its tag, date and checksums
  icons/                 the Lucide icons, one file each, with their licence
  fonts/                 Lilex 2.630, the app's code font, with its licence
  icon.png               the app's icon, 128 px
  grain.png              the paper's grain (made by scripts/make-grain.py)
scripts/
  check.sh               the checks to run before a commit
  build.sh               builds dist/
  release_notes.py       reads src/release-notes/ for the build (its format is described there)
  test-install.py        the tests of the install script
  serve.sh               builds dist/ and shows it on http://localhost:8000
```

To add an icon, put its file from [Lucide](https://lucide.dev) in
`src/icons/` and use it with `<svg class="lucide"><use href="#i-name"/></svg>`;
the build only keeps the icons the page uses.

## Commands

```bash
scripts/check.sh            # before every commit
scripts/serve.sh            # see the site as GitHub Pages shows it
scripts/serve.sh --readable # the same, not compressed, to debug
```

The compression uses [minify](https://github.com/tdewolff/minify), one
program with no dependencies (MIT licence): `brew install minify`. The
rest is the Python standard library.
