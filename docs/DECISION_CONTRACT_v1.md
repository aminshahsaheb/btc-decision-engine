# Decision contract v1 (DRAFT, not implemented)

Status: DRAFT proposal derived from the owner's roadmap (sections 5.4, 6.6, 7 and 13). No code implements it. Field names are proposals.

**خلاصهٔ فارسی:** پیش‌نویس قرارداد تصمیم. تصمیم بدون policy نسخه‌دار صادر نمی‌شود و confidence تا قبل از کالیبراسیون مستقل خالی است.

## 1. EvidenceItem
family, feature_name, value, unit, directional_state (bull, bear, neutral, informational, unavailable), source_refs, event_time, received_at, age_ms, quality, limitations, correlation_group, feature_version, input_hash.
Evidence of one family (for example EMA, RSI, ADX as price and trend) is not counted as independent votes. Funding and open interest are one derivatives family.

## 2. Status fields kept apart
- data_status: VALID, INVALID, STALE, INCOMPLETE, CONFLICTED
- market_status: TRADEABLE, NOT_TRADEABLE, UNKNOWN
- market_regime: TREND_UP, TREND_DOWN, RANGE, HIGH_VOL, UNKNOWN
- directional_bias: BULLISH, BEARISH, NEUTRAL, NOT_ASSESSED
- setup_status: VALID_LONG, VALID_SHORT, NO_ENTRY
- final_decision: LONG, SHORT, NO_TRADE
Bias alone is never an entry.

## 3. Decision
decision_id, decision_time_utc, as_of_time_utc, engine_version, git_sha, config_hash, input_hash, raw_data_hashes, the status fields above, evidence[], conflicts[], warnings[], reasons[], strategy_id, strategy_version, policy_hash, confidence, executable.
Invariants: confidence is None unless a valid independent calibration is recorded; executable is False until an adapter and an independent Risk Engine exist; a decision without a policy is not issued; every NO_TRADE carries a reason from: stale, insufficient, conflict, no setup, policy disabled, quality failure; a score is never shown as a probability.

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
