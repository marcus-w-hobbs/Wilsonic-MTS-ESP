# Verification ledger — what is grounded, and how hard

Every claim the harness relies on, graded by receipt strength. Nothing on
this list is allowed to silently upgrade itself; a claim moves up only
when the artifact in its row exists.

Grades, weakest to strongest:
- **READ** — line-cited code reading. No execution. Can be wrong.
- **SIMULATED** — algorithm re-derived from source text and run in Python;
  never compared against executing C++.
- **EXECUTED** — the real compiled C++ ran and its output is recorded.
- **BIT-EXACT** — real C++ output matches the Python mirror at the
  IEEE-754 bit level (crossval001.py exits nonzero on any mismatch).

## Grounded claims

| Claim | Grade | Receipt |
|---|---|---|
| Float octave reduction is half-open [1,2); 2.0f→1.0f; boundary neighbors behave as documented | **BIT-EXACT** | cpp_receipts float_reduce cases ↔ cpp_mirror; results/crossval001.json link1 (27/27, 2026-07-20) |
| Rational octave reduction uses exact Fraction math with FLOAT loop conditions | **BIT-EXACT** | cpp_receipts rational_reduce cases ↔ mirror |
| Boundary anomaly: rational (2²⁵−1)/2²⁴ reduces to 33554431/33554432 **< 1**, outside [1,2), because floatValue() rounds to 2.0f | **BIT-EXACT** | cpp_receipts r_boundary_2e25; pinned in tests/test_cpp_mirror.py |
| CPS tones are plain float products then float octave reduction; integer seeds ≤ these magnitudes give floats equal to the exact rationals | **BIT-EXACT** | cpp_receipts cps_product_reduce cases (incl. non-integer seeds 1.3×2.6) |
| CPS multiplies tones in shortDescriptionText string-sort order (irrelevant for k=2, order-sensitive for k≥3) | READ | CPSTuningBase.h:100–104, CPSTuningBase.cpp:104 |
| CPS never uniquifies (duplicates kept); pipeline is octaveReduce → sort → uniquify | READ | CPSTuningBase.cpp:18; TuningImp.cpp:507–518 |
| uniquify() dedups on exact float via map; last-in-array wins ties | READ | MicrotoneArray.cpp:434–455 |
| Brun level→cardinality = scale-tree zigzag denominators (fifth: 1,2,3,5,7,12,17,29,41,53, levels 0–9) | **EXECUTED** | tests/test_tuning testBrunZigzag runs the real Brun::brun/brunArray; crossval002 float32-faithful re-derivation agrees |
| MOS degrees built in log space, p = degree·g mod 1, murchana 0 default | **EXECUTED (1 ulp)** | real Brun instances via tests/research_cli vs float32 simulation: 15 scales, every degree within 1 ulp (libm pow is the only slack); results/crossval002.json |
| Plugin triad analyzer semantics: search loop (0.865¢ tolerance via log2f since PR #61, 9/8–4/3 filter, one-octave+wrap domain, wrapped-index dedup) PLUS a post-loop NPO-map transform that, since PR #150 (issue #117), keeps octave-wrapping triads with unwrapped indices. Before PR #150 that filter DROPPED every octave-wrapping triad; before PR #61 the tolerance was 0.0005 in linear frequency. The mirror reproduces both historical stages behind explicit arguments | **EXECUTED** | real analyzer runs in tests/test_tuning (145 checks on PR #150; 46 at first execution, when the mirror was corrected — see FINDINGS.md 2026-07-21 and 2026-12-18). Corrected mirror predicted hexany 1-3-5-9 = (1,2) under the wrap-drop before the C++ ran; confirmed. Its loop-level prediction (2,2) is what PR #150 reports |
| Mirror ↔ real analyzer agreement at corpus scale | **EXECUTED** | crossval002: 70 hexanies bit-exact scales + equal counts, 15 MOS scales ≤1 ulp + equal counts, 0 mismatches (2026-07-21; rerun 2026-12-18 against PR #150's analyzer, 0 mismatches, PROVISIONAL until #150 merges — the stale mirror had 34) |
| Geometric triads (PR #59): mirror ↔ real analyzer agreement on P, S AND G; CPS reports G > 0 only when the seeds have a duplicated product (1-3-5-15 and 3-5-9-15 → G = 2 each since PR #150; before it 1-3-5-15 was wrap-dropped to 0); 12-ET 12, 6-ET 2, Pythagorean 12-note MOS 7 (10, 2, 6 before PR #150) | **EXECUTED** | crossval003: 70 hexanies bit-exact scales, 15 MOS + 6 ET-as-MOS at 0 ulp, 0 count mismatches (2026-10-17; rerun 2026-12-18 against PR #150's analyzer, 0 mismatches, PROVISIONAL until #150 merges — the stale mirror had 49; results/crossval003.json) |
| MicrotoneArray octaveReduce → sort → uniquify pipeline (incl. dup-keeping before uniquify) | **EXECUTED** | tests/test_tuning testMicrotoneArrayPipeline runs the real MicrotoneArray.cpp |
| Plugin analyzer undercounts vs exact scorer: hexany 1-3-5-7 reports (2,2) since PR #150 ((1,2) before) vs exact (6,6) anchored under scorer v1.1.0; attribution: wrap-drop (1,2), gone since PR #150 → plugin (2,2) → no interval filter (4,2) → domain/dedup → exact. Plugin equals the exact window counts on 3/70 hexanies | EXECUTED | results/crossval001.json link2 (plugin/wrapdrop/legacy/no-filter columns), all 70 hexanies + segment |
| Analyzer tolerance is 0.865¢ at every register since PR #61 (issue #12); before it, 0.0005 in linear frequency was 0.865¢ at f=1 vs 0.433¢ at f≈2. In this corpus the change moved one scale (Pythagorean MOS level 7, P 1 → 2) and no hexany | EXECUTED | crossval001 tolerance_register_table (legacy) and cents_tolerance_register_table (arithmetic); mirror ↔ real C++ agreement in crossval002/003 (2026-12-18) |
| Scorer conventions (duality, transposition variance/invariance) | EXECUTED | tests/test_scorer.py goldens; TRIAD-004a/b/c |
| Anchored is exactly self-dual and transposition-invariant; window is neither | **EXECUTED** | tests/test_scorer.py; both window counterexamples frozen as goldens (segment 8..16, hexany×3). Decision 1, 2026-07-21 |
| ε-degeneracy guard: below the AM/HM separation threshold a tempered triple cannot be resolved as proportional vs subcontrary; unguarded, a 1¢ generator is the global optimum of min(P,S) for N=5–10 at every ε | **EXECUTED** | probe over mos001_coarse.jsonl × 4 ε (3 rejected alternatives measured, LOG.md decision 2); span thresholds + micro-generator collapse frozen in tests/test_scorer.py; re-ranked results/mos001_fine.jsonl |
| Scorer freeze enforcement actually fires | **EXECUTED** | check_freeze.sh verified in BOTH directions: A passes clean / fails tampered; B passes 3 real commits / catches a marked commit touching scorer.py in a throwaway clone (LOG.md decision 3) |

## Known gaps (do not treat these as grounded)

1. **libm-dependent paths (pow, log2f, exp2f) cannot be mirrored
   bit-exactly** — cents↔frequency conversions compare within 1 ulp /
   epsilon, never bit equality (observed max deviation in crossval002:
   1 ulp). Since PR #61 the analyzer's tolerance goes through log2f. The
   mirror calls the platform libm's log2f through ctypes, so on one machine
   it uses the same function as research_cli, but macOS, glibc and the
   Windows CRT can differ by 1 ulp, so a count could differ between
   platforms for a mean within about 1e-7 cents of the 0.865-cent edge.
2. ~~**Repo CLAUDE.md misstates the analyzer tolerance space**~~ —
   **CLOSED 2026-07-21.** Marcus approved the correction; all three
   mentions in CLAUDE.md now state that 0.0005 is an absolute difference
   in linear frequency (not unit pitch space), with the register
   dependence (0.865¢ at f=1 vs 0.433¢ near the octave) and a pointer to
   the crossval001 tolerance_register_table that measured it.
3. **Stub caveat:** the test binaries compile real Source files against
   stub headers (tests/JuceHeader.h, tests/WilsonicAppSkin.h — inert
   scaffolding: assertions, locks, string formatting, UI geometry).
   AffineTransform is identity under stub, so Gral DISPLAY coordinates
   computed in tests are meaningless and never asserted. Makefile `cmp`
   proves copied sources are byte-identical; paint bodies are tests-only
   no-ops (tests/paint_stubs.cpp) since the real ones live in
   TuningImp+paint.cpp / Brun+Paint.cpp and need JUCE Graphics.
4. **CPS classes (CPSTuningBase, CPS_4_2, …) still not compiled under
   test** — the CPS product chain is replicated (two-seed float product,
   validated bit-exact vs Microtone path) but CPSTuningBase.cpp itself
   has UI/subset dependencies. Next candidate for the same treatment.
5. **uniquify float-key tie-breaking (last-in-array wins)** exercised
   only implicitly; no dedicated golden yet.
