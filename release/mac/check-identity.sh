#!/usr/bin/env bash
# Check that each product bundle says it is the product its name says it is.
#
# The v0.43 installer shipped WilsonicController.app, .component and .vst3
# with Wilsonic's Info.plist inside. The controller component therefore
# registered as a second copy of the Wilsonic instrument (aumu Wlsn Mrcs)
# and never appeared as a MIDI effect in Logic, and auval did not list it.
# Nothing looked at the plists before the package went out. This script does.
#
# Usage: release/mac/check-identity.sh <bundle>...
#
# The expectation for a bundle comes from its file name. For every bundle:
#   CFBundleIdentifier   com.PerfectBuzzMusic.<Product>
#   CFBundleExecutable   <Product>
# and for a .component, exactly one AudioComponents entry with:
#   type                 aumu for Wilsonic, aumi for WilsonicController
#   subtype              Wlsn for Wilsonic, Wlsc for WilsonicController
#   manufacturer         Mrcs
#   name                 MarcusSatellite: <Product>
#   factoryFunction      <Product>AUFactory
#
# These values are what hosts key saved sessions on, so they are written down
# here on purpose and are not read from the .jucer files: a change to a .jucer
# that alters one of them should fail this check and be a decision.
#
# Every bundle is checked and every mismatch is printed before the script
# exits non-zero. Runs on bash 3.2 (macOS) with only PlistBuddy.
set -euo pipefail

PLISTBUDDY=/usr/libexec/PlistBuddy
MANUFACTURER="Mrcs"
AU_NAME_PREFIX="MarcusSatellite: "
BUNDLE_ID_PREFIX="com.PerfectBuzzMusic."

die() { echo "check-identity.sh: $*" >&2; exit 1; }

[ $# -gt 0 ] || die "usage: check-identity.sh <bundle>..."
[ -x "$PLISTBUDDY" ] || die "$PLISTBUDDY not found"

misses=0
miss() { misses=$((misses+1)); echo "check-identity.sh: $*" >&2; }

# The value at a key path, or nothing when the key is not there.
value_of() { # plist keypath
    "$PLISTBUDDY" -c "Print $2" "$1" 2>/dev/null || true
}
expect_value() { # bundle-name plist keypath label expected
    local actual
    actual="$(value_of "$2" "$3")"
    if [ -z "$actual" ]; then
        miss "$1: $4 is missing, expected '$5'"
    elif [ "$actual" != "$5" ]; then
        miss "$1: $4 is '$actual', expected '$5'"
    fi
}
# Sets AU_TYPE and AU_SUBTYPE for a product, or returns 1 for an unknown one.
au_codes_of() { # product
    case "$1" in
        Wilsonic)           AU_TYPE="aumu"; AU_SUBTYPE="Wlsn" ;;
        WilsonicController) AU_TYPE="aumi"; AU_SUBTYPE="Wlsc" ;;
        *) return 1 ;;
    esac
}
count_audio_components() { # plist
    local i=0
    while "$PLISTBUDDY" -c "Print :AudioComponents:$i" "$1" >/dev/null 2>&1; do i=$((i+1)); done
    echo "$i"
}

check_bundle() { # bundle path
    local bundle="${1%/}" name product ext plist count
    name="$(basename "$bundle")"
    product="${name%.*}"
    ext="${name##*.}"
    plist="$bundle/Contents/Info.plist"
    if ! au_codes_of "$product"; then
        miss "$name: no expected identity for this bundle"
        return 0
    fi
    case "$ext" in
        app|component|vst3) ;;
        *) miss "$name: no expected identity for this bundle"; return 0 ;;
    esac
    if [ ! -f "$plist" ]; then
        miss "$name: Info.plist not found at $plist"
        return 0
    fi
    expect_value "$name" "$plist" :CFBundleIdentifier CFBundleIdentifier "$BUNDLE_ID_PREFIX$product"
    expect_value "$name" "$plist" :CFBundleExecutable CFBundleExecutable "$product"
    [ "$ext" = "component" ] || return 0
    count="$(count_audio_components "$plist")"
    if [ "$count" -gt 1 ]; then
        miss "$name: $count AudioComponents entries, expected 1"
    fi
    expect_value "$name" "$plist" :AudioComponents:0:type "AudioComponents type" "$AU_TYPE"
    expect_value "$name" "$plist" :AudioComponents:0:subtype "AudioComponents subtype" "$AU_SUBTYPE"
    expect_value "$name" "$plist" :AudioComponents:0:manufacturer "AudioComponents manufacturer" "$MANUFACTURER"
    expect_value "$name" "$plist" :AudioComponents:0:name "AudioComponents name" "$AU_NAME_PREFIX$product"
    expect_value "$name" "$plist" :AudioComponents:0:factoryFunction "AudioComponents factoryFunction" "${product}AUFactory"
}

for bundle in "$@"; do
    check_bundle "$bundle"
done

count_word() { # n
    case "$1" in
        1) echo "one bundle" ;; 2) echo "two bundles" ;; 3) echo "three bundles" ;;
        4) echo "four bundles" ;; 5) echo "five bundles" ;; 6) echo "six bundles" ;;
        *) echo "$1 bundles" ;;
    esac
}
if [ "$misses" -ne 0 ]; then
    die "$misses identity mismatch(es) in $(count_word $#); a host would load a mislabelled plugin as the wrong one or not at all"
fi
echo "check-identity.sh: the identity of $(count_word $#) matches (bundle identifier, executable, Audio Unit type, subtype, manufacturer, name and factory function)"
