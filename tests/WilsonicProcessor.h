// Stub WilsonicProcessor for the standalone test binaries.
//
// Source/RecurrenceRelation.cpp includes "WilsonicProcessor.h" only for the
// paint() signature, which takes a WilsonicProcessor& it never uses. The
// Makefile copies that file verbatim into build/, where this stub (found
// through -I.) wins over the real header and its JUCE plugin stack.
#pragma once

class WilsonicProcessor;
