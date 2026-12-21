/*
  ==============================================================================

    HarmonicTemplate.h
    Created: 19 Dec 2026
    Author:  Marcus W. Hobbs

  ==============================================================================
*/

/**
 * @file HarmonicTemplate.h
 * @brief Harmonic-template generalized keyboards for rational scales.
 *
 * This file is JUCE-free so tests/Makefile can compile it.
 *
 * A harmonic template gives an integer key (x, y) to 2/1 and to each
 * octave-reduced odd prime harmonic (3/2, 5/4, 7/4, 11/8, ...). A tone sits on
 * the sum of the keys of its factors, so every interval has one shape wherever
 * it is played. The idea is Erv Wilson's; the formulation and the search rule
 * follow Naren Ratan, "Another look at Wilson's keyboard mapping system"
 * (Xenharmonikon, May 2026) and his MIT-licensed gral box-opt.
 *
 * The rule for a keyboard (research experiments KBD-002 to KBD-009,
 * experiments/lattice/LOG.md):
 *   - the keys of 3/2 and 2/1 form a basis of the key lattice (determinant 1);
 *   - pitch rises along every row and every column, over two octaves;
 *   - there is a pitch grid, an integer number of hundredths of a cent per key
 *     in x and in y, that puts every tone within the tolerance (13 cents);
 *   - every tone, and every difference of two tones, is within the cap
 *     (12 keys) in x and in y.
 *
 * listKeyboards() returns every template that obeys the rule. It is a port of
 * experiments/lattice/kbd005.py and kbd008.py and tests/test_harmonic_template
 * checks it against the receipts of KBD-009.
 *
 * chooseKeyboard() picks one keyboard per scale, as decided after KBD-009:
 * the smallest hexagonal footprint first (largest, then summed, hexagon
 * distance between two tones, with the six neighbours of Wilsonic's Gral view),
 * and among the keyboards tied on that, the smallest box that fits the
 * rectangular surface (16 x 8 pads).
 *
 * The search takes from a few milliseconds to about a second. Call it off the
 * audio thread.
 */

#pragma once

#include <cstddef>
#include <cstdint>
#include <vector>

namespace HarmonicTemplate
{

struct Ratio
{
    long long num = 1;
    long long den = 1;
};

struct Key
{
    int x = 0;
    int y = 0;
};

struct Options
{
    int toleranceCents = 13;   ///< each tone within this of the pitch grid
    int cap = 12;              ///< key distance allowed in x and in y
    int surfaceColumns = 16;   ///< rectangular surface (LinnStrument 128)
    int surfaceRows = 8;
};

/// The scale a keyboard is made for: octave-reduced, without duplicates,
/// transposed so its lowest tone is 1/1, ascending, with 2/1 added last.
struct Scale
{
    std::vector<Ratio> points;      ///< 1/1 ... 2/1
    std::vector<Ratio> ratios;      ///< each point's ratio in the scale as given
    Ratio low;                      ///< the given scale's lowest reduced tone
    std::vector<Ratio> harmonics;   ///< 2/1, then the reduced odd primes
    bool valid = false;             ///< false if a tone is not a positive ratio
};

struct Keyboard
{
    std::vector<Key> templ;         ///< one key per harmonic of the scale
    std::vector<Key> keys;          ///< one key per point of the scale
    Key octave;                     ///< the key of 2/1
    int width = 0;                  ///< one-octave box, counting the 2/1 key
    int height = 0;
    long long objectiveMicro = 0;   ///< gral's objective in millionths
    int hexDiameter = 0;
    int hexSum = 0;
    bool fitsSurface = false;
};

struct Choice
{
    bool found = false;
    Keyboard keyboard;
    std::size_t listed = 0;              ///< keyboards that obey the rule
    std::size_t fitting = 0;             ///< of those, fitting the surface
};

Ratio reduceOctave (Ratio r);
Scale makeScale (const std::vector<Ratio>& tones);

/// Exponents of r over the scale's harmonics (2/1 first). Empty if r has a
/// prime the harmonics do not hold.
std::vector<int> exponents (Ratio r, const std::vector<Ratio>& harmonics);

/// Hexagon distance with neighbours (1,0), (0,1), (1,-1) and their opposites.
int hexDistance (Key a, Key b);

/// Lay the scale out with a given template. `ok` is false when the template
/// breaks the rule; the measures are filled in either way when it places
/// every tone.
Keyboard assess (const Scale& scale, const std::vector<Key>& templ,
                 const Options& options, bool& ok);

std::vector<Keyboard> listKeyboards (const Scale& scale, const Options& options = {});

Choice chooseKeyboard (const Scale& scale, const Options& options = {});

/// The key of any ratio made of the scale's primes, on a chosen keyboard.
bool keyOf (const Scale& scale, const Keyboard& keyboard, Ratio r, Key& out);

/// Which tones of a keyboard are lit for a selected scale, one flag per tone:
/// a tone is lit when the selection holds it, compared octave-reduced, and
/// with an empty selection every tone is lit. The keyboard's tones alone fix
/// the layout, so the selection can be any scale drawn from them (on the
/// Euler Genus page with Genus Space, a subset at any depth below the root).
std::vector<bool> litTones (const std::vector<Ratio>& keyboardTones,
                            const std::vector<Ratio>& selection);

} // namespace HarmonicTemplate
