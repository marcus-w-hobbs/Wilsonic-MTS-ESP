# Findings — dated, one paragraph each, linked to artifacts

**2026-12-18 — The plugin now counts the triads that wrap past the octave,
and the mirror follows the plugin again.** In July I found that the
analyzer's search loop finds triads that cross the octave and that a filter
after the loop throws every one of them away (2026-07-21, below), and I
deferred the fix then because I did not want UI changes. Issue #117 from the
December bug hunt found the same thing, and PR #150 fixes it in the filter
alone: a degree d is looked up as d mod npo and moved up by whole periods,
so the unwrapped triad the loop stored survives and the keyboard draws it
where it sounds. The Python mirror had gone stale in a second way as well,
because PR #61 in October moved the plugin's tolerance from 0.0005 in linear
frequency to 0.865 cents and the mirror never followed. I brought the mirror
up to date on both counts, kept the old behaviour behind explicit arguments
so the July and October receipts can still be made, and reran the
cross-validation against tests/research_cli built from PR #150. CROSSVAL-003
now has 0 count mismatches on its 91 scales, where the stale mirror had 49,
and CROSSVAL-002 has 0 on its 85, where it had 34. 49 of the 91 scales
changed and none went down. Across the 70 hexanies the totals went from
P = 29, S = 34, G = 2 to P = 41, S = 60, G = 4, so 1-3-5-7 reads (2, 2)
instead of (1, 2), 1-3-5-15 gains the two geometric triads its wrapped
3:15:75 chain always had, and 3-5-9-15 gains two subcontrary triads. ET and
MOS scales gain the most: 12-ET reports G = 12 instead of 10, 31-ET 105
instead of 91, and the 12-note Pythagorean MOS 7 instead of 6. The tolerance
change on its own moved one scale in this corpus, the 29-note Pythagorean
MOS (g = 0.5849625 at level 7), whose P went from 1 to 2, and it moved no
hexany. The rule that a hexany reports G > 0 only when its seeds have a
duplicated product still holds. I first made these receipts from the unmerged
branch, and after #150 merged (35f756d) I reran them against main and the
counts came out the same. Scorer v1.1.0 is untouched, and the exact scorer
never used the mirror's filter. Artifacts: results/crossval001.json,
results/crossval002.json, results/crossval003.json.

**2026-12-16 — CATALOG-001: the list of just triads is finite, I now have
all of it through the 13-limit, and an eikosany holds less than half of the
11-limit part.** This started with the AI proofs of the abc conjecture,
because a proportional triad a:b:c with a + c = 2b turns out to be the same
object as a sum x + y = z of numbers with no common factor. The theorem that
helped is much older: Benne de Weger proved in the 1980s that exactly 545 of
those sums use only primes up to 13, and the enumeration finds all 545, so
the list is complete. Within an octave there are 1, 5, 13, 39 and 107
proportional shapes in the 3-, 5-, 7-, 11- and 13-limit, and the subcontrary
shapes are their mirrors. Then I asked how many of the 39 one eikosany can
hold, over all 25,218 twenty-tone eikosanies with 11-limit seeds up to 99.
The canonical 1-3-5-7-9-11 holds 15, the best hold 18, and it takes eight
of them together to reach the 35 shapes that any of them can reach.
What surprised me is that the set with the most triads uses no 11 at all:
5-15-27-35-45-75 has P = S = 64 against the canonical 57, on only 10 shapes,
and it stays ahead at the LOCK and EAR tiers. So variety and quantity pull
apart among the leaders, even though they rise together across the whole
population (ρ = 0.843). The count includes 2:3:4, which has two pitch
classes; without it the two sets have 50 and 45. This covers exact just
triads only, and whether more triads or more kinds of triad sounds better is
for the ear (G-045). Artifacts: results/catalog001.json,
results/catalog001_posthoc.json, results/scl/catalog001/.

**2026-10-17 — Geometric triads in CPS scales come only from seed
coincidences, and the mirror now covers them bit-for-bit.** PR #59 made the
plugin analyzer compute geometric triads (b² = ac) under the same window,
tolerance and wrap-drop as P and S, and stated that every CPS scale reports
G = 0. Running the real compiled analyzer over 91 scales (70 odd-seed
hexanies, 15 MOS, 6 ET-as-MOS; results/crossval003.json) agrees with the
extended float32 mirror on every P, S and G count, but the G = 0 claim is
too strong: 3-5-9-15 reports G = 2. With odd seeds a hexany's pair-products
form a geometric chain only when a·d = b·c, the duplicated-tone case, and
then the chains {ab, ad, cd} and {ac, ad, bd} have ratios d/b and d/c.
3·15 = 5·9 gives 27:45:75 at ratio 5/3 (6/5 reduced, 315.6¢, inside the
window), with the duplicate 45/32 making two index sets; 1·15 = 3·5 gives
3:15:75 at ratio 5/4, also inside the window, but that chain wraps the
octave and the NPO-map filter drops it, so 1-3-5-15 reports 0 while its
search loop finds 2 — a third instance of the wrap-drop recorded on
2026-07-21. Of the 70 hexanies exactly these two have a duplicated product.
For ET the counts are large (12-ET 10, 19-ET 32, 31-ET 91) because every
equal-step triad is geometric and the window keeps the step sizes between
9/8 and 4/3; the Pythagorean 12-note MOS reports 6. Scorer v1.1.0 untouched.
[Wrap-drop fixed in PR #150 (issue #117): 1-3-5-15 now reports G = 2,
12-ET 12, 31-ET 105, the Pythagorean MOS 7. See 2026-12-18.]

**2026-07-21 — The P = S diagonal is structural for every
single-generator scale, and for CPS(n, k) with k = n/2.** All 29
eikosanies (including the {1,45,135,225,19,377} calibration set) and
every MOS at every generator/cardinality in the sweeps score P = S
exactly under the anchored convention (results/hex003_eik001.json,
results/mos001_coarse.jsonl). Reason: both families are inversionally
symmetric as pitch-class sets (a generator chain reversed is the same
set; CPS(n, n−k) is the inverted CPS(n, k) up to transposition), and the
anchored scorer commutes exactly with inversion. Consequence for the
research program: min(P, S) cannot DIFFERENTIATE within these families —
it equals P — so the interesting axes there are P itself, G, and triad
quality; P ≠ S can only distinguish asymmetric constructions (harmonic
segments, stellations, recurrence relations, arbitrary scales). This
sharpens plan §1.3's balance hypothesis into a theorem-shaped statement
worth proving formally.

**2026-07-21 — Tempered-path ε-degeneracy: near-equal-step scales
multi-count.** In the MOS sweep at ε = 2¢, a 1¢ generator tops
cardinalities 5–10 and ~599¢ (near 600 = 2-EDO multiple) tops N=15/17:
when adjacent steps are within a few ε, AM, GM, and HM of a triple
coincide inside ε, so the same triple counts as P, S, AND G, and
min(P,S) explodes for micro-cluster and near-equal-step scales
(mos001_coarse.jsonl: N=10 at g=1¢ scores 100 with G=117). Raw counts
stay honest in the archive; mos_report.py added a REPORT-layer guard
(exclude scales whose min step ≤ 4ε, factor printed).

**RESOLVED 2026-07-21 — the guard belongs in the scorer, and the right
invariant is per-triple, not per-scale.** Marcus's decision: a tempered
triple contributes to no count unless its own arithmetic and harmonic
means are distinguishable at ε, `|1200·log2(AM/HM)| ≥ ε`. Below that the
two mean conditions are one condition, so "proportional" asserts nothing
— the identical triple is equally "subcontrary". Equivalently a span
cutoff (58.8¢ at ε=0.5, 117.7¢ at ε=2, 186.1¢ at ε=5). Three weaker rules
were measured and rejected over the coarse sweep × 4 ε: discounting
also-geometric triples fails (narrow triples match P and S but not G
unless the middle happens to sit near the cents-midpoint); discounting
triples labelled both P and S fails at ε=0.5 on a knife edge (triple
0-2-3¢ has AM and HM 0.0013¢ apart, so one condition lands inside ε and
the other outside and it scores as a *pure* proportional); a min-step
guard is a scale-shape prior and under-filters. The stake was concrete:
unguarded, a 1¢ generator is the global optimum of min(P,S) at every
cardinality N=5–10 at every ε — the reward hack the frozen verifier
exists to prevent. The guard is a no-op on the exact rational path, so
every hexany/eikosany result stands unchanged. Re-ranked fine sweep:
LOG.md MOS-003. Residual honest limitation: cluster scales whose triples
DO resolve (six notes inside 150¢) still score; excluding those is a
scale-shape prior and belongs in the search/archive layer, not the
verifier.

**2026-07-21 — The analyzer silently discards every octave-wrapping triad
it finds.** First execution of the real `_analyzeProportionalTriads`
under test (tests/test_tuning) reported (1,2) for the 1-3-5-7 hexany
where the search loop provably finds (2,2). Cause, read and then
confirmed by prediction: the loop's wrap machinery (octave factors, j up
to npo+1) deliberately catches triads spanning the octave boundary, but
stored triads keep UNWRAPPED indices, and the post-loop NPO-map filter
(TuningImp.cpp:849–858) looks those up in a map keyed 0..npo-1 — so
every wrapped triad is dropped before reaching the UI lists. Half of the
hexany's reported majors and half the harmonic segment's (8→4)
disappear this way. The corrected mirror predicted hexany 1-3-5-9 =
(1,2) before the C++ test ran; confirmed, and then corpus-confirmed on
all 70 hexanies + 15 MOS scales with 0 mismatches
(results/crossval002.json). Wilson's proportional-triad concept has no
reason to exclude wrap triads, so this looks like a bug rather than a
choice; fixing it is a UI-visible behavior change and is Marcus's call —
the receipts here are the regression baseline either way.

**DECIDED 2026-07-21 — not fixing now (Marcus): no UI changes to Wilsonic
at this time.** Recorded as a known bug that is deliberately deferred, NOT
as intended behavior — the search loop's own wrap machinery (octave
factors, j to npo+1) exists precisely to find these triads, so the
original intent included them; only the post-loop NPO-map lookup discards
them. Additional reading done at decision time, which reduces the eventual
fix's risk: both UI consumers already handle unwrapped indices correctly,
because both convert degree → MIDI note (`nn60 + degree`) and go through
the 128-note tuning table rather than indexing the npo array — the
keyboard (WilsonicMidiKeyboardComponent+paint.cpp:176, which already
range-checks against numMidiNotes) and the pitch wheel
(TuningRendererComponent.cpp:165, via microtoneAtNoteNumber →
getPitchValue01, so an octave-up degree lands at the correct angle). So
whenever this is revisited, the change is contained to the filter
(map the pitch class `d % npo`, re-apply the octave offset) and touches no
rendering code. The 46 characterization checks in tests/test_tuning stay
as the regression baseline, and they now pin the buggy behavior
deliberately rather than incidentally.
[Fixed 2026-12-18 in PR #150 (issue #117), in the filter only as described
here. See 2026-12-18.]

**2026-07-20 — Every hexany sits exactly on the P = S diagonal (anchored
convention).** All 68 six-note hexanies from odd seeds ≤ 15 score P = S
*exactly* under middle-anchored scoring (results/hex001.jsonl, scorer
0.1.0, commit 277eb519). This is stronger than the plan §1.3 hypothesis
("CPS structures should sit NEAR the P = S diagonal") and is almost
certainly a theorem: a hexany is inversionally symmetric as a pitch-class
set (CPS(n,k) inverts to CPS(n,n−k) times a constant; for the hexany
k = n−k = 2), and the anchored scorer commutes exactly with inversion
(test_004b), so P = S follows structurally. The two-octave-window scorer
breaks this symmetry through its [1,4) boundary (e.g. 1-3-9-15 scores
(13,11) there vs (9,9) anchored) — which is evidence the window's P≠S
scatter for CPS is measurement noise, not signal. Worth proving formally;
also predicts eikosany (CPS(6,3), self-inverse) lands exactly on the
diagonal, testable in Phase 3.

**2026-07-20 — The plugin's triad badges understate scales' triad content
by ~4×, with a register-dependent tolerance.** Bit-exact mirroring of
`_analyzeProportionalTriads` (TuningImp.cpp:782–857) against the exact
scorer shows the analyzer reports (2,2) for the 1-3-5-7 hexany where the
true class counts are (8,8); zero of 70 hexanies agree
(results/crossval001.json, link2). Three causes, each now quantified: the
9/8–4/3 interval filter (by design — only compact triads get UI badges),
the one-octave+wrap search domain, and a tolerance of 0.0005 in absolute
linear frequency, which is 0.865¢ for triads rooted at 1/1 but only
0.433¢ near the octave — the plugin is twice as strict at the top of the
octave as the bottom, which nothing in the music theory motivates. None
of this affects the plugin's sound; it affects which triads get drawn.
If the C++ ever gets revised toward the exact scorer's semantics, the
receipt chain here is the regression baseline.
[The tolerance became 0.865¢ at every register in PR #61 (issue #12), and
the wrap-drop was fixed in PR #150; the mirror follows both since
2026-12-18.]

**2026-07-20 — 9-bearing seed sets outrank 1-3-5-7, via geometric
freebies.** The hexany sweep's top scorers are 1-3-5-9 and 1-3-9-15
(P=S=9, and G=4 each) vs 1-3-5-7's P=S=8, G=0. Seeds containing {1,3,9}
(a geometric progression) put products in geometric chains, which buys
both extra arithmetic coincidences and four geometric triads. The metric
currently ignores G in the loss; if the ear check (HEX-002, pending
Marcus) says 1-3-5-7 still sounds richer than 1-3-5-9, that is direct
felt-sense evidence about whether geometric-chain scales overcount as
"proportional-rich" — exactly the loss-function alignment question
Phase 1 exists to answer. Playable files: results/scl/hex_1-3-5-9.scl,
hex_1-3-9-15.scl, hex_1-3-5-7.scl.

**2026-07-21 — EAR CHECK PASSED: the classifier is validated, the
aggregator is not.** Marcus, on decades of listening: proportional and
subcontrary triads audibly "lock in", and the CPS sets this harness
surfaced are exactly the aesthetic he listens for. That validates the
things the scorer *measures* — the triad definitions, frequency-space
means, and the tolerance regime — which is the gate plan §HEX-002 set
before any agent loop was allowed to matter. It does NOT validate
min(P, S): asked directly, he wants P-heavy AND S-heavy AND G-heavy
scales equally, and a balance loss actively penalizes the first two. The
classic pentadekany at (70,27) scores 27 under min(P,S) and would lose to
a mediocre balanced scale at (30,30). Consequence: min(P,S) is demoted
from "the loss" to one lens among several; the MAP-Elites balance axis
(strong_P / skew_P / near_P / diagonal / near_S / …) becomes the
reporting contract, with per-bucket winners under min(P,S), P+S+G, P, S,
and G. Marcus's own eikosany {1,45,135,225,19,377} remains a puzzle: he
still loves it at 22 against the classic's 77, and has no alternative
axis to propose for it yet — the honest position is that both can be
true and the metric is incomplete rather than wrong. Counterweight worth
recording: he reports that MOS scales he likes have rarely scored badly
here, so the metric does track something real.

**2026-07-21 — Triads must fit within an octave (scorer v1.1.0).** Marcus:
1:2:3 is arithmetically proportional but spans an octave and a fifth, and
is not the sonority in question. The scorer now counts only triads whose
outer ratio c/a ≤ 2/1. Chosen over the plugin's other restriction — the
9/8..4/3 band on the third — because the span limit commutes with
inversion (c/a is untouched by it) while the band constrains only the
LOWER interval and therefore does not: measured, the self-inverse
eikosany scores (20,29) under the band, breaking a diagonal that is
structurally exact. That asymmetry is a third distinct defect in the
plugin analyzer, alongside the wrap-drop and the register-dependent
tolerance (issue #12). Verified for the span limit: exact self-duality (0
failures / 40 hexanies) and exact transposition invariance both survive.
Costs ~25-30% of counted triads and re-ranks materially — only 2/68
hexany positions keep their order, and 1-3-5-7 slips from 3rd to 4th
behind 1-3-7-9. Unexpected bonus: the span limit repairs the window
convention's duality failure for P and S (segment 8..16 now swaps exactly,
(36,6) → (6,36)); G still does not swap, and the window remains
non-transposition-invariant, so anchored stays primary.

**2026-09-29 — EPS-TIER-001: a 12-ET-sized epsilon ranks different
scales, and at the 7-limit tier it mostly rewards near-duplicate
pitches.** I scored every MOS (1¢ generator grid, N = 5..22, 3006 rows)
and all 70 HEX-001 hexanies on the cents path at three tiers derived from
12-EDO: LOCK 2¢ (scorer default), ET5 14.86¢ (0-4-7 against 4:5:6's
arithmetic mean, ET-001's cultural epsilon) and ET7 32.01¢ (7-10-12
against 6:7:8). Against the predictions committed before the run
(epstier001.py docstring): E1 kept, P = S for every MOS and hexany at
every tier. E2 kept, the degeneracy guard drops 20.9%, 27.6% and 33.3% of
labelled triples. E3 refuted in both halves, since 12-EDO at N = 12 is
already 5th of 35 at LOCK (its P = 12 comes from 2:3:4-type chords that
lock at the fifth's 1.96¢ error) and only 4th at ET5, then falls to 24th
at ET7. E4 kept strongly, the median Spearman ρ of P across generators is
0.155 for LOCK vs ET5 and 0.141 for LOCK vs ET7, so the loose tiers rank
generators almost independently of the lock tier. E5 mostly kept: the
LOCK rail reproduces exact P and S for all 70 hexanies (one set,
5-7-9-11, gains two near-geometric triples within 2¢ that the exact test
rejects), and 33/70 hexanies gain triads at ET5, just under the predicted
half, rising to 59/70 at ET7; classic 1-3-5-7 is unchanged at ET5 and
goes (6,6) → (11,11) at ET7. The unexpected result is where the winners
sit. At LOCK none of the 18 per-N winners has a scale step smaller than
ε. At ET5, 8 of 18 do, and at ET7, 16 of 18 do, mostly generators near
481¢ and 241¢ whose MOS is a 5-EDO with 5¢ doubled pitches. A single
chord gets counted once per near-duplicate, and the existing guard misses
it because it only checks the outer tones' AM–HM separation. So a
12-ET-calibrated tier is usable only with a second guard that collapses
pitches closer than ε (report-layer filter first; a scorer rule would need
a G-003-style unfreeze). Artifacts: results/epstier001.jsonl,
results/epstier001_summary.json.
