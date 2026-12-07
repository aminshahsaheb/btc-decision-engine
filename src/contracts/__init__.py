"""Data and decision contracts (ENG-010): immutable types with strict validation.

Pure standard library: no network, no files, no clock, no exchange code. Nothing here is wired into
decide() yet. See docs/DATA_CONTRACT_v1.md and docs/DECISION_CONTRACT_v1.md.
"""
from .base import ContractError
from .decision_types import Decision, EvidenceItem, StrategyPolicy
from .enums import (
    DataStatus,
    DerivativeMetric,
    DirectionalBias,
    DirectionalState,
    EvidenceFamily,
    FinalDecision,
    InstrumentType,
    MarketRegime,
    MarketStatus,
    PolicyStatus,
    QualityStatus,
    SetupStatus,
    Side,
)
from .market_types import (
    TIMEFRAME_SECONDS,
    Candle,
    DataQualityReport,
    DerivativeObservation,
    MarketSnapshot,
    OrderBookSnapshot,
    compute_spread_bps,
)

__all__ = [
    "ContractError", "Decision", "EvidenceItem", "StrategyPolicy", "DataStatus", "DerivativeMetric",
    "DirectionalBias", "DirectionalState", "EvidenceFamily", "FinalDecision", "InstrumentType",
    "MarketRegime", "MarketStatus", "PolicyStatus", "QualityStatus", "SetupStatus", "Side",
    "TIMEFRAME_SECONDS", "Candle", "DataQualityReport", "DerivativeObservation", "MarketSnapshot",
    "OrderBookSnapshot", "compute_spread_bps",
]
