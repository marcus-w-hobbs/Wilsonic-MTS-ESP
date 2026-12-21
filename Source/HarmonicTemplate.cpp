/*
  ==============================================================================

    HarmonicTemplate.cpp
    Created: 19 Dec 2026
    Author:  Marcus W. Hobbs

  ==============================================================================
*/

// JUCE-free. See HarmonicTemplate.h for the rule and its sources. The search
// is a port of experiments/lattice/kbd005.py (the enumerator) and kbd008.py
// (the exact pitch-grid test with the bounds of gral 5b77ee5); names of the
// Python functions are given where the code follows them line for line.

#include "HarmonicTemplate.h"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <numeric>
#include <utility>

namespace HarmonicTemplate
{

namespace
{

constexpr int kRounding = 100;        // gral works in hundredths of a cent
constexpr double kSlack = 0.006;      // covers rounding of cents to 1/100
constexpr double kEps = 1e-9;

using Poly = std::vector<std::pair<double, double>>;

Ratio normalised (long long n, long long d)
{
    const long long g = std::gcd (n, d);
    return g > 0 ? Ratio { n / g, d / g } : Ratio { n, d };
}

// a * b as a 128-bit number (high, low), for positive operands. Standard C++
// has no 128-bit integer, and the comparison of two ratios must be exact.
std::pair<std::uint64_t, std::uint64_t> wideProduct (long long a, long long b)
{
    const std::uint64_t x = static_cast<std::uint64_t> (a), y = static_cast<std::uint64_t> (b);
    const std::uint64_t xl = x & 0xffffffffULL, xh = x >> 32;
    const std::uint64_t yl = y & 0xffffffffULL, yh = y >> 32;
    const std::uint64_t ll = xl * yl, lh = xl * yh, hl = xh * yl, hh = xh * yh;
    const std::uint64_t mid = (ll >> 32) + (lh & 0xffffffffULL) + (hl & 0xffffffffULL);
    return { hh + (lh >> 32) + (hl >> 32) + (mid >> 32),
             (mid << 32) | (ll & 0xffffffffULL) };
}

bool lessThan (Ratio a, Ratio b)
{
    return wideProduct (a.num, b.den) < wideProduct (b.num, a.den);
}

bool equal (Ratio a, Ratio b)
{
    return wideProduct (a.num, b.den) == wideProduct (b.num, a.den);
}

Ratio times (Ratio a, Ratio b)
{
    const long long g1 = std::gcd (a.num, b.den);
    const long long g2 = std::gcd (b.num, a.den);
    return { (a.num / g1) * (b.num / g2), (a.den / g2) * (b.den / g1) };
}

double centsOf (Ratio r)
{
    return 1200.0 * std::log2 (static_cast<double> (r.num) / static_cast<double> (r.den));
}

long long roundedCents (Ratio r)
{
    return static_cast<long long> (std::nearbyint (kRounding * centsOf (r)));
}

long long floorDiv (long long a, long long b)
{
    long long q = a / b;
    if ((a % b != 0) && ((a < 0) != (b < 0)))
        --q;
    return q;
}

long long ceilDiv (long long a, long long b)
{
    return -floorDiv (-a, b);
}

void addOddPrimes (long long n, std::vector<long long>& found)
{
    while (n > 1 && n % 2 == 0)
        n /= 2;
    for (long long p = 3; p * p <= n; p += 2)
        while (n % p == 0)
        {
            found.push_back (p);
            n /= p;
        }
    if (n > 1)
        found.push_back (n);
}

// kbd005.clip: the part of a convex polygon where a*gx + b*gy <= c.
Poly clip (const Poly& poly, double a, double b, double c)
{
    Poly out;
    const size_t n = poly.size();
    for (size_t i = 0; i < n; ++i)
    {
        const auto& p = poly[i];
        const auto& q = poly[(i + 1) % n];
        const double fp = a * p.first + b * p.second - c;
        const double fq = a * q.first + b * q.second - c;
        if (fp <= kEps)
            out.push_back (p);
        if ((fp < -kEps && fq > kEps) || (fp > kEps && fq < -kEps))
        {
            const double t = fp / (fp - fq);
            out.emplace_back (p.first + t * (q.first - p.first),
                              p.second + t * (q.second - p.second));
        }
    }
    return out;
}

// kbd005.clip_strip: keep g with |g.d - centre| <= tol.
Poly clipStrip (const Poly& poly, double dx, double dy, double centre, double tol)
{
    Poly out = clip (poly, dx, dy, centre + tol);
    if (! out.empty())
        out = clip (out, -dx, -dy, tol - centre);
    return out;
}

// kbd005.reaches: could some g in the polygon satisfy |g.d - centre| <= tol?
bool reaches (const Poly& poly, double dx, double dy, double centre, double tol)
{
    double lo = 0.0, hi = 0.0;
    bool first = true;
    for (const auto& g : poly)
    {
        const double v = g.first * dx + g.second * dy;
        if (first || v < lo) lo = v;
        if (first || v > hi) hi = v;
        first = false;
    }
    return ! first && lo <= centre + tol + kEps && hi >= centre - tol - kEps;
}

struct Condition
{
    std::vector<int> d;   // exponent difference of two points
    double centre;        // their pitch difference in cents
    double tol;
    int cap;
};

struct Prepared
{
    std::vector<std::vector<int>> exps;   // per point
    std::vector<long long> cents;         // per point, hundredths, rounded
    long long upper = 0;                  // gral 5b77ee5: max cents + R tol
    long long lim = 0;                    // R tol
};

Prepared prepare (const Scale& scale, const Options& options)
{
    Prepared p;
    p.lim = static_cast<long long> (kRounding) * options.toleranceCents;
    long long top = 0;
    for (const auto& r : scale.points)
    {
        p.exps.push_back (exponents (r, scale.harmonics));
        p.cents.push_back (roundedCents (r));
        top = std::max (top, p.cents.back());
    }
    p.upper = top + p.lim;
    return p;
}

// kbd005.conditions: one per distinct difference of two points.
std::vector<Condition> conditions (const Scale& scale, const Prepared& prep, const Options& options)
{
    std::vector<Condition> out;
    const auto& pts = scale.points;
    for (size_t i = 0; i < pts.size(); ++i)
        for (size_t j = i + 1; j < pts.size(); ++j)
        {
            std::vector<int> d (scale.harmonics.size());
            for (size_t h = 0; h < d.size(); ++h)
                d[h] = prep.exps[j][h] - prep.exps[i][h];
            const bool origin = pts[i].num == pts[i].den;
            const int factor = origin ? 1 : 2;
            const Ratio q = times (pts[j], Ratio { pts[i].den, pts[i].num });
            Condition c { d, centsOf (q), factor * (options.toleranceCents + kSlack),
                          factor * options.cap };
            auto old = std::find_if (out.begin(), out.end(),
                                     [&] (const Condition& o) { return o.d == d; });
            if (old == out.end())
                out.push_back (std::move (c));
            else if (c.tol < old->tol)
                *old = std::move (c);
        }
    return out;
}

// kbd005.tied: a harmonic that only ever appears with the same exponent as an
// earlier one (13 and 29 inside 377) is put at (0, 0).
std::vector<bool> tied (const Prepared& prep, size_t nh)
{
    std::vector<bool> out (nh, false);
    for (size_t j = 0; j < nh; ++j)
        for (size_t i = 1; i < j; ++i)
        {
            if (out[i])
                continue;
            bool same = true;
            for (const auto& e : prep.exps)
                if (e[i] != e[j]) { same = false; break; }
            if (same) { out[j] = true; break; }
        }
    return out;
}

Keyboard assessPrepared (const Scale& scale, const std::vector<Key>& templ,
                         const Options& options, const Prepared& prep, bool& ok);

struct Step
{
    size_t h;
    const Condition* gen;
    std::vector<const Condition*> fresh;
};

struct Search
{
    const Scale& scale;
    const Options& options;
    const Prepared& prep;
    std::vector<Step> plan;
    std::vector<Key> A;
    bool hasFifth = false;
    std::vector<Keyboard>* out = nullptr;

    void walk (size_t level, const Poly& poly)
    {
        if (level == plan.size())
        {
            bool ok = false;
            Keyboard k = assessPrepared (scale, A, options, prep, ok);
            if (ok)
                out->push_back (std::move (k));
            return;
        }
        const Step& step = plan[level];
        const size_t h = step.h;
        const Condition& gen = *step.gen;
        const int coef = gen.d[h];
        int kx = 0, ky = 0;
        for (size_t j = 0; j < gen.d.size(); ++j)
            if (gen.d[j] != 0 && j != h)
            {
                kx += gen.d[j] * A[j].x;
                ky += gen.d[j] * A[j].y;
            }
        for (int wx = -gen.cap; wx <= gen.cap; ++wx)
        {
            if ((wx - kx) % coef != 0)
                continue;
            for (int wy = -gen.cap; wy <= gen.cap; ++wy)
            {
                if ((wy - ky) % coef != 0)
                    continue;
                if (! reaches (poly, wx, wy, gen.centre, gen.tol))
                    continue;
                A[h] = { (wx - kx) / coef, (wy - ky) / coef };
                if (hasFifth && h == 1)
                {
                    const Key o = A[0], f = A[1];
                    if (std::abs (f.x * o.y - f.y * o.x) != 1)
                        continue;
                }
                Poly p2 = poly;
                for (const Condition* c : step.fresh)
                {
                    int vx = 0, vy = 0;
                    for (size_t j = 0; j < c->d.size(); ++j)
                        if (c->d[j] != 0)
                        {
                            vx += c->d[j] * A[j].x;
                            vy += c->d[j] * A[j].y;
                        }
                    if (std::abs (vx) > c->cap || std::abs (vy) > c->cap)
                    {
                        p2.clear();
                        break;
                    }
                    p2 = clipStrip (p2, vx, vy, c->centre, c->tol);
                    if (p2.empty())
                        break;
                }
                if (! p2.empty())
                    walk (level + 1, p2);
            }
        }
        A[h] = {};
    }
};

// kbd008.grid with the bounds of gral 5b77ee5: integer steps (gx, gy) in
// [0, upper] with every tone within lim of its rounded pitch and every fitted
// pitch in [0, upper].
bool gridExists (const std::vector<Key>& keys, const Prepared& prep)
{
    struct Row { long long x, y, a, b; };
    std::vector<Row> rows;
    for (size_t i = 0; i < keys.size(); ++i)
    {
        const long long a = std::max (prep.cents[i] - prep.lim, 0LL);
        const long long b = std::min (prep.cents[i] + prep.lim, prep.upper);
        if (a > b)
            return false;
        if (keys[i].x == 0 && keys[i].y == 0)
        {
            if (a > 0 || b < 0)
                return false;
            continue;
        }
        rows.push_back ({ keys[i].x, keys[i].y, a, b });
    }
    const double top = static_cast<double> (prep.upper);
    Poly poly { { 0.0, 0.0 }, { top, 0.0 }, { top, top }, { 0.0, top } };
    for (const auto& r : rows)
    {
        poly = clipStrip (poly, static_cast<double> (r.x), static_cast<double> (r.y),
                          (r.a + r.b) / 2.0, (r.b - r.a) / 2.0 + 0.5);
        if (poly.empty())
            return false;
    }
    double minX = poly[0].first, maxX = poly[0].first;
    for (const auto& p : poly)
    {
        minX = std::min (minX, p.first);
        maxX = std::max (maxX, p.first);
    }
    const long long lo = std::max (0LL, static_cast<long long> (std::floor (minX)) - 1);
    const long long hi = std::min (prep.upper, static_cast<long long> (std::ceil (maxX)) + 1);
    for (long long gx = lo; gx <= hi; ++gx)
    {
        long long ylo = 0, yhi = prep.upper;
        bool ok = true;
        for (const auto& r : rows)
        {
            const long long a2 = r.a - gx * r.x, b2 = r.b - gx * r.x;
            if (r.y == 0)
            {
                if (a2 > 0 || b2 < 0) { ok = false; break; }
            }
            else if (r.y > 0)
            {
                ylo = std::max (ylo, ceilDiv (a2, r.y));
                yhi = std::min (yhi, floorDiv (b2, r.y));
            }
            else
            {
                ylo = std::max (ylo, ceilDiv (b2, r.y));
                yhi = std::min (yhi, floorDiv (a2, r.y));
            }
            if (ylo > yhi) { ok = false; break; }
        }
        if (ok)
            return true;
    }
    return false;
}

bool pairBad (Key a, Key b)
{
    if (a.x == b.x && a.y == b.y) return true;
    if (a.y == b.y && ! (a.x < b.x)) return true;
    if (a.x == b.x && ! (a.y < b.y)) return true;
    return false;
}

bool templateLess (const std::vector<Key>& a, const std::vector<Key>& b)
{
    for (size_t i = 0; i < a.size() && i < b.size(); ++i)
    {
        if (a[i].x != b[i].x) return a[i].x < b[i].x;
        if (a[i].y != b[i].y) return a[i].y < b[i].y;
    }
    return a.size() < b.size();
}

bool boxLess (const Keyboard& a, const Keyboard& b)
{
    if (a.objectiveMicro != b.objectiveMicro)
        return a.objectiveMicro < b.objectiveMicro;
    return templateLess (a.templ, b.templ);
}

Keyboard assessPrepared (const Scale& scale, const std::vector<Key>& templ,
                         const Options& options, const Prepared& prep, bool& ok)
{
    ok = false;
    Keyboard k;
    k.templ = templ;
    if (! scale.valid || templ.size() != scale.harmonics.size())
        return k;
    for (const auto& e : prep.exps)
    {
        if (e.empty())
            return k;
        Key key;
        for (size_t h = 0; h < e.size(); ++h)
        {
            key.x += e[h] * templ[h].x;
            key.y += e[h] * templ[h].y;
        }
        k.keys.push_back (key);
    }
    k.octave = templ[0];
    // kbd002.measure: the box, gral's objective, distinct keys, rising pitch
    int minX = 0, maxX = 0, minY = 0, maxY = 0;
    long long spreadX = 0, spreadY = 0;
    bool feasible = true;
    const size_t n = k.keys.size();
    for (size_t i = 0; i < n; ++i)
    {
        minX = std::min (minX, k.keys[i].x); maxX = std::max (maxX, k.keys[i].x);
        minY = std::min (minY, k.keys[i].y); maxY = std::max (maxY, k.keys[i].y);
        for (size_t j = i + 1; j < n; ++j)
        {
            spreadX += std::abs (k.keys[i].x - k.keys[j].x);
            spreadY += std::abs (k.keys[i].y - k.keys[j].y);
            const int d = hexDistance (k.keys[i], k.keys[j]);
            k.hexDiameter = std::max (k.hexDiameter, d);
            k.hexSum += d;
            if (pairBad (k.keys[i], k.keys[j]))
                feasible = false;
        }
    }
    const int sx = maxX - minX, sy = maxY - minY;
    k.width = sx + 1;
    k.height = sy + 1;
    // box 1.0 (x 1.0, y 1.01) plus 1e-4 times the summed key distances
    k.objectiveMicro = 1000000LL * sx + 1010000LL * sy + 100LL * spreadX + 101LL * spreadY;
    k.fitsSurface = k.width <= options.surfaceColumns && k.height <= options.surfaceRows;
    if (! feasible)
        return k;

    if (! gridExists (k.keys, prep))
        return k;

    // kbd005.two_octave_violations: the scale and the octave above it
    std::vector<Key> two;
    for (size_t i = 0; i + 1 < n; ++i)
        two.push_back (k.keys[i]);
    for (size_t i = 0; i + 1 < n; ++i)
        two.push_back ({ k.keys[i].x + k.octave.x, k.keys[i].y + k.octave.y });
    for (size_t i = 0; i < two.size(); ++i)
        for (size_t j = i + 1; j < two.size(); ++j)
            if (pairBad (two[i], two[j]))
                return k;

    ok = true;
    return k;
}
} // namespace

//==============================================================================

Ratio reduceOctave (Ratio r)
{
    if (r.num <= 0 || r.den <= 0)
        return r;
    r = normalised (r.num, r.den);
    while (r.num >= 2 * r.den)
        r = normalised (r.num, r.den * 2);
    while (r.num < r.den)
        r = normalised (r.num * 2, r.den);
    return r;
}

Scale makeScale (const std::vector<Ratio>& tones)
{
    Scale s;
    if (tones.empty())
        return s;
    std::vector<Ratio> reduced;
    for (const auto& t : tones)
    {
        if (t.num <= 0 || t.den <= 0)
            return s;
        reduced.push_back (reduceOctave (t));
    }
    std::sort (reduced.begin(), reduced.end(), lessThan);
    reduced.erase (std::unique (reduced.begin(), reduced.end(), equal), reduced.end());
    s.low = reduced.front();
    const Ratio down { s.low.den, s.low.num };
    for (const auto& t : reduced)
        s.points.push_back (reduceOctave (times (t, down)));
    std::sort (s.points.begin(), s.points.end(), lessThan);
    for (const auto& p : s.points)
        s.ratios.push_back (reduceOctave (times (p, s.low)));
    s.points.push_back ({ 2, 1 });
    s.ratios.push_back ({ 2, 1 });

    std::vector<long long> primes;
    for (const auto& p : s.points)
    {
        addOddPrimes (p.num, primes);
        addOddPrimes (p.den, primes);
    }
    std::sort (primes.begin(), primes.end());
    primes.erase (std::unique (primes.begin(), primes.end()), primes.end());
    s.harmonics.push_back ({ 2, 1 });
    for (long long p : primes)
    {
        long long d = 1;
        while (d * 2 < p)
            d *= 2;
        s.harmonics.push_back ({ p, d });
    }
    s.valid = true;
    return s;
}

std::vector<int> exponents (Ratio r, const std::vector<Ratio>& harmonics)
{
    long long n = r.num, d = r.den;
    if (n <= 0 || d <= 0 || harmonics.empty())
        return {};
    int twos = 0;
    while (n % 2 == 0) { n /= 2; ++twos; }
    while (d % 2 == 0) { d /= 2; --twos; }
    std::vector<int> e { 0 };
    for (size_t i = 1; i < harmonics.size(); ++i)
    {
        const long long p = harmonics[i].num;
        int k = 0;
        while (n % p == 0) { n /= p; ++k; }
        while (d % p == 0) { d /= p; --k; }
        e.push_back (k);
        int bits = 0;                       // p = 2^bits * (p / 2^bits)
        for (long long q = harmonics[i].den; q > 1; q /= 2)
            ++bits;
        twos += k * bits;
    }
    if (n != 1 || d != 1)
        return {};
    e[0] = twos;
    return e;
}

int hexDistance (Key a, Key b)
{
    const int dx = b.x - a.x, dy = b.y - a.y;
    return (dx >= 0) == (dy >= 0) || dx == 0 || dy == 0
               ? std::abs (dx) + std::abs (dy)
               : std::max (std::abs (dx), std::abs (dy));
}

Keyboard assess (const Scale& scale, const std::vector<Key>& templ,
                 const Options& options, bool& ok)
{
    if (! scale.valid)
    {
        ok = false;
        Keyboard k;
        k.templ = templ;
        return k;
    }
    return assessPrepared (scale, templ, options, prepare (scale, options), ok);
}

std::vector<Keyboard> listKeyboards (const Scale& scale, const Options& options)
{
    std::vector<Keyboard> out;
    if (! scale.valid || scale.points.size() < 2)
        return out;
    const Prepared prep = prepare (scale, options);
    for (const auto& e : prep.exps)
        if (e.empty())
            return out;
    const size_t nh = scale.harmonics.size();
    const auto conds = conditions (scale, prep, options);
    const auto zero = tied (prep, nh);
    const bool hasFifth = nh > 1 && scale.harmonics[1].num == 3;

    Search search { scale, options, prep, {}, std::vector<Key> (nh), hasFifth, &out };
    std::vector<bool> done = zero;
    for (size_t h = 0; h < nh; ++h)         // 2/1, then 3/2, then the rest
    {
        if (zero[h])
            continue;
        done[h] = true;
        Step step { h, nullptr, {} };
        for (const auto& c : conds)
        {
            if (c.d[h] == 0)
                continue;
            bool decidable = true;
            for (size_t j = 0; j < nh; ++j)
                if (c.d[j] != 0 && ! done[j]) { decidable = false; break; }
            if (! decidable)
                continue;
            step.fresh.push_back (&c);
            if (step.gen == nullptr
                || std::abs (c.d[h]) < std::abs (step.gen->d[h])
                || (std::abs (c.d[h]) == std::abs (step.gen->d[h])
                    && (c.cap < step.gen->cap
                        || (c.cap == step.gen->cap && c.tol < step.gen->tol))))
                step.gen = &c;
        }
        if (step.gen == nullptr)
            return out;                     // this harmonic is never decidable
        search.plan.push_back (std::move (step));
    }

    const double gMax = static_cast<double> (prep.upper) / kRounding;
    search.walk (0, { { 0.0, 0.0 }, { gMax, 0.0 }, { gMax, gMax }, { 0.0, gMax } });
    return out;
}

Choice chooseKeyboard (const Scale& scale, const Options& options)
{
    Choice choice;
    const auto rows = listKeyboards (scale, options);
    choice.listed = rows.size();
    if (rows.empty())
        return choice;
    const Keyboard* bestAny = nullptr;
    const Keyboard* bestFit = nullptr;
    int diameter = 0, sum = 0;
    for (const auto& r : rows)
    {
        if (r.fitsSurface)
            ++choice.fitting;
        const bool better = bestAny == nullptr || r.hexDiameter < diameter
                            || (r.hexDiameter == diameter && r.hexSum < sum);
        if (better)
        {
            diameter = r.hexDiameter;
            sum = r.hexSum;
            bestAny = nullptr;
            bestFit = nullptr;
        }
        if (r.hexDiameter == diameter && r.hexSum == sum)
        {
            if (bestAny == nullptr || boxLess (r, *bestAny))
                bestAny = &r;
            if (r.fitsSurface && (bestFit == nullptr || boxLess (r, *bestFit)))
                bestFit = &r;
        }
    }
    choice.found = true;
    choice.keyboard = bestFit != nullptr ? *bestFit : *bestAny;
    return choice;
}

bool keyOf (const Scale& scale, const Keyboard& keyboard, Ratio r, Key& out)
{
    const auto e = exponents (r, scale.harmonics);
    if (e.empty() || e.size() != keyboard.templ.size())
        return false;
    out = {};
    for (size_t h = 0; h < e.size(); ++h)
    {
        out.x += e[h] * keyboard.templ[h].x;
        out.y += e[h] * keyboard.templ[h].y;
    }
    return true;
}

std::vector<bool> litTones (const std::vector<Ratio>& keyboardTones,
                            const std::vector<Ratio>& selection)
{
    std::vector<bool> lit (keyboardTones.size(), selection.empty());
    for (const auto& s : selection)
    {
        const auto r = reduceOctave (s);
        for (size_t i = 0; i < keyboardTones.size(); ++i)
            if (equal (reduceOctave (keyboardTones[i]), r))
                lit[i] = true;
    }
    return lit;
}

} // namespace HarmonicTemplate
