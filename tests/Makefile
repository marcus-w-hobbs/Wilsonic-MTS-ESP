# Standalone unit tests: compile REAL Source/*.cpp files against the stub
# JuceHeader.h (no JUCE framework needed). Run by CI (.github/workflows/
# plugin.yml) and locally via `make -C tests run`.
#
# Some Source files quote-include "WilsonicAppSkin.h" (JUCE-heavy). Quoted
# includes search the includer's directory first, so those files are copied
# verbatim into build/ where the stub WilsonicAppSkin.h (-I.) wins instead.
# The `cmp` proves each copy is byte-identical to the repo source.

CXX = g++
SRC = ../Source
CXXFLAGS = -std=c++17 -I. -I$(SRC) -DJucePlugin_IsSynth=1 -Wall -Wextra
TARGETS = test_wilsonicmath test_tuning test_outofband test_ascl test_recurrence test_partch test_tritriadic test_brun test_microtone test_tuningimp_scala
RESEARCH_CLI = research_cli
# On its own line so that other branches appending to TARGETS do not conflict.
TARGETS += test_harmonic_template
TARGETS += test_synth_buffer

CORE_SRCS = \
	paint_stubs.cpp \
	build/Microtone_verbatim.cpp \
	build/BrunTuning_verbatim.cpp \
	build/BrunGral_verbatim.cpp \
	build/ScalaTuningImp_verbatim.cpp \
	$(SRC)/Fraction.cpp \
	$(SRC)/WilsonicMath.cpp \
	$(SRC)/MicrotoneArray.cpp \
	$(SRC)/TuningImp.cpp \
	$(SRC)/AbletonAscl.cpp \
	$(SRC)/TuningTableImp.cpp \
	$(SRC)/PythagoreanMeans.cpp \
	$(SRC)/BrunMicrotone.cpp \
	$(SRC)/Brun.cpp \
	$(SRC)/ScalaFile.cpp \
	$(SRC)/ScalaFileScl.cpp \
	$(SRC)/ScalaFileKbm.cpp \
	$(SRC)/ScalaFileDegree.cpp

all: $(TARGETS)

test_wilsonicmath: test_wilsonicmath.cpp $(SRC)/WilsonicMath.cpp
	$(CXX) $(CXXFLAGS) $^ -o $@

# Harmonic-template keyboard search (JUCE-free Source/HarmonicTemplate.cpp),
# checked against the research receipts of KBD-009. -O2 because it lists
# about 63,000 keyboards across ten scales.
test_harmonic_template: test_harmonic_template.cpp $(SRC)/HarmonicTemplate.cpp
	$(CXX) $(CXXFLAGS) -O2 $^ -o $@

# The synth must not pass its audio input through (mic feedback in the
# standalone app): clearBufferForSynth in the header-only Source/SynthBufferPrep.h.
test_synth_buffer: test_synth_buffer.cpp $(SRC)/SynthBufferPrep.h
	$(CXX) $(CXXFLAGS) test_synth_buffer.cpp -o $@

build/Microtone_verbatim.cpp: $(SRC)/Microtone.cpp
	mkdir -p build
	cp $< $@
	cmp $< $@

build/BrunTuning_verbatim.cpp: $(SRC)/Brun+Tuning.cpp
	mkdir -p build
	cp $< $@
	cmp $< $@

build/BrunGral_verbatim.cpp: $(SRC)/Brun+Gral.cpp
	mkdir -p build
	cp $< $@
	cmp $< $@

# ScalaTuningImp.cpp quote-includes "WilsonicProcessor.h" for its fallback
# paint(); the verbatim copy picks up the stub in this directory instead.
build/ScalaTuningImp_verbatim.cpp: $(SRC)/ScalaTuningImp.cpp
	mkdir -p build
	cp $< $@
	cmp $< $@

test_tuning: test_tuning.cpp $(CORE_SRCS)
	$(CXX) $(CXXFLAGS) $^ -o $@

# Brun (MOS) regressions: bug-hunt issues #116, #121, #122, #129.
test_brun: test_brun.cpp $(CORE_SRCS)
# Microtone / MicrotoneArray regression tests (bug hunt issues #114,
# #115, #128, #138).
test_microtone: test_microtone.cpp $(CORE_SRCS)
	$(CXX) $(CXXFLAGS) $^ -o $@

# Out-of-band output stage (JUCE-free Source/TuningOutput.cpp) plus a real
# TuningImp / Brun pushed through it end to end.
test_outofband: test_outofband.cpp $(SRC)/TuningOutput.cpp $(CORE_SRCS)
	$(CXX) $(CXXFLAGS) $^ -o $@

# Ableton Live .ascl export: a reader applying Live 12's rules (checked first
# against Ableton's own 11-EDO / 22-EDO files) replays each export and must
# land on Wilsonic's tuning table for all 128 keys.
test_ascl: test_ascl.cpp $(CORE_SRCS)
	$(CXX) $(CXXFLAGS) $^ -o $@

# TuningImp / ScalaTuningImp basics: regressions from the base-class bug hunt.
# -DNDEBUG as for test_recurrence: an empty tuning trips an unrelated jassert
# in MicrotoneArray::npoOverride(0), so test the shipped release behaviour.
test_tuningimp_scala: test_tuningimp_scala.cpp $(CORE_SRCS)
	$(CXX) $(CXXFLAGS) -DNDEBUG $^ -o $@

# RecurrenceRelation.cpp quote-includes "WilsonicProcessor.h" for paint();
# the verbatim copy in build/ picks up the stub in this directory instead.
build/RecurrenceRelation_verbatim.cpp: $(SRC)/RecurrenceRelation.cpp
	mkdir -p build
	cp $< $@
	cmp $< $@

# -DNDEBUG compiles jassert out, as in the shipped plugin, so the test
# sees release behaviour (a hang) and not a debug abort.
test_recurrence: test_recurrence.cpp build/RecurrenceRelation_verbatim.cpp $(CORE_SRCS)
	$(CXX) $(CXXFLAGS) -O2 -DNDEBUG $^ -o $@

# Partch.cpp's paint code needs the real JUCE Graphics and WilsonicProcessor,
# so the data rows are grepped out of it verbatim and compiled into the test.
build/partch_rows.inc: $(SRC)/Partch.cpp
	mkdir -p build
	grep -E '^[[:space:]]*_(partch43|diamondMarimba43_60nn|diamondMarimba|reversum)\.addMicrotone\(pt\(' $< > $@

test_partch: test_partch.cpp build/partch_rows.inc
	$(CXX) $(CXXFLAGS) test_partch.cpp -o $@

test_tritriadic: test_tritriadic.cpp $(SRC)/TritriadicTuning.cpp $(CORE_SRCS)
	$(CXX) $(CXXFLAGS) $^ -o $@

# Headless research tool (built on demand, not part of `run`): emits real
# scale generation + analyzer counts as JSON for experiments/triads/.
$(RESEARCH_CLI): research_cli.cpp $(CORE_SRCS)
	$(CXX) $(CXXFLAGS) $^ -o $@

run: $(TARGETS)
	./test_wilsonicmath
	./test_harmonic_template
	./test_tuning
	./test_outofband
	./test_ascl
	./test_recurrence
	./test_partch
	./test_tritriadic
	./test_brun
	./test_microtone
	./test_tuningimp_scala
	./test_synth_buffer

clean:
	rm -rf $(TARGETS) $(RESEARCH_CLI) build
