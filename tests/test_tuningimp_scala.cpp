// Regression tests for TuningImp and ScalaTuningImp basics, from the
// automated bug hunt of the Tuning and Microtone base classes. Each test
// runs the REAL Source code and failed before its fix.

#include <cmath>
#include <cstdio>
#include <memory>
#include <stdexcept>
#include <string>

#include "../Source/Microtone.h"
#include "../Source/MicrotoneArray.h"
#include "../Source/ScalaTuningImp.h"
#include "../Source/TuningImp.h"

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

bool near(double a, double b, double eps = 1e-5)
{
    return std::fabs(a - b) < eps;
}

// #111: the default TuningImp is 12ET, so degree i is 2^(i/12).
void testTuningImpDefaultIs12ET()
{
    TuningImp t;
    auto pa = t.getProcessedArray();
    CHECK(pa.count() == 12UL);
    for (unsigned long i = 0; i < pa.count(); i++) {
        auto const expected = std::exp2(static_cast<double>(i) / 12.0);
        CHECK(near(pa.microtoneAtIndex(i)->getFrequencyValue(), expected));
    }
}

// #113: tuningAsScala must fill in the kbm and scl it returns, and the kbm
// reference frequency must be the frequency the tuning table gives middle C.
void testTuningImpTuningAsScalaIsFilledIn()
{
    TuningImp t;
    auto sf = t.tuningAsScala();
    auto const mc = t.getNoteNumberMiddleC();
    CHECK(sf.kbm.map_size == 12);
    CHECK(sf.kbm.mapping.size() == 12UL);
    CHECK(sf.kbm.octave_degree == 12);
    CHECK(sf.kbm.reference_note == static_cast<int>(mc));
    CHECK(near(sf.kbm.reference_frequency, t.getTuningTableFrequency(mc), 1e-3));
    // implicit 1/1, 11 degrees, repeating interval
    CHECK(sf.scl.get_scale_length() == 13UL);
    CHECK(!sf.scl.get_description().empty());
}

// #113 (octave factor): with middle C moved up an octave the tuning table
// doubles every frequency, and the kbm reference must follow it.
void testTuningImpTuningAsScalaReferenceHasOctaveFactor()
{
    TuningImp t;
    t.setOctaveMiddleC(1);
    auto sf = t.tuningAsScala();
    auto const mc = t.getNoteNumberMiddleC();
    CHECK(near(sf.kbm.reference_frequency, t.getTuningTableFrequency(mc), 1e-3));
}

// #132: an empty tuning must export an empty ScalaFile, not index [0].
// Before the fix this aborted on jassert (or threw out_of_range with NDEBUG).
void testTuningImpTuningAsScalaEmptyArray()
{
    TuningImp t;
    t.setMicrotoneArray(MicrotoneArray());
    CHECK(t.getProcessedArrayCount() == 0UL);
    bool threw = false;
    ScalaFile sf;
    try {
        sf = t.tuningAsScala();
    } catch (const std::exception&) {
        threw = true;
    }
    CHECK(!threw);
    CHECK(sf.kbm.mapping.empty());
}

// #133: scalaComments puts each degree on its own "! " line.
void testTuningImpScalaCommentsOneLinePerDegree()
{
    TuningImp t;
    auto const c = t.scalaComments().toStdString();
    // "!\n" header + 12 degree lines + credit line
    size_t lines = 0;
    for (auto ch : c) {
        if (ch == '\n') {
            lines++;
        }
    }
    CHECK(lines == 14UL);
    CHECK(c.find("\n! 1: ") != std::string::npos);
    CHECK(c.find("\n! 11: ") != std::string::npos);
}

// #112: the default ScalaTuningImp is 12ET, so degree i is 2^(i/12).
void testScalaTuningImpDefaultIs12ET()
{
    ScalaTuningImp t;
    auto pa = t.getProcessedArray();
    CHECK(pa.count() == 12UL);
    for (unsigned long i = 0; i < pa.count(); i++) {
        auto const expected = std::exp2(static_cast<double>(i) / 12.0);
        CHECK(near(pa.microtoneAtIndex(i)->getFrequencyValue(), expected));
    }
}

// #124: defaultScalaName reports the Scala file name the tuning was given.
void testScalaTuningImpDefaultScalaName()
{
    ScalaTuningImp t;
    t.setScalaFilename("hexany.scl");
    CHECK(t.defaultScalaName().toStdString() == "hexany.scl");
}

// #126: the copy constructor keeps the NPO override, the Scala content,
// file name and ScalaFile, and the post-process block.
void testScalaTuningImpCopyConstructor()
{
    auto st = ScalaTuningImp::createScalaTuningFromSclString(
        String("! test.scl\n!\nfive\n 5\n!\n 9/8\n 5/4\n 3/2\n 5/3\n 2/1\n"));
    CHECK(st != nullptr);
    if (st == nullptr) {
        return;
    }
    st->setCanNPOOverride(true);
    st->setNPOOverrideEnable(true);
    st->setNPOOverride(7);
    int postProcessCalls = 0;
    st->setPostProcessPreTuningUpdate([&postProcessCalls]() { postProcessCalls++; });
    CHECK(st->getProcessedArrayNPOCount() == 7UL);

    postProcessCalls = 0;
    ScalaTuningImp copy(*st);
    CHECK(copy.getCanNPOOverride());
    CHECK(copy.getProcessedArrayNPOCount() == 7UL);
    CHECK(copy.getScalaContent() == st->getScalaContent());
    CHECK(!copy.getScalaContent().empty());
    CHECK(copy.getScalaFileName() == st->getScalaFileName());
    // scalaComments() is not compared: ScalaFileScl's own copy constructor
    // drops desc, file_name and scala_content (a separate bug).
    CHECK(copy.tuningAsScala().scl.get_scale_length() == st->tuningAsScala().scl.get_scale_length());
    CHECK(postProcessCalls == 1); // copy's _update ran the copied block
}

// #127: getNPOOverrideMin is the fixed minimum, not the current override.
void testNPOOverrideMin()
{
    TuningImp t;
    t.setNPOOverride(7);
    CHECK(t.getNPOOverrideMin() == Tuning::npoOverrideMin);
    CHECK(t.getNPOOverrideMax() == Tuning::npoOverrideMax);

    ScalaTuningImp s;
    s.setNPOOverride(7);
    CHECK(s.getNPOOverrideMin() == Tuning::npoOverrideMin);
    CHECK(s.getNPOOverrideMax() == Tuning::npoOverrideMax);
}

// #120 helpers: build a tuning from .scl text and read its tuning table.
std::shared_ptr<ScalaTuningImp> fromScl(const char* scl)
{
    return ScalaTuningImp::createScalaTuningFromSclString(String(scl));
}

bool tableIsStrictlyAscending(ScalaTuningImp& t)
{
    for (unsigned long i = 1; i < WilsonicProcessorConstants::numMidiNotes; i++) {
        if (!(t.getTuningTableFrequency(i) > t.getTuningTableFrequency(i - 1))) {
            return false;
        }
    }
    return true;
}

// #120: a Bohlen-Pierce file (period 3/1) repeats at 3/1. Before the fix the
// table repeated at 2/1, so it stepped down at every repeat and getOctave()
// was 2.
void testScalaTuningImpHonoursTritavePeriod()
{
    auto st = fromScl("! bp.scl\n!\nBohlen-Pierce\n 13\n!\n 27/25\n 25/21\n 9/7\n 7/5\n 75/49\n"
                      " 5/3\n 9/5\n 49/25\n 15/7\n 7/3\n 63/25\n 25/9\n 3/1\n");
    CHECK(st != nullptr);
    if (st == nullptr) {
        return;
    }
    CHECK(st->getProcessedArrayCount() == 13UL);
    CHECK(near(st->getRepeatingInterval(), 3.0));
    CHECK(near(st->getOctave(), 3.0));
    CHECK(tableIsStrictlyAscending(*st));
    auto const mc = st->getNoteNumberMiddleC();
    auto const fmc = static_cast<double>(st->getTuningTableFrequency(mc));
    CHECK(near(st->getTuningTableFrequency(mc + 13) / fmc, 3.0, 1e-4));
    CHECK(near(st->getTuningTableFrequency(mc - 13) / fmc, 1.0 / 3.0, 1e-4));
    CHECK(near(st->getTuningTableFrequency(mc + 1) / fmc, 27.0 / 25.0, 1e-4));
}

// #120: a stretched octave (1203 cents) repeats at that ratio, not at 2/1.
void testScalaTuningImpHonoursStretchedOctave()
{
    auto st = fromScl("! stretch.scl\n!\nstretched 5\n 5\n!\n 240.6\n 481.2\n 721.8\n 962.4\n 1203.0\n");
    CHECK(st != nullptr);
    if (st == nullptr) {
        return;
    }
    auto const period = std::exp2(1203.0 / 1200.0);
    CHECK(near(st->getOctave(), period, 1e-5));
    CHECK(tableIsStrictlyAscending(*st));
    auto const mc = st->getNoteNumberMiddleC();
    auto const fmc = static_cast<double>(st->getTuningTableFrequency(mc));
    CHECK(near(st->getTuningTableFrequency(mc + 5) / fmc, period, 1e-4));
    CHECK(near(st->getTuningTableFrequency(mc + 10) / fmc, period * period, 1e-4));
}

// #120: a plain 2/1 file is unchanged. The table must equal the 2/1 table
// computed independently: degree ratio * 2^register * middle-C frequency.
void testScalaTuningImpOctaveFileUnchanged()
{
    auto st = fromScl("! test.scl\n!\nfive\n 5\n!\n 9/8\n 5/4\n 3/2\n 5/3\n 2/1\n");
    CHECK(st != nullptr);
    if (st == nullptr) {
        return;
    }
    CHECK(st->getOctave() == 2.f);
    double const degrees[] = { 1.0, 9.0 / 8.0, 5.0 / 4.0, 3.0 / 2.0, 5.0 / 3.0 };
    auto const mc = static_cast<int>(st->getNoteNumberMiddleC());
    auto const fmc = static_cast<double>(st->getFrequencyMiddleC());
    bool allMatch = true;
    for (int i = 0; i < static_cast<int>(WilsonicProcessorConstants::numMidiNotes); i++) {
        auto const d = i - mc;
        auto const reg = (d >= 0) ? d / 5 : -((-d + 4) / 5);
        auto const deg = d - reg * 5;
        auto const expected = degrees[deg] * std::pow(2.0, reg) * fmc;
        auto const got = static_cast<double>(st->getTuningTableFrequency(static_cast<unsigned long>(i)));
        if (std::fabs(got / expected - 1.0) > 1e-5) {
            allMatch = false;
            std::printf("  key %d: got %f expected %f\n", i, got, expected);
        }
    }
    CHECK(allMatch);
}

// #120 guard: a period of exactly 1, or one above the maximum period, cannot
// be the table's period, so getOctave() stays at its default of 2.
void testScalaTuningImpUnusablePeriodKeepsDefault()
{
    auto unity = fromScl("! unity.scl\n!\nperiod one\n 3\n!\n 5/4\n 3/2\n 1/1\n");
    CHECK(unity != nullptr);
    if (unity != nullptr) {
        CHECK(near(unity->getRepeatingInterval(), 1.0));
        CHECK(unity->getOctave() == 2.f);
    }
    auto huge = fromScl("! huge.scl\n!\nperiod 25\n 3\n!\n 5/1\n 9/1\n 25/1\n");
    CHECK(huge != nullptr);
    if (huge != nullptr) {
        CHECK(near(huge->getRepeatingInterval(), 25.0));
        CHECK(huge->getOctave() == 2.f);
    }
}

} // namespace

int main()
{
    testTuningImpDefaultIs12ET();
    testTuningImpTuningAsScalaIsFilledIn();
    testTuningImpTuningAsScalaReferenceHasOctaveFactor();
    testTuningImpTuningAsScalaEmptyArray();
    testTuningImpScalaCommentsOneLinePerDegree();
    testScalaTuningImpDefaultIs12ET();
    testScalaTuningImpDefaultScalaName();
    testScalaTuningImpCopyConstructor();
    testNPOOverrideMin();
    testScalaTuningImpHonoursTritavePeriod();
    testScalaTuningImpHonoursStretchedOctave();
    testScalaTuningImpOctaveFileUnchanged();
    testScalaTuningImpUnusablePeriodKeepsDefault();

    std::printf("test_tuningimp_scala: %d checks, %d failures\n", checks, failures);
    return failures == 0 ? 0 : 1;
}
