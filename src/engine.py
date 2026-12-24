from __future__ import annotations
import math
import numpy as np
import pandas as pd

def indicators(df: pd.DataFrame) -> pd.DataFrame:
    x = df.copy()
    c, h, l = x.close, x.high, x.low
    x["ema20"] = c.ewm(span=20, adjust=False).mean()
    x["ema50"] = c.ewm(span=50, adjust=False).mean()
    x["ema200"] = c.ewm(span=200, adjust=False).mean()
    delta = c.diff()
    up = delta.clip(lower=0)
    down = -delta.clip(upper=0)
    avg_up = up.ewm(alpha=1/14, adjust=False, min_periods=14).mean()
    avg_down = down.ewm(alpha=1/14, adjust=False, min_periods=14).mean()
    rs = avg_up / avg_down.replace(0, np.nan)
    rsi = 100 - 100 / (1 + rs)
    rsi = rsi.mask((avg_down == 0) & (avg_up > 0), 100.0)
    rsi = rsi.mask((avg_up == 0) & (avg_down > 0), 0.0)
    x["rsi"] = rsi.mask((avg_up == 0) & (avg_down == 0), 50.0)
    prev = c.shift(1)
    tr = pd.concat([(h-l), (h-prev).abs(), (l-prev).abs()], axis=1).max(axis=1)
    x["atr"] = tr.ewm(alpha=1/14, adjust=False, min_periods=14).mean()
    up_move = h.diff()
    down_move = -l.diff()

    plus_dm = up_move.where((up_move > down_move) & (up_move > 0), 0.0)
    minus_dm = down_move.where((down_move > up_move) & (down_move > 0), 0.0)
    smooth_plus = plus_dm.ewm(alpha=1/14, adjust=False, min_periods=14).mean()
    smooth_minus = minus_dm.ewm(alpha=1/14, adjust=False, min_periods=14).mean()
    plus_di = 100 * smooth_plus / x["atr"].replace(0, np.nan)
    minus_di = 100 * smooth_minus / x["atr"].replace(0, np.nan)
    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    x["adx"] = dx.ewm(alpha=1/14, adjust=False, min_periods=14).mean()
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
