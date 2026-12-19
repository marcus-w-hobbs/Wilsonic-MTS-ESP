// TritriadicTuning tests.
//
// Compiles the real Source/TritriadicTuning.cpp against the stub JUCE
// headers.

#include <cstdio>
#include <cstdlib>
#include <sstream>
#include <string>

#include "../Source/TritriadicTuning.h"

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

void testScalaCommentsDominantLineEnds()
{
    // issue #134: the Dominant header line had no newline, so the first
    // term's comment ran onto the same line
    TritriadicTuning tt;
    auto const comments = tt.scalaComments().toStdString();
    std::istringstream lines(comments);
    std::string line;
    bool foundDominant = false;
    while (std::getline(lines, line))
    {
        if (line.rfind("! Dominant: ", 0) == 0)
        {
            foundDominant = true;
            // the line holds the Dominant value and nothing after it
            CHECK(line.find("!", 1) == std::string::npos);
        }
    }
    CHECK(foundDominant);
}
} // namespace

int main()
{
    testScalaCommentsDominantLineEnds();

    std::printf("test_tritriadic: %d checks, %d failures\n", checks, failures);
    return failures == 0 ? EXIT_SUCCESS : EXIT_FAILURE;
}
