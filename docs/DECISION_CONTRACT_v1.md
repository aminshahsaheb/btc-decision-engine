# Decision contract v1 (types implemented in src/contracts; the remaining parts are a draft)

Status: DRAFT proposal derived from the owner's roadmap (sections 5.4, 6.6, 7 and 13). The types and construction checks exist in src/contracts (ENG-010) and are not connected to decide() or any runtime path. Field names follow the code where they differ from the first draft.

**خلاصهٔ فارسی:** پیش‌نویس قرارداد تصمیم. تصمیم جهت‌دار بدون policy مجاز صادر نمی‌شود (NO_TRADE می‌تواند بدون policy باشد) و confidence تا قبل از کالیبراسیون مستقل خالی است.

## 1. EvidenceItem
family, feature_name, value, unit, directional_state (bull, bear, neutral, informational, unavailable), source_refs, event_time, received_at, age_ms, quality, limitations, correlation_group, feature_version, input_hash.
Evidence of one family (for example EMA, RSI, ADX as price and trend) is not counted as independent votes. Funding and open interest are one derivatives family.

## 2. Status fields kept apart
- data_status: VALID, INVALID, STALE, INCOMPLETE, CONFLICTED, UNSYNCED
- market_status: TRADEABLE, NOT_TRADEABLE, UNKNOWN
- market_regime: TREND_UP, TREND_DOWN, RANGE, HIGH_VOL, UNKNOWN
- directional_bias: BULLISH, BEARISH, NEUTRAL, NOT_ASSESSED
- setup_status: VALID_LONG, VALID_SHORT, NO_ENTRY
- final_decision: LONG, SHORT, NO_TRADE
Bias alone is never an entry.

## 3. Decision
decision_id, decision_time_utc, as_of_time_utc, engine_version, git_sha, config_hash, input_hash, raw_data_hashes, the status fields above, evidence[], conflicts[], warnings[], reasons[], strategy_id, strategy_version, policy_hash, confidence, executable.
Invariants: confidence is None unless a valid independent calibration is recorded; executable is False until an adapter and an independent Risk Engine exist; a directional decision without a permitting StrategyPolicy object is not issued (a NO_TRADE may carry no policy); every NO_TRADE carries at least one non-empty reason (the categories stale, insufficient, conflict, no setup, policy disabled and quality failure are a proposal for ENG-080 and are NOT checked by the code); a score is never shown as a probability.

## 4. Function
evaluate(market_snapshot, strategy_policy, engine_config) returns a Decision. It is pure: no network, no clock, no file access, no API key, no balance, no venue-specific capability. The same inputs and versions give the same output.

## 5. StrategyPolicy (from the Lab, read through this contract only)
strategy_id, version, allowed_sides, valid_regimes, entry and exit semantics, max_holding, cost assumptions, preregistration_id, code_hash, expiry, status (PASS, FAIL, INCONCLUSIVE). A policy whose status is not PASS is not allowed for live use. Until the Lab confirms a short hypothesis, allow_short is False.

## 6. Pipeline order
Data Gate, Market Regime, Evidence Assessment, Conflict Assessment, Strategy Policy, Entry Validity, Final Decision, Journal.

## Implementation note 2026-12-07 (ENG-010)
Decision, EvidenceItem and StrategyPolicy exist in src/contracts (standard library only). They are not connected to decide(). Additions to this draft:
- Decision has policy_status; LONG or SHORT requires a PASS policy plus strategy_id, strategy_version and policy_hash.
- StrategyPolicy has short_approval_ref; SHORT in allowed_sides is rejected without it.
- When data_status is not VALID the decision must be NO_TRADE with directional_bias NOT_ASSESSED and setup_status NO_ENTRY (missing is not neutral). The current decide() returns NEUTRAL in that case (see E-36); it is not changed in this stage.
- confidence must be None and executable must be False; both are enforced at construction.

## Corrections after the independent review of PR #9 (2026-12-12)
Status: Decision, EvidenceItem and StrategyPolicy exist in src/contracts and are not connected to decide() or any runtime path. The full-project runtime requires Python 3.12 or newer because requirements-lock.txt pins numpy==2.5.4 (Python >=3.12). The dataclass features alone need Python 3.10; this is not the project runtime minimum.

Enforced at construction:
- a directional Decision carries the StrategyPolicy object; policy.permits(side, market regime, decision_time_utc) must be true (status PASS, not expired at the decision time, side and regime allowed); strategy_id, strategy_version and policy_status must match the object; policy_hash is checked for form only;
- fields that name a strategy without the policy object are rejected, for NO_TRADE as well; a string saying PASS is not proof;
- LONG needs a BULLISH bias and SHORT a BEARISH bias; NEUTRAL, NOT_ASSESSED and the opposite bias cannot support a directional decision; this is a deliberate restriction, and a strategy that needs another rule requires contract v2 with the owner's approval;
- a directional decision needs at least one VALID evidence item in its own direction; evidence of the opposite direction may be present (it is a conflict and must be listed in conflicts);
- event_time and received_at of every evidence item must not be after as_of_time_utc;
- earlier rules: confidence None, executable False, NO_TRADE needs a reason, NOT_ASSESSED when data is not valid.

What this does NOT guarantee: that the policy is the right one or was approved (that is the Lab gate and ENG-080); that the evidence supports the decision (no evidence scoring exists); that the evidence items were computed from the snapshot (nothing links them to the input data yet); that policy_hash matches the policy (ENG-040); that conflicts are resolved (ENG-080). Claims that must not be made before those stages: that a Decision is authorised, proven or reproducible.

## Second independent review of PR #9 (2026-12-12): corrections
- The policy check no longer calls an overridable method: Decision accepts only the exact StrategyPolicy type (subclasses are rejected) and computes the authorisation from the policy fields in a module-level function. This still does not prove that the policy was approved (research gate, ENG-080). short_approval_ref is only a non-empty string, not proof of approval.
- Evidence of the opposite direction is accepted only when conflicts is not empty. This records that a conflict exists; it does not resolve it (ENG-080).
- A policy is mandatory for LONG and SHORT, not for NO_TRADE. Reasons of a NO_TRADE are checked only for being non-empty; a closed list of reason codes is a proposal for ENG-080.
- The import and call tests in tests/test_contracts.py are a regression guard for the syntactic forms they list. They do not prove that no clock, file or network access exists.

## Third independent review of PR #9 (2026-12-12): corrections
- The Persian summary now says that a directional decision needs a permitting policy and that NO_TRADE may carry none.
- policy_hash is checked for form only. It is not compared with the fields of the policy, so dataclasses.replace can create a new policy with the same code_hash and different permissions. Binding the hash to the fields belongs to ENG-040. A frozen dataclass is not a security boundary: code in the same process can still change an object with object.__setattr__.
- conflicts is only checked for being non-empty when opposite evidence is present; the text is not tied to the opposing evidence item, and resolving a conflict belongs to ENG-080.
- The import and call tests are a regression guard for the syntactic forms they list; the test names say so. One test documents a known unlisted form that the call detector does not catch (the import detector does).


## 7. Evidence families and conflict assessment (ENG-070)
The five evidence families are exactly those defined by `EvidenceFamily` in `src/contracts/enums.py`:
1. `PRICE`
2. `VOLUME`
3. `DERIVATIVES`
4. `VOLATILITY_REGIME`
5. `LIQUIDITY`

ENG-070 analysts must map each feature to one of these five families. Multiple indicators from one family or one correlation group must not be counted as independent votes. Funding and open interest belong to the DERIVATIVES family. Conflict assessment is a separate pipeline component; it is not a sixth evidence family. Missing or unavailable evidence must not be converted to neutral evidence.
