# ENG-020 execution record (2026-12-22)

Status: IMPLEMENTED on branch feat/eng-020-correctness-2026-12-22; not merged; no independent review yet.
Authority: the owner's instruction in the working conversation of 2026-12-22. This is a record of that instruction, not something observed in GitHub.
Numbering: identifiers start at D-028, E-80 and OD-40 so that they cannot collide with pull request 10 (E-67 to E-74, OD-37 to OD-39). The shared control documents (DECISION_LOG, EVIDENCE_LEDGER, OPEN_DECISIONS) are NOT edited here, to avoid merge conflicts with pull request 10; their consolidation is a separate documentation change after pull request 10 is resolved.
No profitability, prediction or statistical-advantage claim is made. All tests are synthetic and were written by the same assistant that wrote the code.

## 1. Baseline (VERIFIED by command output on 2026-12-22)
main = d9f0df7f31abad8ce71e2384897eb41ee03e78b8; tests 363 passed before any change; the branch feat/eng-020-correctness-2026-12-17 was identical to main (empty) and was not used; pull request 10 is a draft documentation pull request and was not touched.
Call sites found with git grep and AST scans: analyze() is defined once (src/engine.py) and referenced nowhere else; app.py, panel.py and src/scheduler.py import decide(); assess_direction is called only by src/decision.py. app.py and panel.py only DISPLAY funding and order book values.

## 2. D-028 - D-009 funding_rate no longer votes
Before: bull_checks held "funding_rate < 0.0005" and bear_checks "funding_rate > -0.0005" in src/assessment.py, so a funding value strictly between -0.0005 and 0.0005 added one point to both sides.
Decision: no independent, approved research contract defines funding thresholds, so funding is informational only. It is reported under "informational" (None when missing or not finite). No threshold was chosen or tuned.
Tests: tests/test_direction_inputs.py (13 funding values x 3 situations; one observation cannot vote for both sides; information reporting; and a property test over 4,860 combinations that the new rule never gives a label the old rule would not have given).
Commit: c4ad81b.

## 3. D-029 - D-010 a single order book snapshot no longer votes
Before: "order book imbalance > 0.10" and "< -0.10" voted in assess_direction from one REST snapshot with no history, freshness or continuity proof.
Decision: informational only ("informational"); no new data collection was built.
Behaviour consequence (explicit): the label rule is numerically unchanged (at least 6 for one side, at most 2 for the other), but only six checks remain per side, so a label now needs ALL six price, trend and structure checks of one side. This is stricter. By the property test the new rule never creates a label the old rule would not have given; it can turn former labels into NEUTRAL, so the v0.3 forward tracker may see fewer setups. A threshold for the reduced evidence set must come from the research gate (OD-40).
Tests: tests/test_direction_inputs.py (15 imbalance values x 3 situations, five of six checks plus a strong snapshot is not directional, snapshots cannot flip a label, missing or invalid derivatives do not break the direction). tests/test_assessment.py: two expectations changed from 8 to 6 on purpose (the number of voting checks).
Commit: 0ffe069.

## 4. D-030 - D-011 one decision path
Before: src/engine.py still defined the legacy analyze() with its own copy of the rule (including the funding and imbalance votes). Nothing called it.
Decision: removed (evidence: global reference scan before deletion; the script stops if any reference exists). decide() is the only decision path.
Tests: tests/test_single_decision_path.py (no reference to analyze, app.py, panel.py and src/scheduler.py import decide, no decision file compares funding or order book values, and the detector itself is tested).
Commit: cd9d106.

## 5. D-031 - D-008 independent Wilder reference (engine aligned after review)
Reference: pure Python, Wilder original definitions (first smoothed value = mean of the first period values), verified by a hand-computed period-2 example. Expected values never come from src.engine.
First version of this branch kept the old formulas (smoothing seeded with the first observation) and accepted a known difference; the independent review rejected that, correctly. src/engine.py now computes RSI, ATR, +DM, -DM, +DI, -DI, DX and ADX with wilder_components(); EMA is unchanged.
Convention: changes start at index 1; first defined index is 14 for RSI, ATR, DI and DX and 27 for ADX (one bar later for ATR and ADX than before). With valid inputs and no directional movement DX is 0 (section 11).
Tests: every intermediate series equals the reference at every index on 8 synthetic fixtures; the hand example; exact first indices; warm-up boundaries; missing input; no look-ahead; the comparison detects the previous seeding.
Behaviour: indicator values differ from the previous version, most in early rows, so a decision close to a threshold can differ. This was not measured on real market data. No threshold was changed and nothing here shows profitability.

## 6. Open items created by this work
| ID | Question | Proposal (not decided) | Decider |
|---|---|---|---|
| OD-40 | Thresholds for the reduced evidence set (6 checks per side) | keep 6 and 2 (stricter) until the research gate defines a rule | Owner and Lab |
| OD-41 | ADX without directional movement | resolved: DX is 0 with valid inputs (section 11) | - |
| OD-42 | Wilder seed convention | resolved: the engine follows the Wilder reference (section 5) | - |
| OD-43 | Consolidating this record into DECISION_LOG, EVIDENCE_LEDGER and OPEN_DECISIONS | after pull request 10 is resolved | Owner |

## 7. Tests (updated; earlier figures in this file are historical)
Command: python -m pytest -q. 363 passed before ENG-020; 488 on bf4943a; 672 on d61c908 (CI jobs for Python 3.12, 3.13 and 3.14 each reported 672 passed, read from the job logs); 704 passed after the adapter change (owner machine).
Commits up to this record update:
646a6b7 ENG-020 review: funding and order book are optional in the adapter and the screens too
d61c908 ENG-020 review: narrow the claims, scan the whole repository, update the execution record
72c1cea ENG-020 review: RSI, ATR, DMI and ADX follow the Wilder reference exactly (EMA unchanged)
438185e ENG-020 review: funding_rate and book_imbalance are optional information and cannot block a decision
bf4943a ENG-020: execution record (findings, decisions, measured Wilder differences, limits)
3e68240 ENG-020 D-008: independent Wilder reference tests (hand-computed example, edge states, warm-up, no look-ahead); engine formulas unchanged
cd9d106 ENG-020 D-011: remove the unused legacy analyze(); decide() is the only decision path (tests)
0ffe069 ENG-020 D-010: a single order book snapshot no longer votes (informational only), with regression tests
c4ad81b ENG-020 D-009: funding_rate no longer votes (informational only), with regression tests

## 8. Protected paths
No file under scripts/, vendor/, .github/, src/contracts/ or docs/ALERT_RULES_v2.md and docs/TREND_ALERT_v1.md was changed; the alert-log branch and every historical record were not touched; no workflow was run; no message was sent. The live Telegram paths do not import src/ (earlier evidence E-35), so they are not affected by these changes.

## 9. Corrections after the independent review (2026-12-24)
The review (another AI, relayed by the owner) is data; each finding was checked against the code.
1. Confirmed: assess_data() still required funding_rate and book_imbalance, so these information-only values could stop a decision. Now mark_price and open_interest are required; funding_rate and book_imbalance give a warning and None. One existing expectation changed on purpose (the non-finite derivative example now uses open_interest). Tests run the real data gate inside decide(). Commit 438185e.
2. Confirmed: a known Wilder mismatch had been accepted. Fixed as in section 5. Commit 72c1cea.
3. Scope: the label property test is a finite grid, not a proof; the search for analyze now covers every python file and fails on references in runtime or configuration files (documents keep historical mentions).
The adapter question left open here is resolved in section 10.

## 10. Adapter and screens (commit 646a6b7)
src/data.py raised for a missing or non-finite funding rate and for any empty or invalid order book, so these information-only values could still stop a whole cycle. Now funding_rate is None when unusable; the order book fields are None when the request fails or the book is invalid (requests errors, API errors, ValueError; other exceptions still propagate). mark_price and open_interest are still required. app.py and panel.py show a dash for None.
Two existing expectations in tests/test_data.py changed on purpose (missing funding and empty book no longer raise).
Limit: the reason why a value was unavailable is not stored; only the warning that it was unavailable is part of the data assessment.

## 11. ADX without directional movement (D-032) and the directive of 2026-12-26
Authority: the owner's directive of 2026-12-26 in the working conversation (finish ENG-020, then ENG-030 to ENG-090 in order; technical decisions delegated; no merging, no orders, Telegram paths unchanged). This is a record of that directive, not something observed in GitHub.
Decision: with valid inputs and no directional movement, including a zero true range, +DI, -DI and DX are 0; missing or non-finite inputs stay undefined. Before, DX was undefined in this case and a flat opening window left ADX undefined for the whole frame.
Behaviour change: a valid flat market now has ADX 0, so decide() returns WAIT with market NOT_TRADEABLE instead of NO TRADE for insufficient indicator history. No entry is possible either way. tests/test_decision.py::test_real_flat_data_fails_closed_without_error was changed on purpose.
tests/test_adapter_optional.py compared input_fingerprint() with itself, which proved nothing; it now checks that a fingerprint can be computed with unavailable values. Complete hashing is ENG-040.
Tests after this change: 705 passed (owner machine); counts in section 7 belong to earlier rounds.
Commits: d02aba4, 7e9ab3e.
