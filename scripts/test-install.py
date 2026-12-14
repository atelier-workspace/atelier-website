"""Tests of the install script (`src/install.sh`) and of the checksums
`scripts/set-release.py` records for it.

The script runs for real, in temporary folders, with stand-ins on the PATH
for what would reach outside: `curl` copies a made-up archive instead of
downloading, and `uname`, `sysctl`, `ps` and `id` say what the test wants.
The macOS tests need macOS's own tools (`ditto`, `codesign`): they are
skipped elsewhere. The Linux tests run everywhere.

Run by `scripts/check.sh`; on its own: `python3 scripts/test-install.py`.
Only the Python standard library is used.
"""

from __future__ import annotations

import hashlib
import importlib.util
import plistlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from build import SOURCE, fill_release

ON_MACOS = sys.platform == "darwin"
BUNDLE_ID = "com.atelier-brainhelper.atelier"


def load_set_release():
    """`set-release.py` as a module: its name has a hyphen."""
    path = Path(__file__).resolve().parent / "set-release.py"
    spec = importlib.util.spec_from_file_location("set_release", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_app(folder: Path, version: str, bundle_id: str = BUNDLE_ID, sign: bool = False) -> Path:
    """A tiny `Atelier.app` in `folder`."""
    app = folder / "Atelier.app"
    executable = app / "Contents" / "MacOS" / "atelier"
    executable.parent.mkdir(parents=True)
    executable.write_text(f"#!/bin/sh\necho {version}\n")
    executable.chmod(0o755)
    with (app / "Contents" / "Info.plist").open("wb") as plist:
        plistlib.dump(
            {
                "CFBundleExecutable": "atelier",
                "CFBundleIdentifier": bundle_id,
                "CFBundlePackageType": "APPL",
                "CFBundleShortVersionString": version,
            },
            plist,
        )
    if sign:
        subprocess.run(["codesign", "--force", "--sign", "-", str(app)], check=True, capture_output=True)
    return app


def version_of(app: Path) -> str:
    with (app / "Contents" / "Info.plist").open("rb") as plist:
        return plistlib.load(plist)["CFBundleShortVersionString"]


class InstallCase(unittest.TestCase):
    """A temporary home, install folder and PATH of stand-ins."""

    VERSION = "0.0.9"

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.home = self.root / "home"
        # A space, as in many real folder names.
        self.folder = self.root / "install here"
        self.stubs = self.root / "stubs"
        self.asked = self.root / "downloads-asked"
        self.served = self.root / "served"
        for directory in (self.home, self.stubs):
            directory.mkdir()
        self.stub(
            "curl",
            'out=""\n'
            'while [ $# -gt 0 ]; do [ "$1" = "--output" ] && out="$2"; address="$1"; shift; done\n'
            f'printf "%s\\n" "$address" >> "{self.asked}"\n'
            f'cp "{self.served}" "$out"\n',
        )

    def stub(self, name: str, body: str) -> None:
        path = self.stubs / name
        path.write_text(f"#!/bin/sh\n{body}")
        path.chmod(0o755)

    def script(self, checksum: str) -> str:
        fields = {
            "tag": f"v{self.VERSION}",
            "version": self.VERSION,
            "macos_zip": "https://example.invalid/Atelier.zip",
            "macos_sha256": checksum,
            "linux": "https://example.invalid/Atelier.AppImage",
            "linux_sha256": checksum,
        }
        return fill_release((SOURCE / "install.sh").read_text(encoding="utf-8"), fields)

    def run_script(self, script: str, install_dir: str | None = None) -> subprocess.CompletedProcess[str]:
        """The script piped into `sh`, as `curl … | sh` does."""
        return subprocess.run(
            ["sh"],
            input=script,
            capture_output=True,
            text=True,
            cwd=self.root,
            env={
                "PATH": f"{self.stubs}:/usr/bin:/bin:/usr/sbin:/sbin",
                "HOME": str(self.home),
                "TMPDIR": str(self.root),
                "ATELIER_INSTALL_DIR": install_dir or str(self.folder),
            },
        )

    def leftovers(self) -> list[str]:
        return sorted(path.name for path in self.folder.glob(".Atelier-install.*"))


class Linux(InstallCase):
    def setUp(self) -> None:
        super().setUp()
        self.stub("uname", '[ "$1" = "-m" ] && echo x86_64 || echo Linux\n')
        self.served.write_bytes(b"an AppImage")
        self.app = self.folder / "Atelier.AppImage"

    def test_installs_an_executable_appimage(self) -> None:
        result = self.run_script(self.script(digest(self.served)))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.app.read_bytes(), b"an AppImage")
        self.assertTrue(self.app.stat().st_mode & 0o100)
        self.assertEqual(self.asked.read_text(), "https://example.invalid/Atelier.AppImage\n")
        self.assertEqual(self.leftovers(), [])

    def test_a_file_with_another_checksum_is_not_installed(self) -> None:
        self.folder.mkdir()
        self.app.write_bytes(b"the previous one")
        result = self.run_script(self.script("0" * 64))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("isn't the expected one", result.stderr)
        self.assertEqual(self.app.read_bytes(), b"the previous one")
        self.assertEqual(self.leftovers(), [])

    def test_a_failed_download_installs_nothing(self) -> None:
        self.stub("curl", "exit 22\n")
        result = self.run_script(self.script("0" * 64))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("the download failed", result.stderr)
        self.assertFalse(self.app.exists())
        self.assertEqual(self.leftovers(), [])

    def test_another_processor_is_refused(self) -> None:
        self.stub("uname", '[ "$1" = "-m" ] && echo aarch64 || echo Linux\n')
        result = self.run_script(self.script(digest(self.served)))
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.asked.exists())

    def test_another_system_is_refused(self) -> None:
        self.stub("uname", "echo FreeBSD\n")
        result = self.run_script(self.script(digest(self.served)))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("macOS and Linux only", result.stderr)

    def test_running_as_root_is_refused(self) -> None:
        self.stub("id", "echo 0\n")
        result = self.run_script(self.script(digest(self.served)))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("sudo", result.stderr)
        self.assertFalse(self.asked.exists())

    def test_a_script_cut_short_does_nothing(self) -> None:
        script = self.script(digest(self.served))
        # Every line but the call to `main`, at several places.
        lines = script.rstrip("\n").split("\n")
        for kept in range(1, len(lines), 7):
            self.run_script("\n".join(lines[:kept]))
        self.run_script("\n".join(lines[:-1]))
        self.run_script(script[: script.rindex("main") + 2])
        self.assertFalse(self.asked.exists())
        self.assertFalse(self.folder.exists())


@unittest.skipUnless(ON_MACOS, "needs macOS's ditto and codesign")
class MacOS(InstallCase):
    def setUp(self) -> None:
        super().setUp()
        self.stub("uname", '[ "$1" = "-m" ] && echo arm64 || echo Darwin\n')
        self.stub("sysctl", "echo 1\n")
        self.stub("ps", "echo /sbin/launchd\n")
        self.app = self.folder / "Atelier.app"

    def serve(self, version: str | None = None, damaged: bool = False) -> str:
        """Makes the archive `curl` gives, and returns its checksum."""
        source = self.root / "release"
        app = make_app(source, version or self.VERSION, sign=True)
        if damaged:
            (app / "Contents" / "MacOS" / "atelier").write_text("#!/bin/sh\necho changed\n")
        subprocess.run(["ditto", "-c", "-k", "--keepParent", str(app), str(self.served)], check=True)
        shutil.rmtree(source)
        return digest(self.served)

    def assert_refused(self, result: subprocess.CompletedProcess[str], message: str) -> None:
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(message, result.stderr)
        self.assertEqual(self.leftovers(), [])

    def test_installs_the_app_without_a_quarantine_mark(self) -> None:
        result = self.run_script(self.script(self.serve()))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(version_of(self.app), self.VERSION)
        subprocess.run(["codesign", "--verify", "--strict", str(self.app)], check=True)
        marks = subprocess.run(["xattr", "-r", str(self.app)], capture_output=True, text=True, check=True)
        self.assertNotIn("com.apple.quarantine", marks.stdout)
        self.assertEqual(self.leftovers(), [])

    def test_replaces_an_older_version(self) -> None:
        make_app(self.folder, "0.0.8")
        result = self.run_script(self.script(self.serve()))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(version_of(self.app), self.VERSION)
        self.assertEqual(self.leftovers(), [])

    def test_the_official_release_replaces_its_candidate(self) -> None:
        make_app(self.folder, f"{self.VERSION}-rc.2")
        result = self.run_script(self.script(self.serve()))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(version_of(self.app), self.VERSION)

    def test_a_newer_version_is_kept(self) -> None:
        # 0.0.10 is newer than 0.0.9: numbers, not text.
        make_app(self.folder, "0.0.10")
        result = self.run_script(self.script(self.serve()))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("nothing to do", result.stdout)
        self.assertEqual(version_of(self.app), "0.0.10")
        self.assertFalse(self.asked.exists())

    def test_another_app_of_the_same_name_is_not_replaced(self) -> None:
        make_app(self.folder, "1.0.0", bundle_id="com.example.other")
        self.assert_refused(self.run_script(self.script(self.serve())), "isn't Atelier")
        self.assertEqual(version_of(self.app), "1.0.0")

    def test_a_running_atelier_is_not_replaced(self) -> None:
        make_app(self.folder, "0.0.8")
        self.stub("ps", f'echo "{self.app}/Contents/MacOS/atelier"\n')
        self.assert_refused(self.run_script(self.script(self.serve())), "quit it")
        self.assertEqual(version_of(self.app), "0.0.8")

    def test_a_file_with_another_checksum_is_not_installed(self) -> None:
        make_app(self.folder, "0.0.8")
        self.serve()
        self.assert_refused(self.run_script(self.script("0" * 64)), "isn't the expected one")
        self.assertEqual(version_of(self.app), "0.0.8")

    def test_a_damaged_app_is_not_installed(self) -> None:
        self.assert_refused(self.run_script(self.script(self.serve(damaged=True))), "damaged")
        self.assertFalse(self.app.exists())

    def test_an_archive_of_another_version_is_not_installed(self) -> None:
        self.assert_refused(self.run_script(self.script(self.serve("0.0.5"))), "not 0.0.9")
        self.assertFalse(self.app.exists())

    def test_the_previous_app_comes_back_when_the_new_one_cant_be_moved_in(self) -> None:
        make_app(self.folder, "0.0.8")
        # The move of the new app fails; the others are real.
        self.stub("mv", 'case "$1" in */.Atelier-install.*/Atelier.app) exit 1 ;; esac\nexec /bin/mv "$@"\n')
        self.assert_refused(self.run_script(self.script(self.serve())), "can't replace")
        self.assertEqual(version_of(self.app), "0.0.8")

    def test_a_mac_with_an_intel_processor_is_refused(self) -> None:
        self.stub("sysctl", "exit 1\n")
        result = self.run_script(self.script(self.serve()))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Apple silicon", result.stderr)
        self.assertFalse(self.asked.exists())

    def test_a_relative_folder_is_taken_from_where_the_script_runs(self) -> None:
        result = self.run_script(self.script(self.serve()), install_dir="relative")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(version_of(self.root / "relative" / "Atelier.app"), self.VERSION)


class Checksums(unittest.TestCase):
    """What `set-release.py` reads from a release's `SHA256SUMS.txt`."""

    LISTED = (
        f"{'a' * 64}  Atelier-0.1.0-linux-x86_64.AppImage\n"
        f"{'b' * 64}  Atelier-0.1.0-macos-aarch64.zip\n"
        f"{'c' * 64}  Atelier-0.1.0-macos-arm64.dmg\n"
    )

    def test_keeps_the_files_each_system_installs(self) -> None:
        checksums = load_set_release().parse_checksums(self.LISTED, "v0.1.0")
        self.assertEqual(checksums, {"macos": "b" * 64, "linux": "a" * 64})

    def test_a_missing_file_stops_the_record(self) -> None:
        with self.assertRaises(SystemExit):
            load_set_release().parse_checksums(self.LISTED, "v0.2.0")


if __name__ == "__main__":
    unittest.main()
