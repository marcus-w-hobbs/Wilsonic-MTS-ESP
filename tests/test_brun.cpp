// Regression tests for the Brun (MOS) design, running the plugin's REAL
// Brun.cpp / Brun+Tuning.cpp / Brun+Gral.cpp against the stub JUCE headers.
// Each test pins one bug-hunt issue (#116, #121, #122, #129).

#include <cmath>
#include <cstdio>
#include <string>

#include "../Source/Brun.h"
#include "../Source/MicrotoneArray.h"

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

#define CHECK_EQ_UL(a, b)                                                  \
    do {                                                                   \
        ++checks;                                                          \
        auto va = static_cast<unsigned long>(a);                           \
        auto vb = static_cast<unsigned long>(b);                           \
        if (va != vb) {                                                    \
            ++failures;                                                    \
            std::printf("FAIL %s:%d: %s == %s (%lu != %lu)\n", __FILE__,   \
                        __LINE__, #a, #b, va, vb);                         \
        }                                                                  \
    } while (0)

#define CHECK_NEAR(a, b, eps)                                              \
    do {                                                                   \
        ++checks;                                                          \
        auto va = static_cast<double>(a);                                  \
        auto vb = static_cast<double>(b);                                  \
        if (std::fabs(va - vb) > (eps)) {                                  \
            ++failures;                                                    \
            std::printf("FAIL %s:%d: %s ~= %s (%f != %f)\n", __FILE__,     \
                        __LINE__, #a, #b, va, vb);                         \
        }                                                                  \
    } while (0)

const float fifth = 0.5849625f; // log2(3/2)

// #116: auto murchana must report the value used for the current level's
// scale (12 notes -> 6), not the one computed for the max-level array.
void testAutoMurchanaReadout()
{
    Brun b;
    b.setGenerator(fifth);
    b.setLevel(5UL);
    CHECK_EQ_UL(b.getProcessedArrayCount(), 12UL);
    b.setAutoMurchana(true);
    CHECK_EQ_UL(b.getMurchana(), 6UL);
    CHECK(b.getTuningDescription().find("Murchana = 6 ") != std::string::npos);
    CHECK_EQ_UL(b.getProcessedArrayCount(), 12UL);
}

// #121: generator in cents is g * 1200 * log2(period).
void testGeneratorCents()
{
    // period 2: unchanged behaviour
    {
        Brun b;
        b.setGenerator(fifth);
        CHECK_NEAR(b.getGeneratorWithCents(), 701.955, 0.01);
        CHECK_NEAR(b.getGeneratorGivenCents(701.955f), fifth, 1e-5);
    }
    // period 3 (tritave): g = 0.5 is half the tritave, 950.978 cents
    {
        Brun b(Brun::absoluteMaxLevel, Brun::defaultLevel, 0.5f, 3.f);
        CHECK_NEAR(b.getOctave(), 3.0, 1e-6);
        CHECK_NEAR(b.getGeneratorWithCents(), 950.978, 0.01);
        CHECK_NEAR(b.getGeneratorGivenCents(950.978f), 0.5, 1e-5);
        b.setGeneratorWithCents(475.489f);
        CHECK_NEAR(b.getGenerator(), 0.25, 1e-5);
        // the full tritave (1901.955 cents) is the upper clamp
        CHECK_NEAR(b.getGeneratorGivenCents(5000.f), 1.0, 1e-6);
    }
    // period 1 (the minimum): the period spans 0 cents, so there is no
    // generator to derive from cents; the current one comes back, not NaN
    {
        Brun b(Brun::absoluteMaxLevel, Brun::defaultLevel, 0.5f, 1.f);
        CHECK_NEAR(b.getOctave(), 1.0, 1e-6);
        CHECK_NEAR(b.getGeneratorGivenCents(100.f), 0.5, 1e-6);
        CHECK_NEAR(b.getGeneratorWithCents(), 0.0, 1e-6);
    }
}

// #122: changing the max level must not reset the Gral level from the
// scale level.
void testSetMaxLevelKeepsGralLevel()
{
    Brun b;
    b.setGenerator(fifth);
    b.setLevel(5UL);
    b.setLevelGral(2UL);
    CHECK_EQ_UL(b.getLevelGral(), 2UL);
    b.setMaxLevel(7UL);
    CHECK_EQ_UL(b.getLevel(), 5UL);
    CHECK_EQ_UL(b.getLevelGral(), 2UL);
    // lowering the max level below the gral level still clamps it
    b.setMaxLevel(1UL);
    CHECK_EQ_UL(b.getLevel(), 1UL);
    CHECK_EQ_UL(b.getLevelGral(), 1UL);
}

bool sameArray(MicrotoneArray a, MicrotoneArray b)
{
    if (a.count() != b.count())
        return false;
    for (unsigned long i = 0; i < a.count(); ++i) {
        if (std::fabs(a.microtoneAtIndex(i)->getFrequencyValue() -
                      b.microtoneAtIndex(i)->getFrequencyValue()) > 1e-6f)
            return false;
    }
    return true;
}

// #129: the harmonic-limit caches must follow the period argument.
void testHarmonicLimitCachesFollowPeriod()
{
    auto const expect2 = MicrotoneArray::microtoneArrayHarmonicLimit(12, 2.f);
    auto const expect3 = MicrotoneArray::microtoneArrayHarmonicLimit(12, 3.f);
    CHECK(!sameArray(expect2, expect3));

    CHECK(sameArray(Brun::getHarmonicLimitCartesian(2.f), expect2));
    CHECK(sameArray(Brun::getHarmonicLimitCartesian(3.f), expect3));
    CHECK(sameArray(Brun::getHarmonicLimitCartesian(2.f), expect2));

    CHECK(sameArray(Brun::getHarmonicLimitHorogram(2.f), expect2));
    CHECK(sameArray(Brun::getHarmonicLimitHorogram(3.f), expect3));
    CHECK(sameArray(Brun::getHarmonicLimitHorogram(2.f), expect2));

    CHECK(sameArray(Brun::getHarmonicLimitHorogramInverse(2.f), expect2));
    CHECK(sameArray(Brun::getHarmonicLimitHorogramInverse(3.f), expect3));
    CHECK(sameArray(Brun::getHarmonicLimitHorogramInverse(2.f), expect2));
}

} // namespace

int main()
{
    testAutoMurchanaReadout();
    testGeneratorCents();
    testSetMaxLevelKeepsGralLevel();
    testHarmonicLimitCachesFollowPeriod();

    std::printf("test_brun: %d checks, %d failures\n", checks, failures);
    return failures == 0 ? 0 : 1;
}
