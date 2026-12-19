// Recurrence Relation tests.
//
// The harmonic sum ab/(a+b) shrinks every term, so a sequence that needs
// more than about 50 terms (a large Offset or Number of Terms) reaches 0.
// In v0.44.0 that 0 passed the divergence check and Microtone::octaveReduce
// doubled it forever, which froze auval at "Recurrence Relation|Sum Type"
// and would freeze a DAW the same way.
//
// Built with -DNDEBUG so jassert is compiled out, as in the shipped plugin:
// with asserts on, the same bug aborts in the Microtone constructor and
// never shows the hang. Each case runs under alarm(), so a hang fails the
// test and does not stall CI.

#include <cmath>
#include <csignal>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <unistd.h>

#include "../Source/Microtone.h"
#include "../Source/RecurrenceRelation.h"

namespace
{
int checks = 0;
int failures = 0;
char const* currentCase = "none";

#define CHECK(cond)                                                        \
    do {                                                                   \
        ++checks;                                                          \
        if (!(cond)) {                                                     \
            ++failures;                                                    \
            std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);    \
        }                                                                  \
    } while (0)

int constexpr hangSeconds = 5;

void onAlarm(int)
{
    std::printf("FAIL: hung for %d s in %s\n", hangSeconds, currentCase);
    std::fflush(stdout);
    _exit(1);
}

void beginCase(char const* name)
{
    currentCase = name;
    alarm(hangSeconds);
}

bool allNotesInOctave(RecurrenceRelation& rr)
{
    auto ma = rr.getMicrotoneArray();
    for (unsigned long i = 0; i < ma.count(); i++)
    {
        auto const f = ma.microtoneAtIndex(i)->getFrequencyValue();
        if (!(f >= 1.f && f < 2.f))
        {
            return false;
        }
    }
    return true;
}

// The model registers a divergence callback; mirror that here.
struct Harness
{
    RecurrenceRelation rr;
    int divergences = 0;
    Harness() { rr.setOnDivergence([this]() { divergences++; }); }
};

void testDefaultsStillBuildScales()
{
    beginCase("defaults, arithmetic and harmonic");
    Harness h;
    CHECK(h.rr.getMicrotoneArray().count() == 7);
    CHECK(allNotesInOctave(h.rr));

    h.rr.setSumTypeByIndex(1); // Harmonic
    CHECK(h.rr.getMicrotoneArray().count() == 7);
    CHECK(allNotesInOctave(h.rr));
    CHECK(h.divergences == 0);
}

void testHarmonicWithManyTermsDivergesInsteadOfHanging()
{
    beginCase("harmonic, 128 terms");
    Harness h;
    h.rr.setNumberOfTerms(128);
    h.rr.setSumTypeByIndex(1);
    CHECK(h.divergences >= 1);
}

void testHarmonicWithLargeOffsetDivergesInsteadOfHanging()
{
    // auval sets Offset to its maximum just before it tests Sum Type
    beginCase("harmonic, offset 127");
    Harness h;
    h.rr.setOffset(127);
    h.rr.setSumTypeByIndex(1);
    CHECK(h.divergences >= 1);
}

void testHarmonicExtremesOfEveryOtherSetting()
{
    beginCase("harmonic, coefficient and seed-space extremes");
    for (unsigned long coefficient : {0ul, 3ul, 6ul}) // 1/8, 1, 8
    {
        for (unsigned long seedSpace : {0ul, 1ul}) // Frequency, Period
        {
            // Harmonic goes first so every update on the way stops as soon
            // as it diverges. In Arithmetic, a 1/8 coefficient can grow too
            // slowly to diverge, and each update then runs all 500
            // iterations, which is slow on the CI runner without being a hang.
            Harness h;
            h.rr.setSumTypeByIndex(1);
            h.rr.setSeedSpaceByIndex(seedSpace);
            for (unsigned long k = 1; k <= 9; k++)
            {
                h.rr.setCoefficientByIndex(coefficient, k);
            }
            h.divergences = 0;
            h.rr.setNumberOfTerms(128);
            h.rr.setOffset(127);
            CHECK(h.divergences >= 1);
        }
    }
}

void testRecoversAfterDivergence()
{
    beginCase("back to a scale after diverging");
    Harness h;
    h.rr.setNumberOfTerms(128);
    h.rr.setSumTypeByIndex(1);
    h.rr.setNumberOfTerms(7);
    CHECK(h.rr.getMicrotoneArray().count() == 7);
    CHECK(allNotesInOctave(h.rr));
}

void testOctaveReduceOfZeroTerminates()
{
    // a last line of defence: no input may spin octaveReduce forever
    beginCase("Microtone::octaveReduce(0)");
    Microtone zero(0.f);
    zero.octaveReduce(2.f);
    auto const f = zero.getFrequencyValue();
    CHECK(std::isfinite(f));
    CHECK(f >= 1.f && f < 2.f);
}

void testSetSeedsWritesTheSeeds()
{
    // issue #119: setSeeds wrote to the output scale, so the seeds never
    // changed and the recurrence ignored them
    beginCase("setSeeds stores all nine seeds");
    Harness h;
    h.rr.setSeeds(2, 3, 5, 7, 11, 13, 17, 19, 23);
    float const expected[9] = {2, 3, 5, 7, 11, 13, 17, 19, 23};
    for (unsigned long k = 1; k <= 9; k++)
    {
        CHECK(h.rr.getSeed(k) == expected[k - 1]);
    }
}

float loggedRatio(RecurrenceRelation& rr)
{
    auto const log = rr.getLog();
    auto const key = std::string("Ratio = ");
    auto const pos = log.find(key);
    if (pos == std::string::npos)
    {
        return -1.f;
    }
    return std::strtof(log.c_str() + pos + key.size(), nullptr);
}

void testLoggedRatioIsPhiInBothSumTypes()
{
    // issue #137: in Harmonic mode the terms shrink, so after sorting the
    // two largest are the two seeds (1 and 1) and the log reported 1.0
    beginCase("logged convergence ratio");
    Harness h;
    auto const phi = 1.618034f;
    CHECK(std::fabs(loggedRatio(h.rr) - phi) < 0.01f);
    h.rr.setSumTypeByIndex(1); // Harmonic
    CHECK(std::fabs(loggedRatio(h.rr) - phi) < 0.01f);
}
} // namespace

int main()
{
    std::signal(SIGALRM, onAlarm);
    testDefaultsStillBuildScales();
    testHarmonicWithManyTermsDivergesInsteadOfHanging();
    testHarmonicWithLargeOffsetDivergesInsteadOfHanging();
    testHarmonicExtremesOfEveryOtherSetting();
    testRecoversAfterDivergence();
    testOctaveReduceOfZeroTerminates();
    testSetSeedsWritesTheSeeds();
    testLoggedRatioIsPhiInBothSumTypes();
    alarm(0);

    std::printf("test_recurrence: %d checks, %d failures\n", checks, failures);
    return failures == 0 ? EXIT_SUCCESS : EXIT_FAILURE;
}
