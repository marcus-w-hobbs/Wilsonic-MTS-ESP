/*
  ==============================================================================

    SynthBufferPrep.h
    Created: 21 Dec 2026

  ==============================================================================
*/

#pragma once

// A synth's output must hold only what the synth draws. Wilsonic's synth build
// declares a stereo input bus as well as a stereo output bus, so the buffer
// handed to processBlock arrives holding the audio input (the microphone, in
// the standalone app). Clearing only the output channels that have no matching
// input clears nothing for stereo in / stereo out, and the input then passes
// straight through to the output and feeds back. So clear every channel before
// the synth renders on top. The input bus itself stays, because removing it
// would change the plugin's I/O configuration in hosts and saved sessions.
//
// Header-only and templated on the buffer type, so tests/test_synth_buffer.cpp
// can check it without the JUCE framework.
template <typename SampleBuffer>
inline void clearBufferForSynth(SampleBuffer& buffer)
{
    for (int channel = 0; channel < buffer.getNumChannels(); ++channel) {
        buffer.clear(channel, 0, buffer.getNumSamples());
    }
}
