# Decision Log

## D-001 — Version isolation
Decision: Develop v0.3 independently.
Reason: Protect the existing v0.2 implementation.
Status: ACTIVE

## D-002 — Closed candles only
Decision: Do not use an unfinished candle for a decision.
Status: ACTIVE

## D-003 — Fail closed
Decision: Reject invalid, stale, incomplete, or misaligned input.
Status: ACTIVE

## D-004 — Score interpretation
Decision: A score must not be described as a probability without
independent calibration.
Status: ACTIVE

## D-005 — Order quantity
Decision: Do not present estimated quantity as executable quantity.
Real contract filters are required.
Status: ACTIVE

## D-006 — No live execution
Decision: v0.3 is a decision-support tool, not an order execution system.
Status: ACTIVE

## D-007 — Evidence-based completion
Decision: No task is complete without relevant tests and recorded evidence.
Status: ACTIVE

## D-008 — ADX reference
Decision: Compare the current EWM implementation with an independent
Wilder calculation before deciding whether to change it.
Status: OPEN

## D-009 — Funding evidence counted for both directions
Observation: normal funding (e.g. 0.0001) satisfies both "< 0.0005" (bull) and "> -0.0005" (bear), so both sides get a free point.
Decision: not decided. Copied unchanged into assess_direction. Evaluate by backtest before changing.
Status: OPEN

## D-010 — Order book imbalance weight
Observation: a live snapshot showed imbalance 0.861; the 0.10 threshold is easy to trigger and a single snapshot is not stable evidence.
Decision: not decided. Copied unchanged. Consider showing it as supporting evidence only.
Status: OPEN

## D-011 — Labels in decide() differ from the old analyze()
Change: when a direction exists but no valid entry/plan exists, the label is "<BULLISH|BEARISH> BIAS — NO VALID ENTRY".
Old analyze(): wide stop -> WAIT; low net R:R -> NO TRADE.
Reason: ARCHITECTURE_SPEC section 3.5 requires bias to be separate from entry.
Status: ACTIVE (analyze() and app.py not yet switched to decide()).

## D-012 — app.py switched to decide(); new journal
Change: app.py now calls decide() and shows the four assessments and reasons. The journal is a new file (decision_journal_v3.sqlite3) with analysis id, UTC time, engine version, config, four statuses, input fingerprint and full payload.
Duplicate control: an identical input fingerprint is not stored twice.
Not done: trade outcomes table (must stay separate from decisions), exchange contract filters.
Note: analyze() in engine.py is no longer used by app.py; it is kept for now and may be removed later.
Status: ACTIVE

## D-009 update — 2026-11-11
Live run confirmed it: the same funding value appears in both the bullish and the bearish evidence lists, so both sides get a free point. Still not changed. Status: OPEN

## D-010 update — 2026-11-11
Order book imbalance was +0.861 in the earlier live fetch and -0.351 in the app run (hours apart). Consistent with an unstable single-snapshot measure; not proof. Status: OPEN

## D-013 — Journal granularity
Observation: every button click created a new record (4 in under a minute) because the order book snapshot changes the fingerprint.
Proposal: one analysis per closed 15m candle, labeled manual or scheduled, so forward evaluation is not distorted.
Status: OPEN

## D-014 — Limits of backtesting
- Funding and order book imbalance have no historical snapshots, so the full decide() cannot be backtested honestly.
- The 5m 2021-2026 dataset is burned for new directional hypotheses under the btc-signal-lab research rules, and the v0.3 rules are EMA/RSI based.
- Therefore a historical backtest is only a sanity check. The forward journal (paper trading with a separate outcomes table) is the primary evidence source.
Status: OPEN

## D-013 update — 2026-11-11
Implemented: scheduled analyses store one record per closed 15m candle (source "scheduled"). Clicks in the app are stored as "manual" and are never counted in forward evaluation.
Status: IMPLEMENTED (not yet run over time)

## D-015 — Paper trade outcome rules
- Entry is assumed at the plan entry (close of the signal candle). No fill uncertainty is modelled.
- Only closed 15m candles after the signal candle are used.
- If one candle touches both stop and target 2, the stop is assumed to have been hit first.
- Target 1 is ignored; the trade ends at stop, target 2, or after 96 candles (EXPIRED, exit at that candle's close).
- r_net subtracts the estimated fees and slippage (cost_estimate) from the result, in units of risk.
- Missing or non-contiguous candle history gives UNEVALUABLE (stored, never silently dropped).
- Only scheduled records are evaluated.
Status: ACTIVE

## D-016 — Known gaps of forward tracking
- A failed fetch or validation stores nothing, so gaps in the journal are possible (only printed by the loop).
- The Mac must stay awake and online for the loop to record every candle.
- A handful of resolved trades proves nothing; no conclusion about an edge before a large sample.
Status: OPEN

## D-017 — Read-only live panel and position calculator
- panel.py shows decide() output and refreshes every 60 s. It never writes to the journal.
- A failed fetch shows an error and no decision (fail closed).
- src/risk_calc.position_size is an estimate for a manually chosen entry and stop. It never claims to be executable: contract filters and liquidation are not modelled.
- The panel is a checklist and risk guard; the engine has no evidence of profitability.
Status: ACTIVE

## D-018 — Product one-pager: levels 1 and 2 only
Decision: docs/PRODUCT_ONE_PAGE.md states that the tool is at level 1 (risk control) and level 2 (attention alerts) and makes no level 3 (proven signal) claim. The 20-day-break alert is the same rule as a hypothesis that failed its historical test; it is a prompt to look, not an entry signal.
Status: PROPOSED until the owner merges the pull request

## D-019 — Alert logging: write-ahead state machine and rules v2
Decision: the alert script saves and pushes PENDING before the Telegram call, then SENT or UNCERTAIN; a timeout is UNCERTAIN and is never resent; the job is red on UNCERTAIN; v2 scans 24 closed 1h bars; alerts older than 12 h are logged as STALE and not sent; one shared concurrency group serialises every writer of alert-log. Rules: docs/ALERT_RULES_v2.md. Alert B stays an UNPROVEN side alert. Evidence counting restarts at the first v2 row.
Status: PROPOSED until the owner merges the pull request

## D-020 — Daily trend alert (vendored lab rule, paper record)
Decision: add a daily long-or-flat attention alert for 7 coins using the lab file vendor/trend-setup/trendsetup.py (unedited, sha256 pinned, commit 5daf49a). Two steps: compute without secrets, then validate, log write-ahead and send. Data errors never become signals. The schedule stays commented out until the owner has checked a manual run. Labelled UNPROVEN; paper record since 2026-11-22. Lab tests and golden vectors are not vendored yet.
Status: PROPOSED until the owner merges the pull request

## D-021 — Daily trend alert: schedule enabled (00:15 UTC)
Decision: after a manual run succeeded and the logged rows matched the lab path on real data for 3 dates (all signals were zero, so the non-zero path and the Telegram path are still untested on real data), the schedule of trend-daily.yml is enabled. A late or cancelled run is recovered by the next one. Still UNPROVEN; paper record since 2026-11-22.
Status: PROPOSED until the owner merges the pull request

## Addendum 2026-12-05 - status reconciliation (documentation only)
Sources: git history of origin/main at 702dc09 and command output collected 2026-12-06 (docs/EVIDENCE_LEDGER.md). Earlier entries are not edited.
- D-011: the status line "analyze() and app.py not yet switched to decide()" is superseded by D-012 (app.py uses decide(), commit 47b3ffe, 2026-11-11). analyze() is still defined at src/engine.py:92; at 702dc09 a text search of src/, app.py, panel.py and scripts/ found no other occurrence (tests not searched).
- D-013: the original status line says OPEN and the update says IMPLEMENTED (not yet run over time). Treat IMPLEMENTED as current; evidence from scheduled runs is NOT VERIFIED.
- D-018, D-019, D-020, D-021: the status PROPOSED is stale. They are merged in main (PR #1 merge 84fdc11, PR #3 merge c4dcbb1, PR #4 merge 3381f16, PR #5 merge 702dc09). Status now: MERGED, not validated, no profitability claim.
- D-008, D-009, D-010, D-014, D-016: still OPEN at 702dc09 (see docs/OPEN_DECISIONS.md).

## D-022 - Engineering roadmap adopted as plan of record (stage-gated)
Decision: the owner roadmap BTC_DECISION_ENGINE_BUILD_ROADMAP_2026-12-05 is the plan of record. Only ENG-000 (the documentation baseline in this pull request) is authorised; ENG-020 and later stages need the explicit approval of the owner after this pull request is reviewed. The roadmap file itself is not stored in this public repository until the owner decides (OD-12). This pull request changes no code, strategy, risk, adapter, workflow or execution.
Status: PROPOSED until the owner merges the pull request

## Addendum 2026-12-06 - status of D-022
D-022 (roadmap adopted as plan of record, stage-gated) is merged in main with pull request #6 (merge commit 721e84b). Status now: MERGED. It authorised ENG-000 only.

## D-023 - Controlling engineering prompt: stage order and Telegram freeze
Decision: the engineering prompt of 2026-12-06 is the controlling instruction for this repository. The two existing Telegram paths (alerts v2 and the daily trend alert) and their records are frozen: no signal definition, threshold, timeframe, data source, schedule, message, state machine, CSV schema or historical record changes without a separate explicit owner authorisation, and any v3 first runs in shadow mode without sending messages. Stage order: ENG-000, ENG-010, ENG-020 and so on, each needing explicit owner approval; this supersedes the pull-request order of the roadmap table. This pull request is documentation only (see docs/TELEGRAM_PATHS_AND_FREEZE.md).
Status: PROPOSED until the owner merges the pull request

## D-024 - ENG-010: data and decision contracts as validated types
Decision: add the package src/contracts (standard library only): immutable types with strict validation for candles, derivative observations, order books, data quality, market snapshots, evidence, strategy policy and decisions. Not wired into decide(), the scheduler, the journal or any Telegram path; no existing file changes behaviour. Tests: tests/test_contracts.py (synthetic, written by the same author as the code). Hashing and canonical serialization are ENG-040. Stage order follows the controlling prompt (ENG-010 before ENG-020).
Status: PROPOSED until the owner merges the pull request

## Addendum 2026-12-12 - D-024 corrections after the independent review of PR #9
The pull request stays open and in draft. Corrections inside src/contracts and tests/test_contracts.py: Decision carries and checks the StrategyPolicy object; LONG needs BULLISH and SHORT needs BEARISH; a VALID MarketSnapshot needs candle data and only VALID components; event_time and received_at are checked against the data cutoff; directional decisions need VALID evidence in their direction; the import-boundary test covers relative imports. Documents corrected (headers, notes, Python 3.10 or newer). Open owner questions: OD-28 to OD-30 in docs/OPEN_DECISIONS.md. Status of D-024 is unchanged: PROPOSED until the owner merges the pull request.

## Addendum 2026-12-12 - D-024 second round of corrections
After the second independent review of PR #9: exact-type policy check with a non-overridable authorisation function; VALID order books need continuity; opposite evidence needs a recorded conflict; the AST guard covers getattr and builtins bypasses and says what it does not prove; documents corrected. Open owner questions: OD-31 to OD-33. Status of D-024 is unchanged: PROPOSED until the owner merges the pull request.

## Addendum 2026-12-12 - D-024 third round of corrections
After the third independent review of PR #9: a VALID order book needs a sequence_id as well; derivative validity windows must cover the cutoff in a VALID snapshot; AST test renamed and documented as a regression guard; documents corrected and the limits of policy_hash, frozen dataclasses and conflicts written down. This is more than the two review rounds allowed by the owner rule; the owner decides on a further round (OD-36). Status of D-024 is unchanged: PROPOSED until the owner merges the pull request.

## Addendum 2026-12-16 - D-024 fourth review (last commit only)
The fourth review found no blocker. Two low documentation items were corrected with one extra test; no source file changed. Further review rounds are not requested by the author; the owner decides (OD-36). Status of D-024 is unchanged: PROPOSED until the owner merges the pull request.


## D-025 — Supported Python runtime
Decision: the full v0.3 project requires Python 3.12 or newer. requirements-lock.txt pins NumPy 2.5.4, which requires Python >=3.12. Python 3.10 reached end of life on 2026-10-01. CI tests Python 3.12, 3.13 and 3.14.
Status: ACTIVE

## D-026 — Read-only test CI
Decision: add a GitHub Actions workflow that installs requirements-lock.txt and runs pytest on pushes to main and engineering branches and on pull requests to main. It has read-only contents permission, no secrets, and no workflow_dispatch or schedule. It does not dispatch or change any existing Telegram workflow.
Status: ACTIVE; final-head run pending

## D-027 — Delegated engineering execution
Decision: on 2026-12-17, the owner instructed the AI engineering delegate to inspect, decide and complete necessary BTC Decision Engine work without waiting for approval on each technical decision. This supersedes per-stage approval gates for engineering changes within the BTC Decision Engine's read-only decision-support scope. It does not authorise live orders, exchange write access, transfers, withdrawals, or changes to the frozen Telegram alert paths, workflows, schedules, rules, messages or historical records.
Status: ACTIVE

## Addendum 2026-12-17 — ENG-010 independent re-check
A fresh read of src/contracts and its contract tests found no new correctness blocker within the construction-contract scope. Known limits remain: contracts are not wired into decide(); policy_hash is not bound to policy fields; sequence continuity and received_at require trusted adapters; AST checks are bounded regression guards, not a sandbox. Clean-clone evidence for 4e7972a is E-63. Python support is corrected by D-025. The read-only test workflow is added; its final-head run is pending.

## Addendum 2026-12-19 - status reconciliation after pull request 9
Sources: GitHub API and git history read on 2026-12-19 (E-67 to E-74 in docs/EVIDENCE_LEDGER.md). Earlier entries are not edited.
- D-018 (pull request 1), D-019 (pull request 3), D-020 (pull request 4), D-021 (pull request 5), D-022 (pull request 6), D-023 (pull request 8) and D-024 (pull request 9, squash commit d9f0df7) are merged into main. Status now: MERGED. The PROPOSED status lines above are historical.
- D-026: the tests workflow ran on main (run 50151549611, push, d9f0df7); Python 3.12, 3.13 and 3.14 each reported 363 passed. The note "final-head run pending" is resolved.
- D-027: records the owner's instruction to an AI engineering delegate. The instruction itself is not stored in this repository and the author of this note has no copy. The records state that decisions taken under it are not direct owner decisions. The owner is asked to confirm, narrow or revoke it (OD-38).
- Pull request 9 was merged with 0 reviews recorded on GitHub. Eight commits (CI workflow, README and documents) came after the last AI review; contract code and its tests are identical to the reviewed head (E-68). No human review exists.
- ENG-020 has not started: its branch is empty (E-72) and needs the owner's explicit approval. Open owner questions: OD-37 to OD-39.
