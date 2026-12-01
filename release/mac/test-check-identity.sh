#!/usr/bin/env bash
# Test for release/mac/check-identity.sh. It fabricates the six product
# bundles and then breaks them one field at a time, so it needs neither Xcode
# nor a certificate. Runs on bash 3.2 (macOS).
# Usage: release/mac/test-check-identity.sh
set -euo pipefail

SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CHECK="$SELF_DIR/check-identity.sh"
# shellcheck source=test-lib.sh
. "$SELF_DIR/test-lib.sh"

SANDBOX="$(mktemp -d -t wilsonic-identity-test)"
trap 'rm -rf "$SANDBOX"' EXIT
STUB_UNIVERSAL="$SANDBOX/stub-universal"
make_stub "$STUB_UNIVERSAL" arm64 x86_64
W="$SANDBOX/good/w"; C="$SANDBOX/good/c"
make_products "$W" "$C"
all_six() { # wilsonic-dir controller-dir
    echo "$1/Wilsonic.app"; echo "$1/Wilsonic.component"; echo "$1/Wilsonic.vst3"
    echo "$2/WilsonicController.app"; echo "$2/WilsonicController.component"; echo "$2/WilsonicController.vst3"
}
run_check() { # logfile bundles...
    local log="$1" rc=0; shift
    "$CHECK" "$@" > "$log" 2>&1 || rc=$?
    echo "$rc"
}
set_key() { # bundle keypath value
    /usr/libexec/PlistBuddy -c "Set $2 $3" "$1/Contents/Info.plist"
}
# A fresh copy of the good products with one thing wrong.
broken() { # label -> sets BW and BC
    BW="$SANDBOX/$1/w"; BC="$SANDBOX/$1/c"
    mkdir -p "$SANDBOX/$1"
    ditto "$W" "$BW"; ditto "$C" "$BC"
}

echo "script exists and is executable"
[ -x "$CHECK" ] && ok "check-identity.sh executable" || bad "check-identity.sh missing or not executable"

echo "accepts the six correct bundles"
# shellcheck disable=SC2046
rc="$(IFS=$'\n'; run_check "$SANDBOX/good.log" $(all_six "$W" "$C"))"
expect_zero "exit status 0" "$rc" "$SANDBOX/good.log"
expect_grep "says what it checked" "six bundles" "$SANDBOX/good.log"

echo "refuses the v0.43 mistake: controller bundles with Wilsonic's Info.plist"
broken v043
for b in app component vst3; do
    cp "$BW/Wilsonic.$b/Contents/Info.plist" "$BC/WilsonicController.$b/Contents/Info.plist"
    set_key "$BC/WilsonicController.$b" :CFBundleExecutable WilsonicController
done
# shellcheck disable=SC2046
rc="$(IFS=$'\n'; run_check "$SANDBOX/v043.log" $(all_six "$BW" "$BC"))"
expect_nonzero "non-zero exit" "$rc" "$SANDBOX/v043.log"
expect_grep "reports the AU type it found" "type is 'aumu', expected 'aumi'" "$SANDBOX/v043.log"
expect_grep "reports the AU subtype it found" "subtype is 'Wlsn', expected 'Wlsc'" "$SANDBOX/v043.log"
expect_grep "reports the factory function" "WilsonicAUFactory" "$SANDBOX/v043.log"
expect_grep "reports the controller app's bundle identifier" "WilsonicController.app: CFBundleIdentifier" "$SANDBOX/v043.log"
expect_grep "reports the controller VST3's bundle identifier" "WilsonicController.vst3: CFBundleIdentifier" "$SANDBOX/v043.log"
expect_no_grep "does not blame the Wilsonic bundles" "Wilsonic.component:" "$SANDBOX/v043.log"

echo "refuses each wrong field on its own"
one_field() { # label bundle-relative keypath value pattern
    broken "$1"
    local target
    case "$2" in Wilsonic.*) target="$BW/$2" ;; *) target="$BC/$2" ;; esac
    set_key "$target" "$3" "$4"
    # shellcheck disable=SC2046
    rc="$(IFS=$'\n'; run_check "$SANDBOX/$1.log" $(all_six "$BW" "$BC"))"
    expect_nonzero "$1: non-zero exit" "$rc" "$SANDBOX/$1.log"
    expect_grep "$1: names the field" "$5" "$SANDBOX/$1.log"
}
one_field type         WilsonicController.component :AudioComponents:0:type aufx "type is 'aufx'"
one_field subtype      Wilsonic.component :AudioComponents:0:subtype Xxxx "subtype is 'Xxxx'"
one_field manufacturer Wilsonic.component :AudioComponents:0:manufacturer Nope "manufacturer is 'Nope'"
one_field factory      WilsonicController.component :AudioComponents:0:factoryFunction WilsonicAUFactory "factoryFunction is 'WilsonicAUFactory'"
one_field name         WilsonicController.component :AudioComponents:0:name "MarcusSatellite:\ Wilsonic" "name is 'MarcusSatellite: Wilsonic'"
one_field bundleid     Wilsonic.vst3 :CFBundleIdentifier com.PerfectBuzzMusic.WilsonicController "Wilsonic.vst3: CFBundleIdentifier"
one_field executable   WilsonicController.app :CFBundleExecutable Wilsonic "CFBundleExecutable is 'Wilsonic'"

echo "refuses a component with no AudioComponents entry"
broken noau
/usr/libexec/PlistBuddy -c 'Delete :AudioComponents' "$BC/WilsonicController.component/Contents/Info.plist"
rc="$(run_check "$SANDBOX/noau.log" "$BC/WilsonicController.component")"
expect_nonzero "non-zero exit" "$rc" "$SANDBOX/noau.log"
expect_grep "says the entry is missing" "type is missing" "$SANDBOX/noau.log"

echo "refuses a component with two AudioComponents entries"
broken twoau
/usr/libexec/PlistBuddy -c 'Add :AudioComponents:1 dict' -c 'Add :AudioComponents:1:type string aumu' \
    "$BC/WilsonicController.component/Contents/Info.plist"
rc="$(run_check "$SANDBOX/twoau.log" "$BC/WilsonicController.component")"
expect_nonzero "non-zero exit" "$rc" "$SANDBOX/twoau.log"
expect_grep "counts the entries" "2 AudioComponents entries" "$SANDBOX/twoau.log"

echo "refuses a bundle it has no expectation for, a missing bundle, and no arguments"
mkdir -p "$SANDBOX/other"
make_bundle "$SANDBOX/other/Stranger.vst3" Stranger BNDL com.example.Stranger
rc="$(run_check "$SANDBOX/stranger.log" "$SANDBOX/other/Stranger.vst3")"
expect_nonzero "unknown bundle: non-zero exit" "$rc" "$SANDBOX/stranger.log"
expect_grep "unknown bundle: says so" "no expected identity" "$SANDBOX/stranger.log"
rc="$(run_check "$SANDBOX/gone.log" "$SANDBOX/nowhere/Wilsonic.app")"
expect_nonzero "missing bundle: non-zero exit" "$rc" "$SANDBOX/gone.log"
expect_grep "missing bundle: says so" "Info.plist not found" "$SANDBOX/gone.log"
rc="$(run_check "$SANDBOX/noargs.log")"
expect_nonzero "no arguments: non-zero exit" "$rc" "$SANDBOX/noargs.log"

finish
