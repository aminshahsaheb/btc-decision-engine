# Evidence ledger (baseline 702dc09)

Status: V = verified by command output on 2026-12-06 (run by the owner); C = carried from another document; N = NOT VERIFIED. Most V items were collected by commands whose text is in the AI session record, not in this repository.

| ID | Claim | Source | Status |
|---|---|---|---|
| E-01 | main = 702dc09c9ea72bce8469d0c7d5c6e1a6b767c926 (merge of PR #5, 2026-11-27); local HEAD equal; tree clean | git rev-parse and git status output | V |
| E-02 | main has protected = false | GitHub API branches/main, 2026-12-06 | V |
| E-03 | the public rulesets endpoint returned 0 items | GitHub API rulesets; visibility of rulesets to unauthenticated callers not verified | V (limited) |
| E-04 | no open pull requests | GitHub API pulls?state=open | V |
| E-05 | last 8 Actions runs of alerts and trend-daily succeeded, newest 2026-12-05 23:10 UTC | GitHub API actions/runs; success is not signal validity | V |
| E-06 | 170 tests passed from a clean clone at 702dc09, Python 3.13.7 | docs/BASELINE_TEST_REPORT_2026-12-05.md | V |
| E-07 | installed set equals requirements-lock.txt (39 packages) | same run, diff output empty | V |
| E-08 | no workflow mentions pytest | git grep pytest in .github, empty | V |
| E-09 | analyze defined at src/engine.py:92, no other occurrence in src, app.py, panel.py, scripts; tests not searched | git grep output | V (limited) |
| E-10 | in assess_direction (src/assessment.py): "funding below 0.0005" is line 92 inside bull_checks and "funding above -0.0005" is line 102 inside bear_checks, so a funding value strictly between -0.0005 and 0.0005 adds one to both the bullish and the bearish count; the same conditions are at src/engine.py:114 and :121 | src/assessment.py lines 78 to 112 read on 2026-12-06 (owner output); engine.py from git grep only | V (assessment.py); V (limited) (engine.py) |
| E-11 | in assess_direction: "order book imbalance > 0.10" is line 91 inside bull_checks and "order book imbalance < -0.10" is line 101 inside bear_checks (one of eight conditions each); same thresholds at src/engine.py:113 and :120; imbalance computed at src/data.py:129 to 135 | src/assessment.py lines read on 2026-12-06; others from git grep | V (assessment.py); V (limited) (others) |
| E-12 | input_fingerprint defined at src/journal.py:63; what it hashes is not verified here | git grep output | location V, content N |
| E-13 | src/scheduler.py was read in full on 2026-12-06 (owner output). run_once (line 10) calls load() and decide() with no try/except; its docstring says "If fetching or validation raises, nothing is stored (the error propagates)", so when load() raises no journal record is made. It returns a dict with label, candle_time, duplicate, analysis_id, evaluated and error (result.get("error")); this suggests decide() can return a result that carries an error, which is then saved like any decision. Whether decide() raises or returns an error for a given failure was not read, and callers such as scripts/forward.py were not read | src/scheduler.py | V (file); behaviour of decide() on errors N |
| E-14 | ARCHITECTURE_SPEC.md: 369 lines, dated 2026-11-11, status PROPOSED - NOT IMPLEMENTED | file head | V |
| E-15 | MASTER_STATUS.md: 61 lines, last updated 2026-11-11 | file head | V |
| E-16 | TASK_CHECKLIST.md: 95 lines, 23 checked, 49 unchecked | grep counts | V |
| E-17 | DECISION_LOG.md: D-011 status line 53 and D-012 status line 60 disagree | grep output | V |
| E-18 | D-018 to D-021 are PROPOSED (lines 108, 112, 116, 120) although PRs #1, #3, #4, #5 are merged (merge commits 84fdc11, c4dcbb1, 3381f16, 702dc09) | grep output and git log | V |
| E-19 | Binance futures answered 451 from a GitHub Actions run on 2026-11-15 and from the owner's machine on 2026-11-12; spot, OKX, Coinbase and Kraken answered 200 from Actions on 2026-11-15 | Actions log and terminal output in the session; workflow alert-plumbing-test.yml can repeat the check | V when observed; current status N |
| E-20 | median Binance BTCUSDT funding 7.7e-5 per 8 h, 2021-01 to 2026-09-22 | local research folder output | V (not in repository) |
| E-21 | local results: STRAT-R1 4 lines and STRAT-R2 6 hypotheses failed on development data; control STRAT-C1: negative control passed, positive control 93 of 100 (95 required), label BLIND | local research folder (results/VERDICT files) | V (not in repository) |
| E-22 | seven reviews and audits named in the roadmap, "170 passed" of 2026-12-01, Nobitex API facts, OI history limited to about 30 days | roadmap | N |
