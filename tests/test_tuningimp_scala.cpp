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

    std::printf("test_tuningimp_scala: %d checks, %d failures\n", checks, failures);
    return failures == 0 ? 0 : 1;
}
