#!/usr/bin/env bash
#
# Regenerate the manual's screenshots from a release installer, so the
# pictures in the manual come from the same binary that users download.
# The package is expanded into a temporary folder and nothing is installed.
#
# Usage:
#   scripts/screenshots-from-pkg.sh <Wilsonic_Mac_v*.pkg | version> [manifest] [output-dir]
#
# Examples:
#   scripts/screenshots-from-pkg.sh ~/Downloads/Wilsonic_Mac_v0.45.0.pkg
#   scripts/screenshots-from-pkg.sh 0.45.0     # downloads the package from the v0.45.0 release, draft or published
#
# The second form needs gh, signed in as someone who can see the release.
# The notes in scripts/regenerate_manual_screenshots.sh apply here too: quit
# any running Wilsonic first, and expect the window to appear briefly.

set -euo pipefail

die() { echo "screenshots-from-pkg.sh: $*" >&2; exit 1; }

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
[ $# -ge 1 ] || die "usage: $0 <Wilsonic_Mac_v*.pkg | version> [manifest] [output-dir]"
source_arg="$1"; shift

command -v pkgutil > /dev/null 2>&1 || die "pkgutil not found; this script runs on macOS"

work="$(mktemp -d 2>/dev/null || mktemp -d -t wilsonic-screenshots)"
trap 'rm -rf "$work"' EXIT

if [ -f "$source_arg" ]; then
    pkg="$source_arg"
elif printf '%s' "$source_arg" | grep -Eq '^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.]+)?$'; then
    command -v gh > /dev/null 2>&1 || die "gh not found; pass the path of a downloaded .pkg"
    mkdir "$work/download"
    gh release download "v$source_arg" --pattern "Wilsonic_Mac_v$source_arg.pkg" --dir "$work/download" \
        || die "could not download Wilsonic_Mac_v$source_arg.pkg from the v$source_arg release"
    pkg="$work/download/Wilsonic_Mac_v$source_arg.pkg"
else
    die "'$source_arg' is neither a file nor a version like 0.45.0"
fi

pkgutil --expand-full "$pkg" "$work/expanded" || die "could not expand $pkg"
app="$(find "$work/expanded" -maxdepth 3 -type d -name Wilsonic.app | head -n 1)"
[ -n "$app" ] || die "no Wilsonic.app inside $pkg"

echo "screenshots from $(basename "$pkg")"
"$REPO_ROOT/scripts/regenerate_manual_screenshots.sh" "$app" "$@"
