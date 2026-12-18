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
} // namespace

int main()
{
    testFourArgRationalConstructor();

    std::printf("test_microtone: %d checks, %d failures\n", checks, failures);
    return failures == 0 ? 0 : 1;
}
