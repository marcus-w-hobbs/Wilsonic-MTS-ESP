#!/usr/bin/env bash
# Test for draft-release.sh. It never talks to GitHub: gh is replaced by a
# fake on PATH that records its arguments and answers "release view" the way
# the case under test needs. Runs on bash 3.2 (macOS) and on the runners.
# Usage: release/github/test-draft-release.sh
set -euo pipefail

SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCRIPT="$SELF_DIR/draft-release.sh"
SHA="0123456789abcdef0123456789abcdef01234567"

pass=0; fail=0
ok()  { pass=$((pass+1)); echo "  ok   $1"; }
bad() { fail=$((fail+1)); echo "  FAIL $1"; }
expect_grep() { # desc pattern file
    if grep -q -- "$2" "$3" 2>/dev/null; then ok "$1"; else bad "$1 (no '$2' in $3)"; fi
}
expect_no_grep() { # desc pattern file
    if grep -q -- "$2" "$3" 2>/dev/null; then bad "$1 (found '$2' in $3)"; else ok "$1"; fi
}
expect_rc() { # desc want_rc log cmd...
    local desc="$1" want="$2" log="$3"; shift 3
    local rc=0; "$@" > "$log" 2>&1 || rc=$?
    if [ "$rc" -eq "$want" ]; then ok "$desc"; else bad "$desc (rc $rc, want $want)"; sed 's/^/    | /' "$log"; fi
}

SANDBOX="$(mktemp -d 2>/dev/null || mktemp -d -t wilsonic-release-test)"
trap 'rm -rf "$SANDBOX"' EXIT
LOG="$SANDBOX/run.log"
CALLS="$SANDBOX/gh-calls.log"
export CALLS

# The fake gh. FAKE_VIEW says what "release view" finds: none, draft or
# published. "release create" records its arguments and keeps a copy of the
# notes file, which the real script deletes on exit.
mkdir -p "$SANDBOX/bin"
cat > "$SANDBOX/bin/gh" <<'EOF'
#!/usr/bin/env bash
echo "gh $*" >> "$CALLS"
if [ "$1 $2" = "release view" ]; then
    case "${FAKE_VIEW:-none}" in
        none)      echo "release not found" >&2; exit 1 ;;
        draft)     echo true ;;
        published) echo false ;;
    esac
    exit 0
fi
if [ "$1 $2" = "release create" ]; then
    prev=""
    for a in "$@"; do
        if [ "$prev" = "--notes-file" ]; then cp "$a" "$CALLS.notes"; fi
        prev="$a"
    done
    exit 0
fi
exit 2
EOF
chmod +x "$SANDBOX/bin/gh"
PATH="$SANDBOX/bin:$PATH"; export PATH
unset GITHUB_EVENT_NAME || true

F="$SANDBOX/files"; mkdir -p "$F"
for n in Wilsonic_Mac_v0.44.0.pkg Wilsonic_Mac_v0.44.0-unsigned.pkg \
         Wilsonic_Win64_v0.44.0-unsigned.exe Wilsonic_Win64_v0.44.0.exe \
         Wilsonic_Mac_v0.45.0-beta.pkg Wilsonic_Win64_v0.45.0-beta-unsigned.exe \
         Wilsonic_Mac_v0.43.0.pkg; do
    echo "contents of $n" > "$F/$n"
done
: > "$F/empty.pkg"
PKG="$F/Wilsonic_Mac_v0.44.0.pkg"
EXE="$F/Wilsonic_Win64_v0.44.0-unsigned.exe"
reset() { rm -f "$CALLS" "$CALLS.notes"; }

echo "file exists"
if [ -x "$SCRIPT" ]; then ok "draft-release.sh executable"; else bad "draft-release.sh missing or not executable"; echo; echo "$pass passed, $fail failed"; exit 1; fi

echo "a release build creates a draft with both installers"
reset
expect_rc "exit status 0" 0 "$LOG" "$SCRIPT" --version 0.44.0 --target "$SHA" "$PKG" "$EXE"
expect_grep "looks for an existing release first" "^gh release view v0.44.0" "$CALLS"
expect_grep "creates tag v0.44.0" "^gh release create v0.44.0 " "$CALLS"
expect_grep "as a draft" " --draft " "$CALLS"
expect_grep "with the title" "--title Wilsonic 0.44.0 " "$CALLS"
expect_grep "at the commit that was built" "--target $SHA " "$CALLS"
expect_grep "with generated notes" " --generate-notes " "$CALLS"
expect_grep "attaches the package" "Wilsonic_Mac_v0.44.0.pkg" "$CALLS"
expect_grep "attaches the installer under its -unsigned name" "Wilsonic_Win64_v0.44.0-unsigned.exe" "$CALLS"
expect_no_grep "not a pre-release" "--prerelease" "$CALLS"
PKG_SHA="$( (sha256sum "$PKG" 2>/dev/null || shasum -a 256 "$PKG") | cut -d' ' -f1)"
expect_grep "notes carry the package sha256" "$PKG_SHA" "$CALLS.notes"
expect_grep "notes say the Windows installer is unsigned" "not code signed" "$CALLS.notes"

echo "a signed Windows installer gets no SmartScreen sentence"
reset
expect_rc "exit status 0" 0 "$LOG" "$SCRIPT" --version 0.44.0 --target "$SHA" "$F/Wilsonic_Win64_v0.44.0.exe" "$PKG"
expect_no_grep "no unsigned sentence" "not code signed" "$CALLS.notes"

echo "a version with a suffix is a pre-release"
reset
expect_rc "exit status 0" 0 "$LOG" "$SCRIPT" --version 0.45.0-beta --target "$SHA" --prerelease \
    "$F/Wilsonic_Mac_v0.45.0-beta.pkg" "$F/Wilsonic_Win64_v0.45.0-beta-unsigned.exe"
expect_grep "passes --prerelease" "^gh release create v0.45.0-beta .* --prerelease " "$CALLS"
reset
expect_rc "a suffix without --prerelease is refused" 1 "$LOG" "$SCRIPT" --version 0.45.0-beta --target "$SHA" \
    "$F/Wilsonic_Mac_v0.45.0-beta.pkg" "$F/Wilsonic_Win64_v0.45.0-beta-unsigned.exe"
expect_rc "--prerelease without a suffix is refused" 1 "$LOG" "$SCRIPT" --version 0.44.0 --target "$SHA" --prerelease "$PKG" "$EXE"
if [ -e "$CALLS" ]; then bad "gh was called for a refused version"; else ok "gh never called"; fi

echo "written notes replace the generated ones"
reset
NOTES="$F/v0.44.0.md"
printf 'This is what I built.\n\n<!-- installers -->\n\n## New\n\nGenus Space.\n' > "$NOTES"
expect_rc "exit status 0" 0 "$LOG" "$SCRIPT" --version 0.44.0 --target "$SHA" --notes "$NOTES" "$PKG" "$EXE"
expect_no_grep "no generated notes" "--generate-notes" "$CALLS"
expect_grep "body carries my notes" "This is what I built" "$CALLS.notes"
expect_grep "body carries the package sha256" "$PKG_SHA" "$CALLS.notes"
expect_no_grep "the marker is replaced" "<!-- installers -->" "$CALLS.notes"
if [ "$(grep -n 'sha256' "$CALLS.notes" | head -1 | cut -d: -f1)" -lt "$(grep -n '^## New' "$CALLS.notes" | cut -d: -f1)" ]; then
    ok "the table sits where the marker was"; else bad "the table sits where the marker was"; fi
reset
printf 'Intro.\r\n\r\n<!-- installers -->\r\n\r\n## New\r\n' > "$NOTES"
expect_rc "notes with CRLF endings" 0 "$LOG" "$SCRIPT" --version 0.44.0 --target "$SHA" --notes "$NOTES" "$PKG" "$EXE"
expect_no_grep "the marker is still replaced" "<!-- installers -->" "$CALLS.notes"
reset
printf 'Notes with no marker.\n' > "$NOTES"
expect_rc "notes without a marker" 0 "$LOG" "$SCRIPT" --version 0.44.0 --target "$SHA" --notes "$NOTES" "$PKG" "$EXE"
if [ "$(grep -n 'Notes with no marker' "$CALLS.notes" | cut -d: -f1)" -lt "$(grep -n 'sha256' "$CALLS.notes" | head -1 | cut -d: -f1)" ]; then
    ok "the table goes at the end"; else bad "the table goes at the end"; fi
reset
expect_rc "a notes file that does not exist is refused" 1 "$LOG" "$SCRIPT" --version 0.44.0 --target "$SHA" --notes "$F/nope.md" "$PKG" "$EXE"
: > "$NOTES"
expect_rc "an empty notes file is refused" 1 "$LOG" "$SCRIPT" --version 0.44.0 --target "$SHA" --notes "$NOTES" "$PKG" "$EXE"
if [ -e "$CALLS" ]; then bad "gh was called for refused notes"; else ok "gh never called"; fi

echo "a dry run checks everything and creates nothing"
reset
expect_rc "exit status 0 with an unsigned package" 0 "$LOG" "$SCRIPT" --version 0.44.0 --target "$SHA" --dry-run \
    "$F/Wilsonic_Mac_v0.44.0-unsigned.pkg" "$EXE"
expect_grep "prints the command" "dry run, not running: gh release create v0.44.0" "$LOG"
if [ -e "$CALLS" ]; then bad "gh was called in a dry run"; else ok "gh never called"; fi

echo "refusals"
reset
expect_rc "an unsigned macOS package" 1 "$LOG" "$SCRIPT" --version 0.44.0 --target "$SHA" "$F/Wilsonic_Mac_v0.44.0-unsigned.pkg" "$EXE"
expect_grep "says why" "unsigned macOS package" "$LOG"
GITHUB_EVENT_NAME=pull_request expect_rc "a pull_request event" 1 "$LOG" "$SCRIPT" --version 0.44.0 --target "$SHA" "$PKG" "$EXE"
expect_grep "says why" "pull_request" "$LOG"
expect_rc "a package for another version" 1 "$LOG" "$SCRIPT" --version 0.44.0 --target "$SHA" "$F/Wilsonic_Mac_v0.43.0.pkg" "$EXE"
expect_rc "a missing Windows installer" 1 "$LOG" "$SCRIPT" --version 0.44.0 --target "$SHA" "$PKG"
expect_rc "two macOS packages" 1 "$LOG" "$SCRIPT" --version 0.44.0 --target "$SHA" "$PKG" "$F/Wilsonic_Mac_v0.44.0-unsigned.pkg"
expect_rc "an empty file" 1 "$LOG" "$SCRIPT" --version 0.44.0 --target "$SHA" "$F/empty.pkg" "$EXE"
expect_rc "a file that does not exist" 1 "$LOG" "$SCRIPT" --version 0.44.0 --target "$SHA" "$PKG" "$F/nope.exe"
expect_rc "a version that is not a version" 1 "$LOG" "$SCRIPT" --version 'v0.44; rm -rf x' --target "$SHA" "$PKG" "$EXE"
expect_rc "a short commit sha" 1 "$LOG" "$SCRIPT" --version 0.44.0 --target abc1234 "$PKG" "$EXE"
expect_rc "an unknown option" 1 "$LOG" "$SCRIPT" --version 0.44.0 --target "$SHA" --publish "$PKG" "$EXE"
if [ -e "$CALLS" ]; then bad "gh was called for a refused input"; else ok "gh never called"; fi

echo "an existing release stops the job before anything is created"
reset
FAKE_VIEW=draft expect_rc "an existing draft" 1 "$LOG" "$SCRIPT" --version 0.44.0 --target "$SHA" "$PKG" "$EXE"
expect_grep "says to delete the draft" "delete it on the releases page" "$LOG"
expect_no_grep "does not create" "release create" "$CALLS"
reset
FAKE_VIEW=published expect_rc "a published release" 1 "$LOG" "$SCRIPT" --version 0.44.0 --target "$SHA" "$PKG" "$EXE"
expect_grep "says it is published" "already published" "$LOG"
expect_no_grep "does not create" "release create" "$CALLS"

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
