# Open decisions

Date: 2026-12-06 (baseline 702dc09). Proposals are NOT decisions. Rows marked DECIDED below record technical choices made by the engineering delegate under the owner's instruction of 2026-12-17. Other proposals remain open. E-numbers refer to docs/EVIDENCE_LEDGER.md.

**خلاصهٔ فارسی:** این فهرست تصمیم‌هایی است که هنوز باز است. پیشنهادها تصمیم نیستند.

| ID | Question | Evidence | Proposal (not decided) | Decider |
|---|---|---|---|---|
| OD-01 | Protect main? | protected = false (E-02); no rulesets returned (E-03) | PR required, at least one independent review, required status checks, no force-push, no deletion. Not applied. A meaningful required check needs OD-02. | Owner |
| OD-02 | Add a CI workflow that runs the tests? | no workflow mentions pytest (E-08); tests ran only on the owner's machine | Small separate PR after ENG-000 approval: install requirements-lock.txt, run pytest on pull requests, no secrets. | Owner |
| OD-03 | Spot-first or Margin-first for a future first deployment | roadmap 4.2; one auditor suggested Spot-first | Record as a suggestion only. | Owner |
| OD-04 | Venue: Nobitex, KCEX or both | roadmap 4.2: the lab's Trend v1 record names KCEX and must not be generalised to Nobitex | Keep the venue out of brain logic; measure venue costs separately (ENG-090, ENG-120). | Owner |
| OD-05 | SHORT policy | roadmap 7.4: allow_short = False until the Lab confirms a separate short hypothesis; Trend v0 short side is NOT_SUPPORTED (roadmap claim) | The contract can express SHORT; the policy stays disabled. | Lab, then owner |
| OD-06 | Margin execution cost | roadmap: observed positionFeeRate 0.0005 is a daily renewal cost from an account snapshot that is not in this repository | Measure basis, steps and entry/exit costs separately; keep account data out of Git. | Owner |
| OD-07 | Funding evidence (D-009) | assessment.py:92, :102; engine.py:114, :121 (E-10); median Binance funding in the owner's research data, 7.7e-5, lies inside the band of plus or minus 0.0005 (E-20) | ENG-020: three mutually exclusive states, or remove funding from the directional score until a pre-registered rule exists. No threshold chosen from historical output. | Owner approves ENG-020 |
| OD-08 | Order-book imbalance (D-010) | assessment.py:91, :101; engine.py:113, :120 (E-11) | Informational only; validate book ordering, crossing, sequence and freshness. | Owner approves ENG-020 |
| OD-09 | Wilder reference for RSI, ATR, directional movement, ADX (D-008) | D-008 OPEN; checklist item open | Independent reference vectors before any threshold enters a policy. | Owner approves ENG-020 |
| OD-10 | Legacy analyze() | defined at src/engine.py:92, no other occurrence outside tests (E-09) | Delete or hard-deprecate with a test; one decision path. | Owner approves ENG-020 |
| OD-11 | Binance futures reachability | futures answered 451 from GitHub Actions (2026-11-15) and from the owner's machine (2026-11-12) (E-19); Binance spot (data-api.binance.vision), OKX, Coinbase and Kraken answered 200 from Actions on 2026-11-15; roadmap: the OI history endpoint covers only about the last 30 days (not verified here) | Re-test before ENG-090; decide where a funding and OI collector runs and who pays for it, or choose another source. | Owner |
| OD-12 | Store the roadmap file in this public repository? | it contains notes derived from an account snapshot and venue plans | Keep it out of the repository until decided; documents refer to it by name only. | Owner |
| OD-13 | Provenance of local research results (STRAT-R1, R2, C1) | local folder only (E-21): 8 hypotheses (10 test lines) failed on development data; the control of the R2 pipeline was labelled BLIND (93 of 100 seeds passed at q = 0.90, 95 required) | Give a written summary to the Lab owner so the Lab counts these tests in its multiple-testing record. Nothing is added to the Lab from this repository. | Owner |
| OD-14 | Look-ahead leak test of the local research pipeline | not covered by the control (E-21) | Separate local test. The engine side is covered by ENG-060 mutation tests. | Owner |
| OD-15 | 12-hour send cap for informational STATE alerts (alert rules v2) | the 1M STATE alert of 2026-12-01 had age 643 minutes against a 720-minute cap (alerts_v2.csv on the alert-log branch); under v1 a weekly STATE alert arrived about 32 hours after the candle closed | Consider a v3 only after more rows exist. | Owner |
| OD-16 | Lab tests and golden vectors for the vendored trend file | not vendored (vendor/trend-setup/PINNED.md) | Add when a raw link at a fixed commit is provided and has been read. | Owner |
| OD-17 | Who owns the evidence gate (GATE_v1) | docs/GATE_NUMBERS_REVIEW_2026-11-18.md exists; the roadmap puts validation in the Lab | Decide; until then no rule counts as proven. | Owner |
| OD-18 | PRODUCT_ONE_PAGE against the roadmap | the one-pager (PR #1) says levels 1 and 2 only | Re-read after the roadmap is accepted. | Owner |
| OD-19 | Seven reviews and audits named in the roadmap | the files are not available to the author of this PR; their claims are NOT VERIFIED (E-22) | Provide the files or confirm that the roadmap is the accepted summary. | Owner |
| OD-20 | Evaluation track for the daily trend alert | the alert covers 7 coins; the lab's paper track has 26 coins | Needs its own 7-coin paper track before any statistical statement. | Owner and Lab |
| OD-21 | Stage order | the roadmap table makes pull request 2 the fix of D-009 and analyze(); the controlling prompt of 2026-12-06 puts ENG-010 (contracts and schema tests) before ENG-020 | follow the prompt: ENG-010, then ENG-020; every stage needs approval | Owner |
| OD-22 | Hourly alert workflow reliability | E-30: about 10 of about 104 configured runs; gaps up to 26.5 h against a 24-bar scan | record only; any change is a separate alert-system task with a v3 rule file run in shadow mode first | Owner |
| OD-23 | Branch docs/product-page-scheduler-note-2026-11-21 | no pull request (E-26) | create the pull request or delete the branch; re-read PRODUCT_ONE_PAGE.md | Owner |
| OD-24 | Branch hygiene | seven merged branches remain | delete only with approval; never delete alert-log | Owner |
| OD-25 | scripts/alerts.py is imported by the trend path | scripts/trend_notify.py:12 "import alerts as al" (E-35) | treat scripts/alerts.py as frozen for both paths; any change to a shared helper needs approval for both | Owner |
| OD-26 | Where to record owner feedback on alert outcomes | the owner reports that many alerts matched later moves | a separate file or branch, apart from alert records; never used to tune rules | Owner |
| OD-27 | Independent review of the ENG-000 documents | pull requests #6, #7 and the report pull request were written by the same assistant that wrote the code | a separate reviewer reads them | Owner |

Update 2026-12-07: OD-21 follows the owner's go-ahead after the merge of pull request #8: ENG-010 (contracts) before ENG-020 (correctness fixes). Each later stage still needs approval.

## Additions 2026-12-12 (independent review of PR #9)
| ID | Question | Evidence | Proposal (not decided) | Decider |
|---|---|---|---|---|
| OD-28 | Minimum Python version | requirements-lock.txt pins numpy==2.5.4; its package metadata requires Python >=3.12. Python 3.10 reached end of life on 2026-10-01 (E-64) | DECIDED: full-project minimum is Python 3.12; CI tests 3.12, 3.13 and 3.14 | Engineering delegate under owner instruction (2026-12-17) |
| OD-29 | Where policy authorisation is finally enforced | ENG-010 requires the exact StrategyPolicy object; policy_hash is only format-checked until ENG-040; approval and choice of policy belong to the Lab gate and ENG-080 | DECIDED: retain this split. ENG-010 validates the object and fields; ENG-040 binds the hash; ENG-080 enforces policy selection and approval | Engineering delegate under owner instruction (2026-12-17) |
| OD-30 | Strictness of the direction rules | LONG needs BULLISH, SHORT needs BEARISH, at least one VALID evidence item in the same direction, all evidence inside the data cutoff (E-41, E-44) | DECIDED: retain the strict v1 rules. Different directional semantics require a separately versioned contract v2 | Engineering delegate under owner instruction (2026-12-17) |

## Additions 2026-12-12 (second independent review of PR #9)
| ID | Question | Evidence | Proposal (not decided) | Decider |
|---|---|---|---|---|
| OD-31 | Order book continuity | a VALID book needs is_sequence_valid and sequence_id; neither proves continuity without trusted adapter verification | DECIDED: a single REST snapshot is UNSYNCED and cannot contribute directional evidence; ENG-090 must verify sequence continuity | Engineering delegate under owner instruction (2026-12-17) |
| OD-32 | Reason codes of NO_TRADE | ENG-010 checks only that reasons are non-empty (E-51) | DECIDED: define the closed reason-code set in ENG-080 with the final decision pipeline; do not hard-code it into ENG-010 | Engineering delegate under owner instruction (2026-12-17) |
| OD-33 | Honesty of received_at | the contract cannot prove that an adapter recorded the actual first-knowable time | DECIDED: trusted adapter provenance is required; without it, received_at cannot support VALID status for look-ahead-sensitive use | Engineering delegate under owner instruction (2026-12-17) |

## Additions 2026-12-12 (third independent review of PR #9)
| ID | Question | Evidence | Proposal (not decided) | Decider |
|---|---|---|---|---|
| OD-34 | Meaning of valid_from and valid_until | implemented as the half-open interval [valid_from, valid_until) that must cover as_of in a VALID snapshot (E-54); a missing endpoint is open on that side | DECIDED: retain this v1 meaning; ENG-090 adapters must map source-specific meanings to it | Engineering delegate under owner instruction (2026-12-17) |
| OD-35 | Trust boundary of is_sequence_valid | the code enforces the claim and a sequence_id, not their truth (E-53) | DECIDED: these fields are claims, not proof. ENG-090 must verify them at adapter level or mark the book UNSYNCED | Engineering delegate under owner instruction (2026-12-17) |
| OD-36 | Review rounds for PR #9 | four earlier AI rounds and a fresh full-contract code read; the current AI review is not a human review | DECIDED: no further AI review rounds for unchanged ENG-010 code. Material later changes still need review and tests; human review remains useful but is not a blocker for delegated engineering work | Engineering delegate under owner instruction (2026-12-17) |

Update 2026-12-16 (OD-36): a fourth review, limited to the last commit, found no blocker and two low documentation items, fixed in the following commit (documents and one test; no change to src). No owner decision is recorded as approved by this note; OD-28 to OD-36 stay open.


## Delegated engineering decision record — 2026-12-17
The owner instructed the AI engineering delegate to inspect, decide and complete necessary BTC Decision Engine work without waiting for approval on each technical choice. OD-28 through OD-36 are recorded as technical decisions made under that instruction. They are not represented as direct owner-authored decisions. This delegation does not permit live orders, exchange write access, transfers or withdrawals, or changes to the frozen Telegram workflows, alert rules, schedules, messages or alert-log records.

## Update 2026-12-19 (status after pull request 9)
- OD-28 to OD-36 are recorded as DECIDED by the engineering delegate (table above and the delegated decision record). The sentence "OD-28 to OD-36 stay open" in the 2026-12-16 note is superseded. They are not direct owner decisions (see D-027 and OD-38).
- OD-02 (tests in CI) is implemented by .github/workflows/tests.yml, a read-only workflow that runs the test suite on Python 3.12 to 3.14 (E-69, E-70). OD-01 (protect main) stays open: main is still unprotected (E-71); required checks could now point at the three test jobs. Nothing is applied by this note.

| ID | Question | Evidence | Proposal (not decided) | Decider |
|---|---|---|---|---|
| OD-37 | Connecting a future signal-producing engine to Telegram | the owner stated on 2026-12-19 that once the engine produces signals it should be connected to the same Telegram; today there is no Decision Brain (ENG-080) and no StrategyPolicy with status PASS | not now. First a shadow mode (records only, no message), then a separate message template labelled unverified, a separate log file or branch, and no change to alerts v2 or the daily trend alert; a separate design and the owner's explicit approval are needed | Owner |
| OD-38 | Delegated engineering execution (D-027) | D-027 records that the owner instructed an AI engineering delegate to decide technical choices; the instruction itself is not stored in this repository and the author of this note has no copy; the records say these decisions are not direct owner decisions | the owner confirms, narrows or revokes D-027 in a form the repository can cite | Owner |
| OD-39 | Who writes and who reviews | several assistant sessions can write to this repository; branch feat/eng-020-correctness-2026-12-17 exists and is empty (E-72) | one writer per branch; the author of a change does not review it; ENG-020 starts only after the owner's explicit approval | Owner |
