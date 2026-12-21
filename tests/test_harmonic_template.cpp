// Tests for the harmonic-template keyboard search
// (Source/HarmonicTemplate.{h,cpp}, JUCE-free).
//
// The search is a port of the research enumerator, and the reference values
// below come from the research receipts of experiment KBD-009
// (experiments/lattice/results/kbd009.json and kbd009_posthoc.json): for each
// of ten scales, how many keyboards obey the rule, how many fit a 16 x 8
// surface, the best rectangular keyboard, the best hexagonal measure, and
// the one keyboard chosen for both surfaces. `checksum` is the sum, modulo
// 2^64, of an FNV-1a hash of every listed template, computed by the Python
// enumerator, so the two lists are compared as whole sets.

#include <chrono>
#include <cstdint>
#include <cstdio>
#include <string>
#include <vector>

#include "../Source/HarmonicTemplate.h"

using namespace HarmonicTemplate;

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

struct Expected
{
    std::string name;
    size_t listed, fitting;
    std::uint64_t checksum;
    std::vector<Key> bestRect;
    long long bestRectObjective;
    int hexDiameter, hexSum;
    std::vector<Key> chosen;
    long long chosenObjective;
    int chosenWidth, chosenHeight;
};

const std::vector<Expected> expected = {
    { "hexany_1_3_5_7", 14662, 1588, 6614261174092986222ULL,
      { { 3, 2 }, { 2, 1 }, { 3, -1 }, { 2, 2 } }, 7036628LL,
      5, 56,
      { { 3, 2 }, { 2, 1 }, { 3, -1 }, { 2, 2 } }, 7036628LL, 5, 4 },
    { "dekany_1_3_5_7_9", 6364, 449, 11670967801715743728ULL,
      { { 3, 2 }, { 2, 1 }, { 3, -1 }, { 2, 2 } }, 7046272LL,
      5, 136,
      { { 3, 2 }, { 2, 1 }, { 3, -1 }, { 2, 2 } }, 7046272LL, 5, 4 },
    { "eikosany_canonical", 6792, 87, 897347539732343012ULL,
      { { 5, 2 }, { 3, 1 }, { 2, 0 }, { 5, 0 }, { 4, -2 } }, 11129566LL,
      7, 672,
      { { 5, 2 }, { 3, 1 }, { 2, 0 }, { 5, 0 }, { 4, -2 } }, 11129566LL, 7, 6 },
    { "eikosany_flagship", 20724, 184, 258454469085674252ULL,
      { { 2, 5 }, { 1, 3 }, { -1, 2 }, { 2, 4 }, { -2, 3 }, { 3, 4 } }, 12141348LL,
      7, 742,
      { { 2, 5 }, { 1, 3 }, { 0, 2 }, { 0, 5 }, { 3, 1 }, { -1, 6 } }, 13160552LL, 8, 7 },
    { "eikosany_marcus", 2878, 27, 3921540157945504346ULL,
      { { 2, 5 }, { 1, 3 }, { 2, 1 }, { 7, 6 }, { 1, 1 }, { 0, 0 } }, 12137612LL,
      8, 724,
      { { 2, 5 }, { 1, 3 }, { 2, 1 }, { 7, 6 }, { 1, 1 }, { 0, 0 } }, 12137612LL, 8, 6 },
    { "euler_genus_1_3_5_7_9_11", 2100, 14, 9973362785250821772ULL,
      { { 2, 5 }, { 1, 3 }, { 0, 2 }, { 0, 5 }, { -2, 4 } }, 14296078LL,
      9, 1832,
      { { 2, 5 }, { 1, 3 }, { 0, 2 }, { 0, 5 }, { -2, 4 } }, 14296078LL, 8, 8 },
    { "diamond_1_3_5_7", 3700, 325, 6679098800989143992ULL,
      { { 5, 2 }, { 3, 1 }, { 2, 0 }, { 5, 0 } }, 9068016LL,
      5, 240,
      { { 3, 2 }, { 2, 1 }, { 3, -1 }, { 2, 2 } }, 9072638LL, 6, 5 },
    { "diamond_1_3_5_7_9_11", 2994, 40, 9094664588073675598ULL,
      { { 7, 5 }, { 4, 3 }, { 3, 1 }, { 7, 3 }, { 1, 4 } }, 18297539LL,
      12, 1923,
      { { 2, 5 }, { 1, 3 }, { 2, 1 }, { 4, 3 }, { -3, 4 } }, 19322839LL, 13, 8 },
    { "partch_43", 1194, 9, 14310843595495047622ULL,
      { { 7, 5 }, { 4, 3 }, { 3, 1 }, { 7, 3 }, { 1, 4 } }, 18575114LL,
      12, 4128,
      { { 2, 5 }, { 1, 3 }, { 2, 1 }, { 4, 3 }, { -3, 4 } }, 19585714LL, 13, 8 },
    { "tritriadic_4_5_6", 1626, 325, 5171583372804537598ULL,
      { { 1, 2 }, { 1, 1 }, { 2, 0 } }, 5025622LL,
      3, 48,
      { { -1, 2 }, { 0, 1 }, { 2, 0 } }, 5026222LL, 4, 3 },
};

std::vector<Ratio> cps (const std::vector<long long>& seeds, size_t k)
{
    std::vector<Ratio> out;
    const size_t n = seeds.size();
    for (unsigned mask = 0; mask < (1u << n); ++mask)
    {
        long long product = 1;
        size_t bits = 0;
        for (size_t i = 0; i < n; ++i)
            if (mask & (1u << i)) { product *= seeds[i]; ++bits; }
        if (bits == k)
            out.push_back ({ product, 1 });
    }
    return out;
}

std::vector<Ratio> eulerGenus (const std::vector<long long>& seeds)
{
    std::vector<Ratio> out;
    for (size_t k = 0; k <= seeds.size(); ++k)
        for (const auto& r : cps (seeds, k))
            out.push_back (r);
    return out;
}

std::vector<Ratio> diamond (const std::vector<long long>& seeds)
{
    std::vector<Ratio> out;
    for (long long a : seeds)
        for (long long b : seeds)
            out.push_back ({ a, b });
    return out;
}

std::vector<Ratio> tritriadic()
{
    // mediant 5/4, dominant 3/2: triads 4:5:6 on 2/3, 1/1 and 3/2
    return { { 2, 3 }, { 5, 6 }, { 1, 1 }, { 1, 1 }, { 5, 4 }, { 3, 2 },
             { 3, 2 }, { 15, 8 }, { 9, 4 } };
}

const std::vector<Ratio> partch43 = { { 1, 1 }, { 81, 80 }, { 33, 32 }, { 21, 20 }, { 16, 15 }, { 12, 11 }, { 11, 10 }, { 10, 9 }, { 9, 8 }, { 8, 7 }, { 7, 6 }, { 32, 27 }, { 6, 5 }, { 11, 9 }, { 5, 4 }, { 14, 11 }, { 9, 7 }, { 21, 16 }, { 4, 3 }, { 27, 20 }, { 11, 8 }, { 7, 5 }, { 10, 7 }, { 16, 11 }, { 40, 27 }, { 3, 2 }, { 32, 21 }, { 14, 9 }, { 11, 7 }, { 8, 5 }, { 18, 11 }, { 5, 3 }, { 27, 16 }, { 12, 7 }, { 7, 4 }, { 16, 9 }, { 9, 5 }, { 20, 11 }, { 11, 6 }, { 15, 8 }, { 40, 21 }, { 64, 33 }, { 160, 81 } };

std::vector<Ratio> tonesOf (const std::string& name)
{
    if (name == "hexany_1_3_5_7") return cps ({ 1, 3, 5, 7 }, 2);
    if (name == "dekany_1_3_5_7_9") return cps ({ 1, 3, 5, 7, 9 }, 2);
    if (name == "eikosany_canonical") return cps ({ 1, 3, 5, 7, 9, 11 }, 3);
    if (name == "eikosany_flagship") return cps ({ 1, 7, 9, 11, 15, 29 }, 3);
    if (name == "eikosany_marcus") return cps ({ 1, 45, 135, 225, 19, 377 }, 3);
    if (name == "euler_genus_1_3_5_7_9_11") return eulerGenus ({ 1, 3, 5, 7, 9, 11 });
    if (name == "diamond_1_3_5_7") return diamond ({ 1, 3, 5, 7 });
    if (name == "diamond_1_3_5_7_9_11") return diamond ({ 1, 3, 5, 7, 9, 11 });
    if (name == "partch_43") return partch43;
    return tritriadic();
}

bool sameKeys (const std::vector<Key>& a, const std::vector<Key>& b)
{
    if (a.size() != b.size()) return false;
    for (size_t i = 0; i < a.size(); ++i)
        if (a[i].x != b[i].x || a[i].y != b[i].y) return false;
    return true;
}

bool templateLess (const std::vector<Key>& a, const std::vector<Key>& b)
{
    for (size_t i = 0; i < a.size(); ++i)
    {
        if (a[i].x != b[i].x) return a[i].x < b[i].x;
        if (a[i].y != b[i].y) return a[i].y < b[i].y;
    }
    return false;
}

std::uint64_t fnv (const std::vector<Key>& t)
{
    std::uint64_t h = 0xcbf29ce484222325ULL;
    for (const auto& k : t)
        for (int v : { k.x, k.y })
        {
            h ^= static_cast<std::uint64_t> ((v + 64) & 0xff);
            h *= 0x100000001b3ULL;
        }
    return h;
}

void testScaleBuilding()
{
    const Scale s = makeScale (cps ({ 1, 3, 5, 7 }, 2));
    CHECK (s.valid);
    CHECK (s.points.size() == 7);
    CHECK (s.points.front().num == 1 && s.points.front().den == 1);
    CHECK (s.points.back().num == 2 && s.points.back().den == 1);
    CHECK (s.low.num == 35 && s.low.den == 32);
    CHECK (s.ratios[0].num == 35 && s.ratios[0].den == 32);
    CHECK (s.harmonics.size() == 4);
    CHECK (s.harmonics[1].num == 3 && s.harmonics[1].den == 2);
    CHECK (s.harmonics[3].num == 7 && s.harmonics[3].den == 4);

    const Ratio r = reduceOctave ({ 3, 16 });
    CHECK (r.num == 3 && r.den == 2);
    const Ratio q = reduceOctave ({ 45, 4 });
    CHECK (q.num == 45 && q.den == 32);

    const Scale m = makeScale (cps ({ 1, 45, 135, 225, 19, 377 }, 3));
    CHECK (m.harmonics.size() == 6);            // 2, 3, 5, 13, 19, 29
    CHECK (m.harmonics[3].num == 13 && m.harmonics[3].den == 8);
    CHECK (m.harmonics[5].num == 29 && m.harmonics[5].den == 16);

    CHECK (makeScale (partch43).points.size() == 44);
    CHECK (makeScale (diamond ({ 1, 3, 5, 7, 9, 11 })).points.size() == 30);
    CHECK (makeScale (eulerGenus ({ 1, 3, 5, 7, 9, 11 })).points.size() == 33);
    CHECK (makeScale (tritriadic()).points.size() == 8);

    // ratios whose cross products pass 64 bits still sort exactly
    const Scale big = makeScale ({ { 3037000507LL, 3037000493LL }, { 3037000493LL, 3037000479LL },
                                   { 1, 1 } });
    CHECK (big.valid && big.points.size() == 4);
    CHECK (big.points[1].num == 3037000507LL && big.points[2].num == 3037000493LL);

    CHECK (! makeScale ({}).valid);
    CHECK (! makeScale ({ { 0, 1 } }).valid);
    CHECK (! makeScale ({ { 3, -2 } }).valid);
}

void testExponents()
{
    const std::vector<Ratio> h = { { 2, 1 }, { 3, 2 }, { 5, 4 }, { 7, 4 } };
    // 15/8 = (3/2)(5/4): no octave left over
    auto e = exponents ({ 15, 8 }, h);
    CHECK (e.size() == 4 && e[0] == 0 && e[1] == 1 && e[2] == 1 && e[3] == 0);
    // 8/7 = 2 / (7/4)
    e = exponents ({ 8, 7 }, h);
    CHECK (e.size() == 4 && e[0] == 1 && e[1] == 0 && e[2] == 0 && e[3] == -1);
    CHECK (exponents ({ 11, 8 }, h).empty());
}

void testHexDistance()
{
    const Key o { 0, 0 };
    for (const Key n : { Key { 1, 0 }, Key { -1, 0 }, Key { 0, 1 }, Key { 0, -1 },
                         Key { 1, -1 }, Key { -1, 1 } })
        CHECK (hexDistance (o, n) == 1);
    CHECK (hexDistance (o, { 1, 1 }) == 2);
    CHECK (hexDistance (o, { -1, -1 }) == 2);
    CHECK (hexDistance ({ 2, 3 }, { 5, -1 }) == 4);
    CHECK (hexDistance ({ 5, -1 }, { 2, 3 }) == 4);
}

void testErvsTemplateOnTheGenus()
{
    // Erv Wilson's D'Alessandro template, which KBD-009 found to be the best
    // rectangular keyboard of the 32-tone Euler genus 1.3.5.7.9.11.
    const Scale s = makeScale (eulerGenus ({ 1, 3, 5, 7, 9, 11 }));
    const std::vector<Key> wilson = { { 2, 5 }, { 1, 3 }, { 0, 2 }, { 0, 5 }, { -2, 4 } };
    bool ok = false;
    const Keyboard k = assess (s, wilson, {}, ok);
    CHECK (ok);
    CHECK (k.width == 8 && k.height == 8);
    CHECK (k.fitsSurface);
    CHECK (k.objectiveMicro == 14296078LL);
    CHECK (k.hexDiameter == 9 && k.hexSum == 1832);
    Key key;
    CHECK (keyOf (s, k, { 3, 2 }, key) && key.x == 1 && key.y == 3);
    CHECK (keyOf (s, k, { 4, 1 }, key) && key.x == 4 && key.y == 10);
    CHECK (! keyOf (s, k, { 13, 8 }, key));

    // the same template with 2/1 and 3/2 no longer a basis is refused by the
    // search (assess does not test the basis) and breaks rising pitch here
    std::vector<Key> broken = wilson;
    broken[1] = { 0, 0 };
    assess (s, broken, {}, ok);
    CHECK (! ok);

    // a tolerance of 1 cent admits no grid for this template
    Options tight;
    tight.toleranceCents = 1;
    assess (s, wilson, tight, ok);
    CHECK (! ok);
}

void testAgainstTheResearchReceipts()
{
    for (const auto& e : expected)
    {
        const Scale scale = makeScale (tonesOf (e.name));
        const auto t0 = std::chrono::steady_clock::now();
        const auto rows = listKeyboards (scale);
        const double seconds = std::chrono::duration<double> (
            std::chrono::steady_clock::now() - t0).count();

        size_t fitting = 0;
        std::uint64_t checksum = 0;
        const Keyboard* rect = nullptr;
        int diameter = 1 << 30, sum = 1 << 30;
        for (const auto& r : rows)
        {
            checksum += fnv (r.templ);
            if (r.hexDiameter < diameter || (r.hexDiameter == diameter && r.hexSum < sum))
            {
                diameter = r.hexDiameter;
                sum = r.hexSum;
            }
            if (! r.fitsSurface)
                continue;
            ++fitting;
            if (rect == nullptr || r.objectiveMicro < rect->objectiveMicro
                || (r.objectiveMicro == rect->objectiveMicro
                    && templateLess (r.templ, rect->templ)))
                rect = &r;
        }
        std::printf ("%-26s %6zu keyboards, %5zu fit, %.3f s\n",
                     e.name.c_str(), rows.size(), fitting, seconds);
        CHECK (rows.size() == e.listed);
        CHECK (fitting == e.fitting);
        CHECK (checksum == e.checksum);
        CHECK (rect != nullptr);
        if (rect != nullptr)
        {
            CHECK (sameKeys (rect->templ, e.bestRect));
            CHECK (rect->objectiveMicro == e.bestRectObjective);
        }
        CHECK (diameter == e.hexDiameter);
        CHECK (sum == e.hexSum);

        const Choice c = chooseKeyboard (scale);
        CHECK (c.found);
        CHECK (c.listed == e.listed);
        CHECK (c.fitting == e.fitting);
        CHECK (sameKeys (c.keyboard.templ, e.chosen));
        CHECK (c.keyboard.objectiveMicro == e.chosenObjective);
        CHECK (c.keyboard.width == e.chosenWidth);
        CHECK (c.keyboard.height == e.chosenHeight);
        CHECK (c.keyboard.fitsSurface);
        CHECK (c.keyboard.hexDiameter == e.hexDiameter);
        CHECK (c.keyboard.hexSum == e.hexSum);
        CHECK (c.keyboard.keys.size() == scale.points.size());
        // 2/1 and 3/2 form a basis
        const Key o = c.keyboard.templ[0], f = c.keyboard.templ[1];
        const int det = f.x * o.y - f.y * o.x;
        CHECK (det == 1 || det == -1);
    }
}

void testEdgeCases()
{
    // one tone: 1/1 and 2/1 only, no fifth to make a basis with
    const Scale one = makeScale ({ { 1, 1 } });
    CHECK (one.valid && one.points.size() == 2);
    const Choice c = chooseKeyboard (one);
    CHECK (c.found);
    CHECK (c.keyboard.keys.size() == 2);

    // a surface too small for any keyboard still returns the best hexagonal one
    Options tiny;
    tiny.surfaceColumns = 2;
    tiny.surfaceRows = 2;
    const Choice t = chooseKeyboard (makeScale (cps ({ 1, 3, 5, 7 }, 2)), tiny);
    CHECK (t.found);
    CHECK (t.fitting == 0);
    CHECK (! t.keyboard.fitsSurface);
    CHECK (t.keyboard.hexDiameter == 5 && t.keyboard.hexSum == 56);

    CHECK (! chooseKeyboard (makeScale ({})).found);
}
// Genus Space keeps the root CPS(6,k) as the keyboard and lights the scale
// selected below it, which can sit two or more levels down.
void testLitTones()
{
    const auto eikosany = cps ({ 1, 3, 5, 7, 9, 11 }, 3);
    std::vector<Ratio> keys;
    for (const auto& r : eikosany)
        keys.push_back (reduceOctave (r));
    CHECK (keys.size() == 20);

    auto count = [] (const std::vector<bool>& lit) {
        size_t n = 0;
        for (bool b : lit)
            n += b ? 1 : 0;
        return n;
    };

    // nothing selected below the keyboard: every key is lit
    const auto all = litTones (keys, {});
    CHECK (all.size() == 20 && count (all) == 20);

    // the root itself selected: every key is lit
    CHECK (count (litTones (keys, eikosany)) == 20);

    // a dekany one level down, CPS(5,2) of 1 3 5 7 9 times 11
    std::vector<Ratio> dekany;
    for (const auto& r : cps ({ 1, 3, 5, 7, 9 }, 2))
        dekany.push_back ({ r.num * 11, r.den });
    CHECK (count (litTones (keys, dekany)) == 10);

    // a hexany two levels down, CPS(4,2) of 1 3 5 7 times 11, given octave-reduced
    // and in another octave: the same six keys light either way
    std::vector<Ratio> hexany, hexanyUp;
    for (const auto& r : cps ({ 1, 3, 5, 7 }, 2))
    {
        hexany.push_back (reduceOctave ({ r.num * 11, r.den }));
        hexanyUp.push_back ({ r.num * 11, r.den });
    }
    const auto lit = litTones (keys, hexany);
    CHECK (count (lit) == 6);
    CHECK (lit == litTones (keys, hexanyUp));
    for (size_t i = 0; i < keys.size(); ++i)
    {
        bool inHexany = false;
        for (const auto& h : hexany)
            inHexany = inHexany || (h.num == keys[i].num && h.den == keys[i].den);
        CHECK (lit[i] == inHexany);
    }

    // a tone the keyboard does not have lights nothing, and adds no key
    const auto stray = litTones (keys, { { 13, 8 } });
    CHECK (stray.size() == 20 && count (stray) == 0);

    CHECK (litTones ({}, hexany).empty());
}
} // namespace

int main()
{
    testScaleBuilding();
    testExponents();
    testHexDistance();
    testErvsTemplateOnTheGenus();
    testAgainstTheResearchReceipts();
    testEdgeCases();
    testLitTones();
    std::printf ("test_harmonic_template: %d checks, %d failures\n", checks, failures);
    return failures == 0 ? 0 : 1;
}
