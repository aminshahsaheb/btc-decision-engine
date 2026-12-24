"""Independent reference for the Wilder-style indicators (ENG-020, D-008).

The reference is pure Python (no pandas, no numpy) and follows Wilder's original definitions: the first
smoothed value is the plain mean of the first `period` values, later values use
s[i] = (s[i-1] * (period - 1) + x[i]) / period. Expected values never come from src.engine.

Known and documented difference: src.engine seeds its smoothing with the FIRST observation (pandas ewm with
adjust=False) instead of the mean of the first `period` values. The two series converge geometrically
(factor 13/14 per bar). The engine decides on at least 220 candles, where the difference is far below every
decision threshold. The formulas were not changed in ENG-020.
"""
import math

import numpy as np
import pandas as pd
import pytest

from src.engine import indicators
from src.validation import validate_ohlcv

PERIOD = 14
COLUMNS = ["ema20", "ema50", "ema200", "rsi", "atr", "adx", "atr_pct", "vol_ratio", "taker_buy_ratio"]


def wilder_reference(high, low, close, period=PERIOD):
    n = len(close)
    tr = [None] * n
    plus_dm = [None] * n
    minus_dm = [None] * n
    gain = [None] * n
    loss = [None] * n
    for i in range(1, n):
        tr[i] = max(high[i] - low[i], abs(high[i] - close[i - 1]), abs(low[i] - close[i - 1]))
        up = high[i] - high[i - 1]
        down = low[i - 1] - low[i]
        plus_dm[i] = up if (up > down and up > 0) else 0.0
        minus_dm[i] = down if (down > up and down > 0) else 0.0
        delta = close[i] - close[i - 1]
        gain[i] = max(delta, 0.0)
        loss[i] = max(-delta, 0.0)

    def smooth(values, first):
        out = [None] * n
        seed_end = first + period - 1
        if seed_end >= n:
            return out
        window = values[first:seed_end + 1]
        if any(v is None for v in window):
            return out
        out[seed_end] = sum(window) / period
        for i in range(seed_end + 1, n):
            if values[i] is None or out[i - 1] is None:
                break
            out[i] = (out[i - 1] * (period - 1) + values[i]) / period
        return out

    atr = smooth(tr, 1)
    smooth_plus = smooth(plus_dm, 1)
    smooth_minus = smooth(minus_dm, 1)
    avg_gain = smooth(gain, 1)
    avg_loss = smooth(loss, 1)
    plus_di = [None] * n
    minus_di = [None] * n
    dx = [None] * n
    rsi = [None] * n
    for i in range(n):
        if atr[i] is not None and atr[i] > 0:
            plus_di[i] = 100.0 * smooth_plus[i] / atr[i]
            minus_di[i] = 100.0 * smooth_minus[i] / atr[i]
            total = plus_di[i] + minus_di[i]
            if total > 0:
                dx[i] = 100.0 * abs(plus_di[i] - minus_di[i]) / total
        if avg_gain[i] is not None:
            if avg_loss[i] == 0:
                rsi[i] = 100.0 if avg_gain[i] > 0 else 50.0
            else:
                rsi[i] = 100.0 - 100.0 / (1.0 + avg_gain[i] / avg_loss[i])
    adx = smooth(dx, period)
    return {"tr": tr, "plus_dm": plus_dm, "minus_dm": minus_dm, "atr": atr, "plus_di": plus_di,
            "minus_di": minus_di, "dx": dx, "adx": adx, "rsi": rsi}


def frame(kind, n):
    close, high, low = [], [], []
    for i in range(n):
        spread = 8.0 + 6.0 * abs(math.sin(i / 6.5))
        if kind == "wave":
            c = 30000.0 + 120.0 * math.sin(i / 9.0) + 45.0 * math.sin(i / 3.7) + 0.8 * i
        elif kind == "zigzag":
            c = 30000.0 + (25.0 if i % 2 == 0 else -25.0) + 0.05 * i
        elif kind == "gap":
            c = 30000.0 + 90.0 * math.sin(i / 11.0) + (2500.0 if i >= 150 else 0.0)
        elif kind == "vol_jump":
            amp = 15.0 if i < 200 else 140.0
            c = 30000.0 + amp * math.sin(i / 5.0) + 0.3 * i
            spread = 6.0 if i < 200 else 40.0
        elif kind == "rising":
            c = 30000.0 + 7.0 * i
            spread = 10.0
        elif kind == "falling":
            c = 40000.0 - 7.0 * i
            spread = 10.0
        elif kind == "flat_range":
            c = 30000.0
            spread = 10.0
        elif kind == "flat_zero":
            c = 30000.0
            spread = 0.0
        else:
            raise ValueError(kind)
        close.append(c)
        high.append(c + spread)
        low.append(c - spread)
    return pd.DataFrame({
        "time": pd.date_range("2025-01-01", periods=n, freq="15min", tz="UTC"),
        "open": close, "high": high, "low": low, "close": close,
        "volume": [100.0] * n, "taker_buy_base": [55.0] * n,
    })


def reference_for(df):
    return wilder_reference(df["high"].tolist(), df["low"].tolist(), df["close"].tolist())


def same(code_value, ref_value, tol):
    if ref_value is None:
        return math.isnan(code_value)
    return (not math.isnan(code_value)) and abs(code_value - ref_value) <= tol


def first_defined(values):
    for i, v in enumerate(values):
        if v is not None and not (isinstance(v, float) and math.isnan(v)):
            return i
    return None


def test_reference_matches_a_hand_computed_example_with_period_two():
    high = [10, 12, 13, 11, 12]
    low = [8, 9, 10, 7, 8]
    close = [9, 11, 10, 8, 11]
    ref = wilder_reference(high, low, close, period=2)
    assert ref["tr"][1:] == [3, 3, 4, 4]
    assert ref["plus_dm"][1:] == [2, 1, 0, 1]
    assert ref["minus_dm"][1:] == [0, 0, 3, 0]
    assert ref["atr"][2:] == pytest.approx([3.0, 3.5, 3.75])
    assert ref["plus_di"][2:] == pytest.approx([50.0, 150 / 7, 70 / 3])
    assert ref["minus_di"][2:] == pytest.approx([0.0, 300 / 7, 20.0])
    assert ref["dx"][2:] == pytest.approx([100.0, 100 / 3, 100 / 13])
    assert ref["adx"][3:] == pytest.approx([200 / 3, 1450 / 39])
    assert ref["rsi"][2:] == pytest.approx([200 / 3, 100 - 100 / 1.4, 100 - 100 / 3.8])
    assert ref["adx"][:3] == [None] * 3 and ref["rsi"][:2] == [None] * 2


def test_reference_edge_states_for_rsi():
    flat = [5.0] * 5
    assert wilder_reference(flat, flat, flat, period=2)["rsi"][2:] == [50.0] * 3
    rising = [1.0, 2.0, 3.0, 4.0, 5.0]
    assert wilder_reference(rising, rising, rising, period=2)["rsi"][2:] == [100.0] * 3
    falling = [5.0, 4.0, 3.0, 2.0, 1.0]
    assert wilder_reference(falling, falling, falling, period=2)["rsi"][2:] == [0.0] * 3


KINDS = ["wave", "zigzag", "gap", "vol_jump", "rising", "falling", "flat_range", "flat_zero"]
LATE_TOL = {"rsi": 1e-3, "atr": 1e-4, "adx": 1e-3}


@pytest.mark.parametrize("kind", KINDS)
def test_late_rows_agree_with_the_independent_reference(kind):
    df = frame(kind, 400)
    out = indicators(df)
    ref = reference_for(df)
    for column, tol in LATE_TOL.items():
        for i in range(300, 400):
            code_value = float(out[column].iloc[i])
            assert same(code_value, ref[column][i], tol), (kind, column, i, code_value, ref[column][i])


DECISION_TOL = {"rsi": 0.05, "atr": 1e-3, "adx": 0.05}


@pytest.mark.parametrize("kind", ["wave", "zigzag", "gap", "vol_jump"])
def test_the_decision_row_agrees_at_the_minimum_candle_count(kind):
    df = frame(kind, 220)
    out = indicators(df)
    ref = reference_for(df)
    for column, tol in DECISION_TOL.items():
        code_value = float(out[column].iloc[219])
        assert same(code_value, ref[column][219], tol), (kind, column, code_value, ref[column][219])


def test_first_valid_rows_match_wilder_within_one_bar():
    df = frame("wave", 120)
    out = indicators(df)
    ref = reference_for(df)
    for column, expected_first in (("rsi", PERIOD), ("atr", PERIOD), ("adx", 2 * PERIOD - 1)):
        r = first_defined(ref[column])
        assert r == expected_first
        c = first_defined(out[column].tolist())
        assert c is not None and r - 1 <= c <= r


@pytest.mark.parametrize("n", [10, 20, 26])
def test_incomplete_warm_up_is_undefined_not_filled(n):
    out = indicators(frame("wave", n))
    assert out["adx"].isna().all()
    if n == 10:
        assert out["rsi"].isna().all() and out["atr"].isna().all()
    else:
        assert not np.isnan(out["rsi"].iloc[-1]) and not np.isnan(out["atr"].iloc[-1])


def test_the_known_seed_difference_is_confined_to_the_first_rows():
    df = frame("wave", 400)
    out = indicators(df)
    ref = reference_for(df)

    def worst(column, rows):
        return max(abs(float(out[column].iloc[i]) - ref[column][i]) for i in rows)

    for column in ("rsi", "atr", "adx"):
        early = worst(column, range(30, 60))
        late = worst(column, range(300, 400))
        assert late < 1e-3
        assert early > late


def same_or_nan(a, b):
    return (math.isnan(a) and math.isnan(b)) or a == pytest.approx(b, rel=1e-9, abs=1e-9)


def test_indicators_use_no_future_bars_prefix_equals_full():
    df = frame("wave", 300)
    full = indicators(df)
    for i in (40, 100, 150, 299):
        prefix = indicators(df.iloc[: i + 1])
        for column in COLUMNS:
            assert same_or_nan(float(prefix[column].iloc[-1]), float(full[column].iloc[i])), (i, column)


def test_changing_future_bars_does_not_change_earlier_values():
    df = frame("wave", 300)
    base = indicators(df)
    changed = df.copy()
    changed.loc[200:, "high"] = changed.loc[200:, "high"] + 500.0
    changed.loc[200:, "close"] = changed.loc[200:, "close"] - 300.0
    out = indicators(changed)
    for column in COLUMNS:
        np.testing.assert_allclose(out[column].iloc[:200].to_numpy(), base[column].iloc[:200].to_numpy(),
                                   rtol=1e-9, atol=1e-9, equal_nan=True)


NOW = pd.Timestamp("2026-01-01T01:00:00Z")


def candles(close, volume):
    return pd.DataFrame({
        "time": pd.date_range("2026-01-01T00:15:00Z", periods=3, freq="15min"),
        "open": [100.0, 101.0, 102.0], "high": [103.0, 104.0, 105.0], "low": [99.0, 100.0, 101.0],
        "close": close, "volume": volume,
    })


def test_non_finite_candles_are_rejected_before_any_indicator_is_used():
    with pytest.raises(ValueError, match="Non-finite"):
        validate_ohlcv(candles([101.0, float("nan"), 103.0], [10.0, 11.0, 12.0]), "15min", now=NOW)
    with pytest.raises(ValueError, match="Non-finite"):
        validate_ohlcv(candles([101.0, 102.0, 103.0], [10.0, float("inf"), 12.0]), "15min", now=NOW)


def test_zero_volume_and_zero_range_candles_are_valid_boundary_cases():
    df = pd.DataFrame({
        "time": pd.date_range("2026-01-01T00:15:00Z", periods=3, freq="15min"),
        "open": [100.0] * 3, "high": [100.0] * 3, "low": [100.0] * 3, "close": [100.0] * 3,
        "volume": [0.0] * 3,
    })
    validate_ohlcv(df, "15min", now=NOW)
