// Stub WilsonicProcessor for the standalone test binaries.
//
// Source/RecurrenceRelation.cpp and Source/ScalaTuningImp.cpp include
// "WilsonicProcessor.h" only for paint(). The Makefile copies those files
// verbatim into build/, where this stub (found through -I.) wins over the
// real header and its JUCE plugin stack.
#pragma once

#include <JuceHeader.h>

// ScalaTuningImp's fallback paint() calls processor.getAppSkin().getBgColor(),
// so this stub is a complete type with just that. No test exercises painting.
struct WilsonicProcessorAppSkinStub
{
    Colour getBgColor() const { return Colour(); }
};

class WilsonicProcessor
{
public:
    WilsonicProcessorAppSkinStub getAppSkin() { return {}; }
};
