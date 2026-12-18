// Regression tests for Microtone and MicrotoneArray bugs found by the
// 2026-12 bug hunt (GitHub issues #114, #115, #128, #138). Each test runs
// the plugin's REAL Source code against the stub JUCE headers.

#include <cmath>
#include <cstdio>
#include <memory>
#include <string>
#include <vector>

#include "../Source/Microtone.h"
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

bool near(float a, float b)
{
    return std::fabs(a - b) < 1e-5f;
}

// #138: the 4-argument rational constructor was declared but never
// defined, so any caller failed to link.
void testFourArgRationalConstructor()
{
    Microtone m(3, 2, "fifth", Microtone::Space::Linear);
    CHECK(m.isRational());
    CHECK(m.getNumerator() == 3UL);
    CHECK(m.getDenominator() == 2UL);
    CHECK(m.getShortDescriptionText() == "fifth");
    CHECK(near(m.getFrequencyValue(), 1.5f));
    m.octaveReduce();
    CHECK(near(m.getFrequencyValue(), 1.5f)); // default period is the octave
}

// #114: octaveReduce on a rational in LogPeriod space computed the reduced
// value in a local and never wrote it back.
void testRationalLogPeriodOctaveReduce()
{
    Microtone m(3, 2, "", Microtone::Space::LogPeriod, 2.f);
    m.octaveReduce();
    CHECK(m.isRational());
    CHECK(m.getNumerator() == 1UL);
    CHECK(m.getDenominator() == 2UL);
    CHECK(near(m.getPitchValue01(), 0.5f));

    Microtone whole(2, 1, "", Microtone::Space::LogPeriod, 2.f);
    whole.octaveReduce();
    CHECK(near(whole.getPitchValue01(), 0.f));

    Microtone inRange(1, 3, "", Microtone::Space::LogPeriod, 2.f);
    inRange.octaveReduce();
    CHECK(near(inRange.getPitchValue01(), 1.f / 3.f));
}

// #115: on the float fallback path the left operand was read from
// _microtoneNumber, which is 1.0 for a rational and a log value for a
// LogPeriod float, instead of its frequency value.
void testMixedOperandArithmetic()
{
    auto fifth = std::make_shared<Microtone>(3, 2);
    auto two = std::make_shared<Microtone>(2.f);
    CHECK(near(fifth->multiply(two)->getFrequencyValue(), 3.f));
    CHECK(near(fifth->divide(two)->getFrequencyValue(), 0.75f));
    CHECK(near(fifth->add(two)->getFrequencyValue(), 3.5f));
    auto half = std::make_shared<Microtone>(0.5f);
    CHECK(near(fifth->subtract(half)->getFrequencyValue(), 1.f));

    // LogPeriod float: pitch 0.5 of an octave is sqrt(2) in frequency
    auto tritone = std::make_shared<Microtone>(0.5f, "", Microtone::Space::LogPeriod, 2.f);
    CHECK(near(tritone->multiply(two)->getFrequencyValue(), 2.f * std::sqrt(2.f)));

    // the both-rational path is unchanged
    auto fourth = std::make_shared<Microtone>(4, 3);
    auto product = fifth->multiply(fourth);
    CHECK(product->isRational());
    CHECK(near(product->getFrequencyValue(), 2.f));
}

// #128: microtoneArrayFromArray is documented as a deep copy but stored
// the caller's pointers, so edits through one showed up in the other.
void testMicrotoneArrayFromArrayIsDeepCopy()
{
    auto tone = std::make_shared<Microtone>(1.5f);
    std::vector<Microtone_p> input { tone };
    auto copy = MicrotoneArray::microtoneArrayFromArray(input);
    CHECK(copy.count() == 1UL);
    CHECK(copy.microtoneAtIndex(0) != tone);
    tone->setFrequencyValue(1.25f);
    CHECK(near(copy.microtoneAtIndex(0)->getFrequencyValue(), 1.5f));
}
} // namespace

int main()
{
    testFourArgRationalConstructor();
    testRationalLogPeriodOctaveReduce();
    testMixedOperandArithmetic();
    testMicrotoneArrayFromArrayIsDeepCopy();

    std::printf("test_microtone: %d checks, %d failures\n", checks, failures);
    return failures == 0 ? 0 : 1;
}
