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

## 5. D-031 - D-008 independent Wilder reference (no formula changed)
Reference: pure Python, Wilder original definitions (first smoothed value = mean of the first period values). It is verified by a hand-computed period-2 example (TR, +DM, -DM, ATR, +DI, -DI, DX, ADX, RSI) and by RSI edge states. Expected values never come from src.engine.
Finding: src.engine seeds its smoothing with the first observation (pandas ewm, adjust=False) and treats DM and TR at index 0 as observations, so the first valid rows differ from Wilder's: RSI at the same row, ATR and ADX one bar earlier (tested: within one bar). The difference decays by 13/14 per bar. Measured on the "wave" fixture (400 bars), absolute difference from the reference:

| row | RSI | ATR | ADX |
|---|---|---|---|
| 30 | 8.424e+00 | 1.558e+00 | 1.135e+01 |
| 60 | 4.067e-01 | 1.686e-01 | 1.260e+00 |
| 100 | 5.698e-02 | 8.700e-03 | 1.838e-01 |
| 220 | 6.690e-06 | 1.195e-06 | 8.128e-05 |
| 300 | 9.072e-09 | 3.181e-09 | 2.741e-07 |
| 399 | 2.402e-12 | 2.061e-12 | 2.562e-10 |

Decision (D-031): no formula change. At the minimum of 220 candles the engine uses, the difference is far below every decision threshold; correcting it would change only warm-up rows. Recorded as a convention difference (OD-42).
Not verified or not covered: +DM, -DM, +DI, -DI and DX are internal to indicators() and are not exposed, so they are checked only through ADX and through the reference itself; a flat series with no directional movement gives an undefined ADX (the engine then reports insufficient indicator history); EMA was not compared with Wilder on purpose.
Tests: tests/test_wilder_reference.py (8 fixtures, late rows, the decision row at 220 candles, first valid rows, short series, no look-ahead by prefix and by mutating future bars, validation boundaries).
Commit: 3e68240.

## 6. Open items created by this work
| ID | Question | Proposal (not decided) | Decider |
|---|---|---|---|
| OD-40 | Thresholds for the reduced evidence set (6 checks per side) | keep 6 and 2 (stricter) until the research gate defines a rule | Owner and Lab |
| OD-41 | ADX is undefined when there is no directional movement | document; decide separately whether it should be 0 | Owner |
| OD-42 | Wilder seed convention | accepted as is; align to the mean seed only if warm-up rows ever matter | Owner |
| OD-43 | Consolidating this record into DECISION_LOG, EVIDENCE_LEDGER and OPEN_DECISIONS | after pull request 10 is resolved | Owner |

## 7. Tests
Command: python -m pytest -q. Before: 363 passed. After the code commits: 488 passed. Clean-clone and CI results for the final commit are reported in the pull request description, because they depend on the final commit hash.
Commits of this branch:
3e68240 ENG-020 D-008: independent Wilder reference tests (hand-computed example, edge states, warm-up, no look-ahead); engine formulas unchanged
cd9d106 ENG-020 D-011: remove the unused legacy analyze(); decide() is the only decision path (tests)
0ffe069 ENG-020 D-010: a single order book snapshot no longer votes (informational only), with regression tests
c4ad81b ENG-020 D-009: funding_rate no longer votes (informational only), with regression tests

## 8. Protected paths
No file under scripts/, vendor/, .github/, src/contracts/ or docs/ALERT_RULES_v2.md and docs/TREND_ALERT_v1.md was changed; the alert-log branch and every historical record were not touched; no workflow was run; no message was sent. The live Telegram paths do not import src/ (earlier evidence E-35), so they are not affected by these changes.
