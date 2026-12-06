# Current status of btc-decision-engine (baseline, ENG-000)

Basis date: 2026-12-05 (roadmap snapshot). Evidence collected 2026-12-06 between 00:25 and 00:27 UTC by commands run on the owner's machine. Author: the AI assistant, who also wrote most of the code and tests, so this is not an independent review. Nothing here is validated for trading.

**خلاصهٔ فارسی:** این سند وضعیت واقعی مخزن را در commit 702dc09 ثبت می‌کند. هیچ ادعای اعتبار معاملاتی ندارد و هر چیزی که با خروجی دستور تأیید نشده برچسب NOT VERIFIED دارد.

## 1. Snapshot
| Item | Value | Evidence |
|---|---|---|
| main commit | 702dc09c9ea72bce8469d0c7d5c6e1a6b767c926 (merge of PR #5, 2026-11-27) | E-01 |
| local checkout | branch main, equal to origin/main, working tree clean | E-01 |
| open pull requests | 0 | E-04 |
| branch protection of main | protected = false | E-02 |
| repository rulesets | the public API returned 0 items (this is not proof that none exist) | E-03 |
| GitHub Actions | the last 8 runs (alerts, trend-daily) all succeeded, up to 2026-12-05 23:10 UTC; a green run proves only that the job ran | E-05 |
| tests, clean environment | 170 passed (Python 3.13.7; installed set identical to requirements-lock.txt) | E-06, E-07 |
| CI that runs the tests | none: no workflow mentions pytest | E-08 |

## 2. Inventory (line counts at 702dc09; roles are the roadmap's description and were not re-read here)
| File | Lines | Role |
|---|---|---|
| src/data.py | 144 | candles and derivative snapshot (Binance USD-M) |
| src/validation.py | 97 | OHLCV validation |
| src/engine.py | 205 | indicators, market structure, legacy analyze() |
| src/assessment.py | 121 | data, market and directional assessments |
| src/decision.py | 109 | decide(): combines the assessments |
| src/planning.py | 83 | entry, stop, target, cost estimate |
| src/risk_calc.py | 67 | estimated position size (not executable) |
| src/journal.py | 137 | SQLite journal, input fingerprint |
| src/outcomes.py | 146 | paper outcome evaluator |
| src/scheduler.py | 32 | fetch, decide, journal, outcome cycle |
| src/config.py | 17 | configuration |
| app.py, panel.py | 154, 136 | Streamlit UI and read-only panel |
| scripts/ | alerts.py 414, forward.py 78, source_check.py 92, trend_common.py 83, trend_notify.py 202, trend_state.py 127 | alerts, forward tracker, daily trend alert |
| vendor/trend-setup/trendsetup.py | 294 | pinned lab rule (see vendor/trend-setup/PINNED.md) |
| tests/ | 14 files, 1,644 lines | synthetic tests written by the same author as the code |
src/ totals 1,158 lines. There is no test file named for scheduler or config; whether other tests cover src/scheduler.py is NOT VERIFIED.

## 3. Verified in this baseline (by command output; see EVIDENCE_LEDGER.md)
- main commit, clean tree, no open PRs, protected = false, last 8 Actions runs succeeded.
- A clean clone of 702dc09 installed from requirements-lock.txt reproduces the lock exactly and passes 170 tests.
- No workflow runs the tests.
- analyze() is defined once (src/engine.py:92); no other occurrence in src/, app.py, panel.py, scripts/ (tests not searched).
- The funding conditions (src/assessment.py:92 and :102; src/engine.py:114 and :121) and the order-book imbalance conditions (src/assessment.py:91 and :101; src/engine.py:113 and :120) are present in the direction condition lists. A funding value strictly between -0.0005 and 0.0005 satisfies both funding conditions. Which list each line belongs to is verified in section 3a.

## 3a. Verified after the first draft (2026-12-06)
- src/assessment.py lines 78 to 112 were read. In assess_direction, lines 91 and 92 (order book imbalance above 0.10; funding below 0.0005) are inside bull_checks and lines 101 and 102 (imbalance below -0.10; funding above -0.0005) are inside bear_checks. A funding value inside the band therefore adds one to both counts (D-009). The status rule seen there: BULLISH when bull >= 6 and bear <= 2; BEARISH when bear >= 6 and bull <= 2. The lines after 112 were not shown.
- src/scheduler.py was read in full. run_once() has no error handling around load() and decide(); the docstring states that nothing is stored when fetching or validation raises, so a raising fetch leaves no journal record. The returned dict has an error field taken from the decision result, so a decision that carries an error is stored like any other. decide() was not read for this; callers (for example scripts/forward.py) were not read.

## 4. Carried from other documents and NOT VERIFIED here
- The program places no orders and keeps executable = False (README and roadmap).
- README states that no backtest, walk-forward or paper evidence exists.
- input_fingerprint() (src/journal.py:63) hashes only the last candle timestamps and derivative values, not the full OHLCV (roadmap claim).
- scheduler.run_once() failure behaviour: partly verified, see section 3a.
- ADX has not been checked against an independent Wilder reference (D-008, TASK_CHECKLIST).
- The "170 passed" of 2026-12-01 from the owner's terminal, and seven reviews and audits named in the roadmap.

## 5. Stale control documents found
- ARCHITECTURE_SPEC.md: dated 2026-11-11, status "PROPOSED - NOT IMPLEMENTED".
- MASTER_STATUS.md: last updated 2026-11-11.
- TASK_CHECKLIST.md: 23 checked, 49 unchecked; some unchecked items have related code or tests (not verified item by item).
- DECISION_LOG.md: D-011 (line 53) says app.py is not yet switched to decide(); D-012 (line 60) says it is. D-018 to D-021 (lines 108, 112, 116, 120) are PROPOSED although PRs #1, #3, #4 and #5 are merged.
Each is corrected by a dated addendum in this pull request; original text is not deleted.

## 6. Not in this repository
- Results of the local research folder (STRAT-R1, STRAT-R2, STRAT-C1): see OPEN_DECISIONS OD-13.
- btc-signal-lab (separate; this repository does not change it).
- Account snapshots and the roadmap file itself (OD-12).

## 7. Scope of this pull request
Documentation only: no change to signal logic, strategy, risk, adapters, workflows or execution. ENG-020 and later stages wait for the owner's approval.

## 8. Update 2026-12-06 (after pull requests #6 and #7)
main is now 7746cf75118a218584b23337c797ed79994f0e35; only documents changed since 702dc09. The stage report is docs/ENG-000_REPORT_2026-12-06.md and the Telegram inventory is docs/TELEGRAM_PATHS_AND_FREEZE.md. Section 1 above still describes 702dc09.
