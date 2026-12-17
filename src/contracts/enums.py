"""Closed sets of states used by the contracts (ENG-010)."""
from __future__ import annotations

from enum import Enum


class DataStatus(str, Enum):
    VALID = "VALID"
    INVALID = "INVALID"
    STALE = "STALE"
    INCOMPLETE = "INCOMPLETE"
    CONFLICTED = "CONFLICTED"
    UNSYNCED = "UNSYNCED"


QualityStatus = DataStatus


class MarketStatus(str, Enum):
    TRADEABLE = "TRADEABLE"
    NOT_TRADEABLE = "NOT_TRADEABLE"
    UNKNOWN = "UNKNOWN"


class MarketRegime(str, Enum):
    TREND_UP = "TREND_UP"
    TREND_DOWN = "TREND_DOWN"
    RANGE = "RANGE"
    HIGH_VOL = "HIGH_VOL"
    UNKNOWN = "UNKNOWN"


class DirectionalBias(str, Enum):
    BULLISH = "BULLISH"
    BEARISH = "BEARISH"
    NEUTRAL = "NEUTRAL"
    NOT_ASSESSED = "NOT_ASSESSED"


class SetupStatus(str, Enum):
    VALID_LONG = "VALID_LONG"
    VALID_SHORT = "VALID_SHORT"
    NO_ENTRY = "NO_ENTRY"


class FinalDecision(str, Enum):
    LONG = "LONG"
    SHORT = "SHORT"
    NO_TRADE = "NO_TRADE"


class DirectionalState(str, Enum):
    BULL = "BULL"
    BEAR = "BEAR"
    NEUTRAL = "NEUTRAL"
    INFORMATIONAL = "INFORMATIONAL"
    UNAVAILABLE = "UNAVAILABLE"


class EvidenceFamily(str, Enum):
    PRICE = "PRICE"
    VOLUME = "VOLUME"
    DERIVATIVES = "DERIVATIVES"
    VOLATILITY_REGIME = "VOLATILITY_REGIME"
    LIQUIDITY = "LIQUIDITY"


class PolicyStatus(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    INCONCLUSIVE = "INCONCLUSIVE"


class Side(str, Enum):
    LONG = "LONG"
    SHORT = "SHORT"


class InstrumentType(str, Enum):
    SPOT = "SPOT"
    PERPETUAL = "PERPETUAL"
    DELIVERY_FUTURE = "DELIVERY_FUTURE"
    MARGIN = "MARGIN"


class DerivativeMetric(str, Enum):
    FUNDING_RATE = "FUNDING_RATE"
    OPEN_INTEREST = "OPEN_INTEREST"
    MARK_PRICE = "MARK_PRICE"
    INDEX_PRICE = "INDEX_PRICE"
    BASIS = "BASIS"
