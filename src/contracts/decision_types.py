"""Evidence, strategy policy and decision contracts (ENG-010). Pure standard library.

A decision is never an order: executable is always False and confidence is always None until a separate,
independent calibration exists.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from .base import ContractError, assign, git_sha, member, num, sha256_hex, text, texts, utc
from .enums import (
    DataStatus,
    DirectionalBias,
    DirectionalState,
    EvidenceFamily,
    FinalDecision,
    MarketRegime,
    MarketStatus,
    PolicyStatus,
    SetupStatus,
    Side,
)


@dataclass(frozen=True, slots=True, kw_only=True)
class EvidenceItem:
    family: EvidenceFamily
    feature_name: str
    value: float | None
    unit: str
    directional_state: DirectionalState
    source_refs: tuple[str, ...]
    event_time: datetime
    received_at: datetime
    age_ms: float
    quality: DataStatus
    limitations: tuple[str, ...]
    correlation_group: str
    feature_version: str
    input_hash: str

    def __post_init__(self) -> None:
        family = member(self.family, EvidenceFamily, "family")
        state = member(self.directional_state, DirectionalState, "directional_state")
        quality = member(self.quality, DataStatus, "quality")
        value = None if self.value is None else num(self.value, "value")
        refs = texts(self.source_refs, "source_refs")
        if state in (DirectionalState.BULL, DirectionalState.BEAR):
            if quality != DataStatus.VALID:
                raise ContractError("quality: directional evidence requires VALID quality")
            if value is None:
                raise ContractError("value: directional evidence requires a value")
            if not refs:
                raise ContractError("source_refs: directional evidence needs at least one source")
        elif state == DirectionalState.NEUTRAL:
            if quality != DataStatus.VALID or value is None:
                raise ContractError("NEUTRAL is a measured state: it needs a value and VALID quality (missing is not neutral)")
        elif state == DirectionalState.UNAVAILABLE:
            if value is not None:
                raise ContractError("UNAVAILABLE evidence must not carry a value")
            if quality == DataStatus.VALID:
                raise ContractError("UNAVAILABLE evidence cannot have VALID quality")
        assign(
            self,
            family=family,
            feature_name=text(self.feature_name, "feature_name"),
            value=value,
            unit=text(self.unit, "unit"),
            directional_state=state,
            source_refs=refs,
            event_time=utc(self.event_time, "event_time"),
            received_at=utc(self.received_at, "received_at"),
            age_ms=num(self.age_ms, "age_ms", non_negative=True),
            quality=quality,
            limitations=texts(self.limitations, "limitations"),
            correlation_group=text(self.correlation_group, "correlation_group"),
            feature_version=text(self.feature_version, "feature_version"),
            input_hash=sha256_hex(self.input_hash, "input_hash"),
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class StrategyPolicy:
    strategy_id: str
    version: str
    allowed_sides: tuple[Side, ...]
    valid_regimes: tuple[MarketRegime, ...]
    entry_semantics: str
    exit_semantics: str
    max_holding_hours: float
    round_trip_cost_pct: float
    preregistration_id: str
    code_hash: str
    expires_at: datetime
    status: PolicyStatus
    short_approval_ref: str | None = None

    def __post_init__(self) -> None:
        if isinstance(self.allowed_sides, (str, bytes)) or not isinstance(self.allowed_sides, Sequence):
            raise ContractError("allowed_sides: must be a list or tuple")
        if isinstance(self.valid_regimes, (str, bytes)) or not isinstance(self.valid_regimes, Sequence):
            raise ContractError("valid_regimes: must be a list or tuple")
        sides = tuple(member(s, Side, "allowed_sides") for s in self.allowed_sides)
        regimes = tuple(member(r, MarketRegime, "valid_regimes") for r in self.valid_regimes)
        if len(set(sides)) != len(sides):
            raise ContractError("allowed_sides: duplicate entries")
        if len(set(regimes)) != len(regimes):
            raise ContractError("valid_regimes: duplicate entries")
        status = member(self.status, PolicyStatus, "status")
        if status == PolicyStatus.PASS and (not sides or not regimes):
            raise ContractError("allowed_sides: a PASS policy needs at least one side and one regime")
        ref = None if self.short_approval_ref is None else text(self.short_approval_ref, "short_approval_ref")
        if Side.SHORT in sides and ref is None:
            raise ContractError("short_approval_ref: SHORT needs a recorded separate approval")
        assign(
            self,
            strategy_id=text(self.strategy_id, "strategy_id"),
            version=text(self.version, "version"),
            allowed_sides=sides,
            valid_regimes=regimes,
            entry_semantics=text(self.entry_semantics, "entry_semantics"),
            exit_semantics=text(self.exit_semantics, "exit_semantics"),
            max_holding_hours=num(self.max_holding_hours, "max_holding_hours", positive=True),
            round_trip_cost_pct=num(self.round_trip_cost_pct, "round_trip_cost_pct", non_negative=True),
            preregistration_id=text(self.preregistration_id, "preregistration_id"),
            code_hash=sha256_hex(self.code_hash, "code_hash"),
            expires_at=utc(self.expires_at, "expires_at"),
            status=status,
            short_approval_ref=ref,
        )

    def permits(self, side: Side, regime: MarketRegime, at: datetime) -> bool:
        return policy_permits(self, side, regime, at)


def policy_permits(policy: StrategyPolicy, side: Side, regime: MarketRegime, at: datetime) -> bool:
    """Authorisation computed straight from the policy fields.

    Only the exact StrategyPolicy type is accepted, so a subclass cannot override the answer.
    This proves nothing about who approved the policy (that is the research gate and ENG-080).
    """
    if type(policy) is not StrategyPolicy:
        raise ContractError("policy: must be exactly a StrategyPolicy (subclasses are rejected)")
    side = member(side, Side, "side")
    regime = member(regime, MarketRegime, "regime")
    at = utc(at, "at")
    return (policy.status == PolicyStatus.PASS and at < policy.expires_at
            and side in policy.allowed_sides and regime in policy.valid_regimes)


@dataclass(frozen=True, slots=True, kw_only=True)
class Decision:
    decision_id: str
    decision_time_utc: datetime
    as_of_time_utc: datetime
    engine_version: str
    git_sha: str
    config_hash: str
    input_hash: str
    raw_data_hashes: tuple[str, ...]
    data_status: DataStatus
    market_status: MarketStatus
    market_regime: MarketRegime
    directional_bias: DirectionalBias
    setup_status: SetupStatus
    final_decision: FinalDecision
    evidence: tuple[EvidenceItem, ...]
    conflicts: tuple[str, ...]
    warnings: tuple[str, ...]
    reasons: tuple[str, ...]
    policy: StrategyPolicy | None = None
    strategy_id: str | None = None
    strategy_version: str | None = None
    policy_hash: str | None = None
    policy_status: PolicyStatus | None = None
    confidence: None = None
    executable: bool = False

    def __post_init__(self) -> None:
        if self.confidence is not None:
            raise ContractError("confidence: must be None until an independent calibration exists")
        if self.executable is not False:
            raise ContractError("executable: must be False at this project stage")
        decided = utc(self.decision_time_utc, "decision_time_utc")
        as_of = utc(self.as_of_time_utc, "as_of_time_utc")
        if decided < as_of:
            raise ContractError("decision_time_utc: must not be before as_of_time_utc")
        data = member(self.data_status, DataStatus, "data_status")
        market = member(self.market_status, MarketStatus, "market_status")
        regime = member(self.market_regime, MarketRegime, "market_regime")
        bias = member(self.directional_bias, DirectionalBias, "directional_bias")
        setup = member(self.setup_status, SetupStatus, "setup_status")
        final = member(self.final_decision, FinalDecision, "final_decision")
        hashes = tuple(sha256_hex(h, f"raw_data_hashes[{i}]") for i, h in enumerate(self.raw_data_hashes))
        if isinstance(self.evidence, (str, bytes)) or not isinstance(self.evidence, Sequence):
            raise ContractError("evidence: must be a list or tuple of EvidenceItem")
        evidence = tuple(self.evidence)
        for i, item in enumerate(evidence):
            if not isinstance(item, EvidenceItem):
                raise ContractError(f"evidence[{i}]: must be an EvidenceItem")
            if item.event_time > as_of:
                raise ContractError(f"evidence[{i}]: event_time is after as_of_time_utc (look-ahead)")
            if item.received_at > as_of:
                raise ContractError(f"evidence[{i}]: received_at is after as_of_time_utc (look-ahead)")
        reasons = texts(self.reasons, "reasons")

        policy = self.policy
        if policy is not None and type(policy) is not StrategyPolicy:
            raise ContractError("policy: must be exactly a StrategyPolicy or None (subclasses are rejected)")
        if policy is None:
            named = (self.strategy_id, self.strategy_version, self.policy_hash, self.policy_status)
            if any(v is not None for v in named):
                raise ContractError(
                    "policy: strategy fields without the StrategyPolicy object are rejected; "
                    "a string cannot prove that a policy permits a decision")
            strategy_id = strategy_version = policy_hash = policy_status = None
        else:
            strategy_id = policy.strategy_id if self.strategy_id is None else text(self.strategy_id, "strategy_id")
            if strategy_id != policy.strategy_id:
                raise ContractError("strategy_id: does not match the policy object")
            strategy_version = policy.version if self.strategy_version is None else text(self.strategy_version, "strategy_version")
            if strategy_version != policy.version:
                raise ContractError("strategy_version: does not match the policy object")
            policy_status = policy.status if self.policy_status is None else member(self.policy_status, PolicyStatus, "policy_status")
            if policy_status != policy.status:
                raise ContractError("policy_status: does not match the policy object")
            policy_hash = sha256_hex(self.policy_hash, "policy_hash")

        if data != DataStatus.VALID:
            if final != FinalDecision.NO_TRADE:
                raise ContractError("data_status: invalid or incomplete data cannot produce a directional decision")
            if bias != DirectionalBias.NOT_ASSESSED:
                raise ContractError("directional_bias: must be NOT_ASSESSED when data is not valid (missing is not neutral)")
            if setup != SetupStatus.NO_ENTRY:
                raise ContractError("setup_status: must be NO_ENTRY when data is not valid")
        elif not hashes:
            raise ContractError("raw_data_hashes: a decision on VALID data needs at least one raw data hash")

        if final == FinalDecision.NO_TRADE:
            if not reasons:
                raise ContractError("reasons: NO_TRADE needs at least one reason")
        else:
            side = Side.LONG if final == FinalDecision.LONG else Side.SHORT
            needed_setup = SetupStatus.VALID_LONG if side == Side.LONG else SetupStatus.VALID_SHORT
            if setup != needed_setup:
                raise ContractError(f"setup_status: {final.value} requires {needed_setup.value}")
            if market != MarketStatus.TRADEABLE:
                raise ContractError("market_status: a directional decision requires TRADEABLE")
            needed_bias = DirectionalBias.BULLISH if side == Side.LONG else DirectionalBias.BEARISH
            if bias != needed_bias:
                raise ContractError(
                    f"directional_bias: {final.value} requires {needed_bias.value}; "
                    "NEUTRAL, NOT_ASSESSED and the opposite bias cannot support it")
            if policy is None:
                raise ContractError("policy: a directional decision needs the StrategyPolicy it was checked against")
            if not policy_permits(policy, side, regime, decided):
                raise ContractError(
                    "policy: the policy object does not permit this side, market regime or time "
                    "(status PASS, expiry, allowed sides and regimes are checked on the policy itself)")
            wanted = DirectionalState.BULL if side == Side.LONG else DirectionalState.BEAR
            if not any(item.directional_state == wanted for item in evidence):
                raise ContractError(
                    f"evidence: a {final.value} decision needs at least one VALID {wanted.value} evidence item "
                    "inside the data cutoff")
            opposite_state = DirectionalState.BEAR if side == Side.LONG else DirectionalState.BULL
            if any(item.directional_state == opposite_state for item in evidence) and not texts(self.conflicts, "conflicts"):
                raise ContractError(
                    "conflicts: evidence of the opposite direction is present and must be listed in conflicts")

        assign(
            self,
            decision_id=text(self.decision_id, "decision_id"),
            decision_time_utc=decided,
            as_of_time_utc=as_of,
            engine_version=text(self.engine_version, "engine_version"),
            git_sha=git_sha(self.git_sha, "git_sha"),
            config_hash=sha256_hex(self.config_hash, "config_hash"),
            input_hash=sha256_hex(self.input_hash, "input_hash"),
            raw_data_hashes=hashes,
            data_status=data,
            market_status=market,
            market_regime=regime,
            directional_bias=bias,
            setup_status=setup,
            final_decision=final,
            evidence=evidence,
            conflicts=texts(self.conflicts, "conflicts"),
            warnings=texts(self.warnings, "warnings"),
            reasons=reasons,
            policy=policy,
            strategy_id=strategy_id,
            strategy_version=strategy_version,
            policy_hash=policy_hash,
            policy_status=policy_status,
        )
