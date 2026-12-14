#!/bin/sh
#
# Installs Atelier {{release.tag}} on macOS (Apple silicon) or Linux (x86-64):
#
#   curl -fsSL https://atelier-workspace.github.io/atelier-website/install.sh | sh
#
# What it does: downloads the app from its GitHub release, checks that the
# file is exactly the one this website recorded (SHA-256), then puts it in
# Applications. A file downloaded by curl carries no quarantine mark, so
# macOS opens the app without asking. Your notes are never touched.
#
# Where it installs:
#   macOS  /Applications/Atelier.app, or ~/Applications without the right to
#          write to /Applications
#   Linux  ~/Applications/Atelier.AppImage
#   ATELIER_INSTALL_DIR=<folder> chooses another folder.
#
# Everything runs from `main`, called on the last line: a download cut short
# runs nothing. It is plain POSIX sh, for `sh` on both systems.
#
# The site's build writes the {{…}} values (atelier-website, scripts/build.py).

set -eu

version='{{release.version}}'
macos_url='{{release.macos_zip}}'
macos_sha256='{{release.macos_sha256}}'
linux_url='{{release.linux}}'
linux_sha256='{{release.linux_sha256}}'

bundle_id='com.atelier-brainhelper.atelier'

# The folder the download is unpacked into, removed on the way out.
staging=''
# The app being replaced, and where the new one goes: used to put the old
# one back if the script stops between the two moves.
installed_app=''

say() { printf '%s\n' "$*"; }

fail() {
    printf 'error: %s\n' "$*" >&2
    exit 1
}

clean_up() {
    [ -n "${staging}" ] || return 0
    if [ -n "${installed_app}" ] && [ -d "${staging}/previous.app" ] && [ ! -e "${installed_app}" ]; then
        mv "${staging}/previous.app" "${installed_app}" ||
            { printf 'error: your previous Atelier is in %s\n' "${staging}" >&2; return 0; }
    fi
    rm -rf "${staging}"
}

need() {
    command -v "$1" > /dev/null 2>&1 || fail "'$1' is needed and wasn't found."
}

# Makes a private folder for the download, inside the install folder: the
# last move then never crosses disks.
make_staging() {
    mkdir -p "$1" || fail "can't create $1."
    staging="$(mktemp -d "$1/.Atelier-install.XXXXXX")" || fail "can't write to $1."
}

# download <address> <file> <expected SHA-256>
download() {
    say "Downloading Atelier ${version}…"
    # HTTPS only, redirects included.
    curl --fail --location --proto '=https' --proto-redir '=https' --tlsv1.2 \
        --progress-bar --output "$2" "$1" || fail "the download failed: $1"

    if command -v sha256sum > /dev/null 2>&1; then
        actual="$(sha256sum "$2")"
    else
        need shasum
        actual="$(shasum -a 256 "$2")"
    fi
    actual="${actual%% *}"
    [ "${actual}" = "$3" ] || fail "the downloaded file isn't the expected one, nothing was installed.
  expected: $3
  received: ${actual}"
    say "Checked: the file is the one published for ${version}."
}

# True when version $1 is newer than version $2 (their X.Y.Z numbers; a
# release candidate's suffix is ignored).
is_newer() {
    [ "${1%%-*}" != "${2%%-*}" ] &&
        [ "$(printf '%s\n%s\n' "${1%%-*}" "${2%%-*}" |
            sort -t . -k1,1n -k2,2n -k3,3n | tail -n 1)" = "${1%%-*}" ]
}

# plist_value <Info.plist> <key>: the value, or nothing.
plist_value() {
    /usr/libexec/PlistBuddy -c "Print :$2" "$1" 2> /dev/null || true
}

install_macos() {
    # Asked to the hardware: `uname -m` says x86_64 in a terminal under
    # Rosetta, on a Mac that runs the app perfectly.
    [ "$(sysctl -n hw.optional.arm64 2> /dev/null || true)" = "1" ] ||
        fail "Atelier needs a Mac with Apple silicon (M1 or later)."
    need ditto
    need codesign

    if [ -n "${ATELIER_INSTALL_DIR:-}" ]; then
        folder="${ATELIER_INSTALL_DIR}"
    elif [ -e "${HOME}/Applications/Atelier.app" ] && [ ! -e /Applications/Atelier.app ]; then
        folder="${HOME}/Applications"
    elif [ -w /Applications ]; then
        folder=/Applications
    elif [ -e /Applications/Atelier.app ]; then
        fail "Atelier is in /Applications, which this account can't change. Ask an administrator."
    else
        folder="${HOME}/Applications"
    fi
    case "${folder}" in
        /*) ;;
        *) folder="$(pwd)/${folder}" ;;
    esac
    app="${folder%/}/Atelier.app"

    if [ -e "${app}" ]; then
        [ "$(plist_value "${app}/Contents/Info.plist" CFBundleIdentifier)" = "${bundle_id}" ] ||
            fail "${app} isn't Atelier: move it away, then try again."
        installed="$(plist_value "${app}/Contents/Info.plist" CFBundleShortVersionString)"
        if [ -n "${installed}" ] && is_newer "${installed}" "${version}"; then
            say "Atelier ${installed} is already installed in ${folder}, newer than ${version}: nothing to do."
            return 0
        fi
        if ps -axo comm= | grep -qxF "${app}/Contents/MacOS/atelier"; then
            fail "Atelier is running: quit it, then try again."
        fi
    fi

    make_staging "${folder}"
    download "${macos_url}" "${staging}/Atelier.zip" "${macos_sha256}"

    ditto -x -k "${staging}/Atelier.zip" "${staging}" || fail "the archive can't be unpacked."
    new_app="${staging}/Atelier.app"
    codesign --verify --deep --strict "${new_app}" || fail "the app is damaged (its signature doesn't match)."
    found="$(plist_value "${new_app}/Contents/Info.plist" CFBundleShortVersionString)"
    [ "${found}" = "${version}" ] || fail "the archive holds Atelier ${found}, not ${version}."

    refused="can't replace ${app}. If macOS blocked your terminal, allow it in
  System Settings › Privacy & Security › App Management, then try again."
    if [ -e "${app}" ]; then
        installed_app="${app}"
        mv "${app}" "${staging}/previous.app" || fail "${refused}"
    fi
    mv "${new_app}" "${app}" || fail "${refused}"

    say "Atelier ${version} is installed in ${folder}."
    say "Open it from your applications, or with: open \"${app}\""
}

install_linux() {
    [ "$(uname -m)" = "x86_64" ] || fail "Atelier for Linux needs a 64-bit Intel or AMD computer (x86-64)."

    folder="${ATELIER_INSTALL_DIR:-${HOME}/Applications}"
    case "${folder}" in
        /*) ;;
        *) folder="$(pwd)/${folder}" ;;
    esac
    app="${folder%/}/Atelier.AppImage"
    [ ! -d "${app}" ] || fail "${app} is a folder: move it away, then try again."

    make_staging "${folder}"
    download "${linux_url}" "${staging}/Atelier.AppImage" "${linux_sha256}"
    chmod +x "${staging}/Atelier.AppImage"
    # Replacing the file of a running AppImage is safe: it keeps the old one.
    mv -f "${staging}/Atelier.AppImage" "${app}" || fail "can't write ${app}."

    say "Atelier ${version} is installed: ${app}"
    say "Run it with: \"${app}\""
}

main() {
    # An app owned by root couldn't update itself afterwards.
    [ "$(id -u)" != "0" ] || fail "don't run this with sudo: run it as yourself."
    [ -n "${HOME:-}" ] || fail "HOME isn't set."
    need curl

    trap clean_up EXIT
    trap 'exit 1' HUP INT TERM

    case "$(uname -s)" in
        Darwin) install_macos ;;
        Linux) install_linux ;;
        *) fail "Atelier runs on macOS and Linux only." ;;
    esac
}

main "$@"
