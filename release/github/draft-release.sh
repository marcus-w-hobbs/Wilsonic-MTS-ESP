#!/usr/bin/env bash
# Creates the draft GitHub release for one version and attaches the two
# installers (Phase 5 of plans/release-pipeline.md). It only ever makes a
# draft: publishing is a click on the release page, after the installers have
# been tested.
#
# Usage:
#   release/github/draft-release.sh --version 0.44.0 --target <commit sha> \
#       [--prerelease] [--dry-run] [--notes <file>] <installer.pkg> <installer.exe>
#
# The files are attached under the names they were built with, so the
# Windows installer keeps its -unsigned suffix for as long as it is unsigned.
# The body is GitHub's generated notes (merged pull requests since the last
# release, grouped by .github/release.yml) with the sha256 of each installer
# in front of them.
#
# --notes <file> gives the body I wrote for this version, which the workflow
# passes when release/notes/v<version>.md exists on the tagged commit. The
# table of installers and their sha256 replaces the line "<!-- installers -->"
# in that file, or goes at the end when the file has no such line, and
# GitHub's generated notes are left out.
#
# --dry-run does every check and prints the gh command without running it.
# The script also refuses to create anything on a pull_request event on its
# own account, whatever the workflow says. Needs gh and a token with
# contents: write in GH_TOKEN. Runs on bash 3.2.
set -euo pipefail

die() { echo "draft-release.sh: $*" >&2; exit 1; }

version=""; target=""; prerelease=0; dry_run=0; written=""
files=()
while [ $# -gt 0 ]; do
    case "$1" in
        --version)    [ $# -ge 2 ] || die "--version needs a value"; version="$2"; shift 2 ;;
        --target)     [ $# -ge 2 ] || die "--target needs a value"; target="$2"; shift 2 ;;
        --prerelease) prerelease=1; shift ;;
        --dry-run)    dry_run=1; shift ;;
        --notes)      [ $# -ge 2 ] || die "--notes needs a file"; written="$2"; shift 2 ;;
        --*)          die "unknown option $1" ;;
        *)            files+=("$1"); shift ;;
    esac
done

# The version becomes a tag name and part of a command line, so accept only
# what VERSION.txt can hold: MAJOR.MINOR.PATCH with an optional -PRERELEASE.
if ! printf '%s' "$version" | grep -Eq '^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.]+)?$'; then
    die "--version must look like 0.44.0 or 0.45.0-beta, got '$version'"
fi
if ! printf '%s' "$target" | grep -Eq '^[0-9a-f]{40}$'; then
    die "--target must be a full commit sha, got '$target'"
fi
case "$version" in
    *-*) [ "$prerelease" -eq 1 ] || die "version $version has a pre-release suffix, so pass --prerelease" ;;
    *)   [ "$prerelease" -eq 0 ] || die "version $version has no pre-release suffix, so do not pass --prerelease" ;;
esac

if [ -n "$written" ] && [ ! -s "$written" ]; then
    die "notes file $written is missing or empty"
fi

# Exactly one macOS package and one Windows installer, both for this version.
[ "${#files[@]}" -eq 2 ] || die "expected two files, a .pkg and an .exe, got ${#files[@]}"
pkg=""; exe=""
for f in "${files[@]}"; do
    [ -s "$f" ] || die "$f is missing or empty"
    name="$(basename "$f")"
    case "$name" in
        "Wilsonic_Mac_v${version}.pkg"|"Wilsonic_Mac_v${version}-unsigned.pkg")
            [ -z "$pkg" ] || die "two macOS packages given"; pkg="$f" ;;
        "Wilsonic_Win64_v${version}.exe"|"Wilsonic_Win64_v${version}-unsigned.exe")
            [ -z "$exe" ] || die "two Windows installers given"; exe="$f" ;;
        *) die "$name is not an installer for version $version" ;;
    esac
done
[ -n "$pkg" ] || die "no macOS package given"
[ -n "$exe" ] || die "no Windows installer given"

# A real release never carries an unsigned macOS package. The Windows
# installer is unsigned by decision 4 in the plan, so its suffix is allowed.
if [ "$dry_run" -eq 0 ]; then
    case "$(basename "$pkg")" in
        *-unsigned.pkg) die "refusing to release an unsigned macOS package" ;;
    esac
    if [ "${GITHUB_EVENT_NAME:-}" = "pull_request" ]; then
        die "refusing to create a release on a pull_request event"
    fi
fi

sha256_of() {
    if command -v sha256sum > /dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1
    else shasum -a 256 "$1" | cut -d' ' -f1; fi
}

tag="v${version}"
notes="$(mktemp 2>/dev/null || mktemp -t wilsonic-release-notes)"
trap 'rm -f "$notes"' EXIT

installers_table() {
    echo "## Installers"
    echo
    echo "| File | sha256 |"
    echo "|------|--------|"
    for f in "$pkg" "$exe"; do
        echo "| \`$(basename "$f")\` | \`$(sha256_of "$f")\` |"
    done
}

cmd=(gh release create "$tag" --draft --title "Wilsonic ${version}" --target "$target")
if [ -n "$written" ]; then
    # My notes say in their own words what each installer is, so only the
    # table goes in.
    placed=0
    while IFS= read -r line || [ -n "$line" ]; do
        # A file saved with CRLF endings still has its marker found.
        bare="${line%$'\r'}"
        if [ "$placed" -eq 0 ] && [ "$bare" = "<!-- installers -->" ]; then
            installers_table; placed=1
        else
            printf '%s\n' "$line"
        fi
    done < "$written" > "$notes"
    if [ "$placed" -eq 0 ]; then { echo; installers_table; } >> "$notes"; fi
else
    {
        installers_table
        case "$(basename "$exe")" in
            *-unsigned.exe)
                echo
                echo "The Windows installer is not code signed, so Windows SmartScreen asks before it runs."
                ;;
        esac
        echo
    } > "$notes"
    cmd+=(--generate-notes)
fi
cmd+=(--notes-file "$notes")
if [ "$prerelease" -eq 1 ]; then cmd+=(--prerelease); fi
cmd+=("$pkg" "$exe")

echo "release notes as written by this script:"
sed 's/^/  | /' "$notes"

if [ "$dry_run" -eq 1 ]; then
    echo "dry run, not running: ${cmd[*]}"
    exit 0
fi

# GitHub allows several drafts with one tag name, and a second release for a
# published tag is an error halfway through. Look first and stop with a
# sentence that says what to do.
if existing="$(gh release view "$tag" --json isDraft --jq .isDraft 2>/dev/null)"; then
    if [ "$existing" = "true" ]; then
        die "a draft release for $tag already exists; delete it on the releases page and run this job again"
    fi
    die "release $tag is already published; a new build needs a new version"
fi

"${cmd[@]}"
echo "created the draft release for $tag"
