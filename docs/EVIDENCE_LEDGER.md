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
| E-23 | since baseline 702dc09: 4 commits, 10 files, all documentation; no file under src, scripts, tests, vendor, .github or requirements changed | git log and git diff --name-only, 2026-12-06 | V |
| E-24 | pull requests #1 to #7 are all merged; none open; #6 merged 2026-12-06 00:34 UTC, #7 merged 2026-12-06 05:38 UTC | GitHub API pulls?state=all | V |
| E-25 | all 10 branches are unprotected: alert-log, main and eight working branches; seven working branches are merged | GitHub API branches | V |
| E-26 | branch docs/product-page-scheduler-note-2026-11-21 exists and no pull request among #1 to #7 comes from it; whether its content is in main was not checked | GitHub API pulls and branches | V (limited) |
| E-27 | four workflows are active: alert-plumbing-test, alerts, source-check, trend-daily | GitHub API actions/workflows | V |
| E-28 | triggers: alerts.yml has schedule (line 3, cron on line 4 "5 * * * *") and workflow_dispatch (line 5); trend-daily.yml has workflow_dispatch (line 3) and schedule (line 4, cron on line 5 "15 0 * * *"); alert-plumbing-test.yml and source-check.yml have only workflow_dispatch (line 3); no workflow has a push or pull_request trigger | git grep output of 2026-12-06 | V |
| E-29 | Telegram secrets are referenced in all four workflows; direct requests to api.telegram.org exist in scripts/alerts.py:205, scripts/source_check.py:82 and alert-plumbing-test.yml:23 | git grep | V |
| E-30 | 10 runs of `alerts` between 2026-12-02 08:48 UTC and 2026-12-06 16:58 UTC; gaps from about 6 h to 26 h 31 min; two gaps above 20 h | GitHub API actions/runs (last 15 runs of all workflows) | V |
| E-31 | tests mention Telegram or urlopen only in tests/test_alerts_v2.py lines 134 to 162, where urlopen is replaced by a fake; the search pattern was narrow | git grep | V (limited) |
| E-32 | the last 15 Actions runs are all scheduled events and all succeeded; no manual dispatch among them | GitHub API actions/runs | V |
| E-33 | alert-log branch last commit 2026-12-06 07:34:59 UTC | GitHub API branches/alert-log | V |
| E-34 | trend-daily runs among the last 15: 2026-12-01, 12-02, 12-04, 12-05, 12-06; none dated 12-03 | GitHub API actions/runs | V (limited) |
| E-35 | import search (line-start import statements of src, alerts, trend_common, trend_state, trend_notify, source_check in scripts, app.py, panel.py): scripts/trend_notify.py:12 "import alerts as al"; scripts/trend_notify.py:13 and scripts/trend_state.py:14 "import trend_common as tc"; app.py and panel.py import from src (data, decision, engine; app.py also journal; panel.py also risk_calc); scripts/forward.py imports from src (outcomes, scheduler); no line in scripts/alerts.py, scripts/source_check.py or the trend scripts imports from src; not covered: dynamic imports, tests, a bare "import src" line | git grep output of 2026-12-06 | V (limited) |
| E-36 | src/decision.py: when data is not valid, decide() returns direction status NEUTRAL with reason "not assessed" (helper _direction_not_assessed); the contract uses NOT_ASSESSED for that case | src/decision.py read on 2026-12-07 (owner output) | V |
| E-37 | src/validation.py: validate_ohlcv converts times with pd.to_datetime(utc=True), so a naive timestamp is read as UTC without an error; supported timeframes are 15m, 15min, 1h and 4h; the age check uses the local clock when now is not given | src/validation.py read on 2026-12-07 | V |
| E-38 | src/decision.py: decide() catches every exception and returns a NO TRADE result with an error string; src/scheduler.py run_once() saves the result it gets (the returned dict carries "error"), so an internal error can be stored as a decision record; save_analysis was not read | src/decision.py and src/scheduler.py | V (limited) |
| E-39 | pull request #8 is merged: 2 commits, 6 files changed, 154 additions, 0 deletions, no reviews; main is d0977a1bc59aab0ba3622bb36d627ad559b7a3e6 | GitHub page and API 2026-12-07 | V |
