from __future__ import annotations
import math
import numpy as np
import pandas as pd

WILDER_PERIOD = 14


def _wilder_smooth(values: np.ndarray, period: int, first: int) -> np.ndarray:
    """Seed = mean of the `period` values starting at `first`; then (previous * (period - 1) + value) / period.
    A missing value keeps the rest of the series undefined (nothing is filled)."""
    out = np.full(len(values), np.nan)
    seed_end = first + period - 1
    if seed_end >= len(values):
        return out
    out[seed_end] = values[first:seed_end + 1].mean()
    for i in range(seed_end + 1, len(values)):
        out[i] = (out[i - 1] * (period - 1) + values[i]) / period
    return out


def wilder_components(high, low, close, period: int = WILDER_PERIOD) -> dict:
    """Wilder RSI, ATR, directional movement and ADX with every intermediate series.

    Index 0 has no previous bar, so changes start at index 1. First defined index: RSI, ATR, DI and DX
    at `period`; ADX at 2 * period - 1. With valid inputs and no directional movement (including a zero
    true range) both directional indicators and DX are 0, which is a measured value. Missing or
    non-finite inputs stay undefined.
    """
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    c = np.asarray(close, dtype=float)
    n = len(c)
    tr, plus_dm, minus_dm, gain, loss = (np.full(n, np.nan) for _ in range(5))
    if n > 1:
        previous = c[:-1]
        tr[1:] = np.maximum.reduce([h[1:] - l[1:], np.abs(h[1:] - previous), np.abs(l[1:] - previous)])
        up = h[1:] - h[:-1]
        down = l[:-1] - l[1:]
        known = np.isfinite(up) & np.isfinite(down)
        plus_dm[1:] = np.where(known, np.where((up > down) & (up > 0), up, 0.0), np.nan)
        minus_dm[1:] = np.where(known, np.where((down > up) & (down > 0), down, 0.0), np.nan)
        delta = c[1:] - c[:-1]
        gain[1:] = np.maximum(delta, 0.0)
        loss[1:] = np.maximum(-delta, 0.0)
    atr = _wilder_smooth(tr, period, 1)
    smooth_plus = _wilder_smooth(plus_dm, period, 1)
    smooth_minus = _wilder_smooth(minus_dm, period, 1)
    avg_gain = _wilder_smooth(gain, period, 1)
    avg_loss = _wilder_smooth(loss, period, 1)
    with np.errstate(divide="ignore", invalid="ignore"):
        plus_di = np.where(atr > 0, 100.0 * smooth_plus / atr, np.where(atr == 0, 0.0, np.nan))
        minus_di = np.where(atr > 0, 100.0 * smooth_minus / atr, np.where(atr == 0, 0.0, np.nan))
        total = plus_di + minus_di
        dx = np.where(total > 0, 100.0 * np.abs(plus_di - minus_di) / total,
                      np.where(total == 0, 0.0, np.nan))
        rsi = 100.0 - 100.0 / (1.0 + avg_gain / avg_loss)
    rsi = np.where((avg_loss == 0) & (avg_gain > 0), 100.0, rsi)
    rsi = np.where((avg_loss == 0) & (avg_gain == 0), 50.0, rsi)
    adx = _wilder_smooth(dx, period, period)
    return {"tr": tr, "plus_dm": plus_dm, "minus_dm": minus_dm, "atr": atr, "plus_di": plus_di,
            "minus_di": minus_di, "dx": dx, "adx": adx, "rsi": rsi}


def indicators(df: pd.DataFrame) -> pd.DataFrame:
    x = df.copy()
    c, h, l = x.close, x.high, x.low
    x["ema20"] = c.ewm(span=20, adjust=False).mean()
    x["ema50"] = c.ewm(span=50, adjust=False).mean()
    x["ema200"] = c.ewm(span=200, adjust=False).mean()
    parts = wilder_components(h.to_numpy(), l.to_numpy(), c.to_numpy())
    x["rsi"] = parts["rsi"]
    x["atr"] = parts["atr"]
    x["adx"] = parts["adx"]
    x["atr_pct"] = x["atr"] / c * 100
    x["vol_sma20"] = x.volume.rolling(20, min_periods=20).mean()
    x["vol_ratio"] = x.volume / x["vol_sma20"].replace(0, np.nan)
    x["taker_buy_ratio"] = x.taker_buy_base / x.volume.replace(0, np.nan)
    return x

def bias_of(df: pd.DataFrame) -> str:
    x = indicators(df).dropna()
    if len(x) < 5:
        return "INSUFFICIENT"
    r = x.iloc[-1]
    if r.close > r.ema50 > r.ema200 and r.ema50 > x.ema50.iloc[-5]:
        return "BULLISH"
    if r.close < r.ema50 < r.ema200 and r.ema50 < x.ema50.iloc[-5]:
        return "BEARISH"
    return "MIXED"

def market_structure(df: pd.DataFrame, lookback: int = 20) -> str:
    # Detect breakouts against the prior completed range.
    if isinstance(lookback, (bool, np.bool_)) or not isinstance(lookback, (int, np.integer)):
        raise ValueError("lookback must be a positive integer")
    if lookback < 1:
        raise ValueError("lookback must be a positive integer")

    if not isinstance(df, pd.DataFrame) or not df.columns.is_unique:
        return "UNKNOWN"

    required = {"high", "low", "close"}
    if not required.issubset(df.columns):
        return "UNKNOWN"

    if len(df) < lookback + 1:
        return "UNKNOWN"

    prior = df.iloc[-lookback-1:-1]

    try:
        prior_high = pd.to_numeric(prior["high"], errors="coerce").to_numpy(dtype=float)
        prior_low = pd.to_numeric(prior["low"], errors="coerce").to_numpy(dtype=float)
        last_close = float(pd.to_numeric(pd.Series([df["close"].iloc[-1]]), errors="coerce").iloc[0])
    except (TypeError, ValueError, OverflowError):
        return "UNKNOWN"

    if not np.isfinite(prior_high).all():
        return "UNKNOWN"
    if not np.isfinite(prior_low).all():
        return "UNKNOWN"
    if not math.isfinite(last_close):
        return "UNKNOWN"

    if last_close > prior_high.max():
        return "BULLISH BOS"
    if last_close < prior_low.min():
        return "BEARISH BOS"
    return "RANGE / NO BOS"
