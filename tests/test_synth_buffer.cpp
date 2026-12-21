// Regression test for audio input passing through the synth. The synth
// path of WilsonicProcessor::processBlock has a stereo input bus, and it
// used to clear only the output channels that had no matching input, so
// the microphone in the standalone app reached the output and fed back.
// clearBufferForSynth (Source/SynthBufferPrep.h) must leave every sample
// of every channel at zero before the synth renders on top.
//
// This tests the helper. That processBlock calls it is checked by reading
// the source, because WilsonicProcessor does not build against the stubs.

#include <cstdio>
#include <vector>

#include "../Source/SynthBufferPrep.h"

namespace
{
int checks = 0;
int failures = 0;

#define CHECK(cond)                                                        \
    do {                                                                   \
        ++checks;                                                          \
        if (!(cond)) {                                                     \
            ++failures;                                                    \
            std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);    \
        }                                                                  \
    } while (0)

// The parts of juce::AudioBuffer<float> the helper uses.
class FakeAudioBuffer
{
public:
    FakeAudioBuffer(int numChannels, int numSamples)
    : _numSamples(numSamples)
    , _data(static_cast<size_t>(numChannels),
            std::vector<float>(static_cast<size_t>(numSamples), 0.0f))
    {
    }

    int getNumChannels() const { return static_cast<int>(_data.size()); }
    int getNumSamples() const { return _numSamples; }

    void clear(int channel, int startSample, int numSamples)
    {
        auto& ch = _data.at(static_cast<size_t>(channel));
        for (int i = startSample; i < startSample + numSamples; ++i) {
            ch.at(static_cast<size_t>(i)) = 0.0f;
        }
    }

    float getSample(int channel, int sample) const
    {
        return _data.at(static_cast<size_t>(channel)).at(static_cast<size_t>(sample));
    }

    void fill(float value)
    {
        for (auto& ch : _data) {
            for (auto& s : ch) {
                s = value;
            }
        }
    }

private:
    int _numSamples;
    std::vector<std::vector<float>> _data;
};

bool allZero(FakeAudioBuffer const& b)
{
    for (int ch = 0; ch < b.getNumChannels(); ++ch) {
        for (int i = 0; i < b.getNumSamples(); ++i) {
            if (b.getSample(ch, i) != 0.0f) {
                return false;
            }
        }
    }
    return true;
}

// Stereo in / stereo out, the bus layout of the synth build: the input
// (0.5f everywhere) must not survive.
void testStereoInputIsCleared()
{
    FakeAudioBuffer b(2, 512);
    b.fill(0.5f);
    clearBufferForSynth(b);
    CHECK(allZero(b));
}

void testEveryChannelCountIsCleared()
{
    for (int channels = 1; channels <= 8; ++channels) {
        FakeAudioBuffer b(channels, 64);
        b.fill(0.5f);
        clearBufferForSynth(b);
        CHECK(allZero(b));
    }
}

void testEmptyBuffers()
{
    FakeAudioBuffer noChannels(0, 128);
    clearBufferForSynth(noChannels);
    CHECK(noChannels.getNumChannels() == 0);

    FakeAudioBuffer noSamples(2, 0);
    clearBufferForSynth(noSamples);
    CHECK(noSamples.getNumSamples() == 0);

    FakeAudioBuffer nothing(0, 0);
    clearBufferForSynth(nothing);
    CHECK(nothing.getNumChannels() == 0);
}
}

int main()
{
    testStereoInputIsCleared();
    testEveryChannelCountIsCleared();
    testEmptyBuffers();

    std::printf("test_synth_buffer: %d checks, %d failures\n", checks, failures);
    return failures == 0 ? 0 : 1;
}
