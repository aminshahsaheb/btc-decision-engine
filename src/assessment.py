from __future__ import annotations

import math

import pandas as pd

from src.quality import (
    INFORMATIONAL_KEYS,
    MIN_CANDLES,
    TIMEFRAME_SECONDS,
    build_snapshot,
    check_quality,
    is_finite_number as _is_finite_number,
)
from src.validation import validate_ohlcv

NEEDED_TIMEFRAMES = tuple(TIMEFRAME_SECONDS)


def assess_data(data, deriv, now=None) -> dict:
    """Data status from the quality gate (src/quality.py), then validate_ohlcv and the MarketSnapshot
    contract as further checks. Fails closed: every status other than VALID stops a decision."""
    as_of = pd.Timestamp.now(tz="UTC") if now is None else pd.Timestamp(now)
    report, warnings = check_quality(data, deriv, as_of)
    status = report.data_status.value
    reasons = list(report.reasons)

    if status == "VALID":
        failures = []
        for tf in NEEDED_TIMEFRAMES:
            try:
                validate_ohlcv(data[tf], tf, now=now)
            except Exception as exc:
                failures.append(f"{tf}: {exc}")
        if failures:
            reasons.extend(failures)
            status = "STALE" if all("stale" in item.lower() for item in failures) else "INVALID"

    if status == "VALID":
        try:
            build_snapshot(data, deriv, as_of, report)
        except Exception as exc:
            reasons.append(f"snapshot contract: {exc}")
            status = "INVALID"

    quality = {
        "per_source_age_ms": dict(report.per_source_age_ms),
        "missing_rows": report.missing_rows,
        "duplicate_rows": report.duplicate_rows,
        "clock_skew_ms": report.clock_skew_ms,
        "min_candles": MIN_CANDLES,
    }
    return {"status": status, "reasons": reasons, "warnings": warnings, "quality": quality}


def assess_market(row, cfg) -> dict:
    """Market status: TRADEABLE, NOT_TRADEABLE or UNKNOWN."""
    values = {}
    for key in ("adx", "atr_pct", "vol_ratio"):
        try:
            value = float(row[key])
        except (KeyError, TypeError, ValueError):
            value = float("nan")
        if not math.isfinite(value):
            return {"status": "UNKNOWN", "reasons": [f"{key} unavailable"]}
        values[key] = value

    reasons = []
    if values["adx"] < cfg["min_adx"]:
        reasons.append("trend strength too low")
    if values["atr_pct"] < cfg["min_atr_pct"]:
        reasons.append("volatility too low")
    if values["atr_pct"] > cfg["max_atr_pct"]:
        reasons.append("volatility too high")
    if values["vol_ratio"] < cfg["min_volume_ratio"]:
        reasons.append("relative volume too low")

    return {"status": "NOT_TRADEABLE" if reasons else "TRADEABLE", "reasons": reasons}


def _informational(deriv) -> dict:
    """Derivative values reported next to the direction. They carry NO vote (D-009, D-010)."""
    out = {}
    for key in INFORMATIONAL_KEYS:
        value = deriv.get(key) if isinstance(deriv, dict) else None
        out[key] = float(value) if _is_finite_number(value) else None
    return out


def assess_direction(row, h1, h4, structure, deriv) -> dict:
    """Directional bias: BULLISH, BEARISH or NEUTRAL. Not an entry signal.

    Only price, trend and structure checks vote (six per side). funding_rate and book_imbalance are
    reported under "informational" and carry no vote (D-009, D-010). The label rule is unchanged:
    at least 6 checks for one side and at most 2 for the other, which now means all six checks of one side.
    """
    bull_checks = {
        "1h bias bullish": h1 == "BULLISH",
        "4h bias bullish": h4 == "BULLISH",
        "close above EMA50": row["close"] > row["ema50"],
        "EMA20 above EMA50": row["ema20"] > row["ema50"],
        "RSI >= 52": row["rsi"] >= 52,
        "bullish break of structure": structure == "BULLISH BOS",
    }
    bear_checks = {
        "1h bias bearish": h1 == "BEARISH",
        "4h bias bearish": h4 == "BEARISH",
        "close below EMA50": row["close"] < row["ema50"],
        "EMA20 below EMA50": row["ema20"] < row["ema50"],
        "RSI <= 48": row["rsi"] <= 48,
        "bearish break of structure": structure == "BEARISH BOS",
    }
    bull_evidence = [name for name, ok in bull_checks.items() if bool(ok)]
    bear_evidence = [name for name, ok in bear_checks.items() if bool(ok)]
    bull, bear = len(bull_evidence), len(bear_evidence)

    if bull >= 6 and bear <= 2:
        status = "BULLISH"
    elif bear >= 6 and bull <= 2:
        status = "BEARISH"
    else:
        status = "NEUTRAL"

    return {
        "status": status,
        "bull": bull,
        "bear": bear,
        "bull_evidence": bull_evidence,
        "bear_evidence": bear_evidence,
        "informational": _informational(deriv),
    }
