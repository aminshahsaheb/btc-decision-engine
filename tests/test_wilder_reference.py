"""Independent reference for the Wilder indicators (ENG-020, D-008).

The reference below is pure Python (no pandas, no numpy): first smoothed value = plain mean of the
first `period` values, later s[i] = (s[i-1] * (period - 1) + x[i]) / period. Expected values never come
from src.engine. The engine must agree with it at every index, including where values are undefined.
Results on these synthetic fixtures describe these fixtures, not every market series.
"""
import math

import numpy as np
import pandas as pd
import pytest

from src.engine import indicators, wilder_components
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
        if atr[i] is not None:
            # No true range means no directional movement: both indicators are 0, not undefined.
            plus_di[i] = 100.0 * smooth_plus[i] / atr[i] if atr[i] > 0 else 0.0
            minus_di[i] = 100.0 * smooth_minus[i] / atr[i] if atr[i] > 0 else 0.0
            total = plus_di[i] + minus_di[i]
            dx[i] = 100.0 * abs(plus_di[i] - minus_di[i]) / total if total > 0 else 0.0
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
SERIES = ["tr", "plus_dm", "minus_dm", "atr", "plus_di", "minus_di", "dx", "adx", "rsi"]


def assert_series(code, ref, label):
    assert len(code) == len(ref)
    for i, (value, expected) in enumerate(zip(code, ref)):
        if expected is None:
            assert math.isnan(value), (label, i, value, "expected undefined")
        else:
            assert value == pytest.approx(expected, rel=1e-9, abs=1e-8), (label, i, value, expected)


@pytest.mark.parametrize("kind", KINDS)
def test_every_intermediate_series_equals_the_reference_at_every_index(kind):
    df = frame(kind, 400)
    ref = reference_for(df)
    code = wilder_components(df["high"], df["low"], df["close"])
    for name in SERIES:
        assert_series(code[name], ref[name], (kind, name))


@pytest.mark.parametrize("kind", KINDS)
def test_the_indicator_columns_equal_the_reference_at_every_index(kind):
    df = frame(kind, 400)
    ref = reference_for(df)
    out = indicators(df)
    for name in ("rsi", "atr", "adx"):
        assert_series(out[name].tolist(), ref[name], (kind, name))


def test_the_engine_reproduces_the_hand_computed_period_two_example():
    code = wilder_components([10, 12, 13, 11, 12], [8, 9, 10, 7, 8], [9, 11, 10, 8, 11], period=2)
    assert list(code["tr"][1:]) == [3, 3, 4, 4]
    assert list(code["plus_dm"][1:]) == [2, 1, 0, 1]
    assert list(code["minus_dm"][1:]) == [0, 0, 3, 0]
    assert code["atr"][2:] == pytest.approx([3.0, 3.5, 3.75])
    assert code["plus_di"][2:] == pytest.approx([50.0, 150 / 7, 70 / 3])
    assert code["minus_di"][2:] == pytest.approx([0.0, 300 / 7, 20.0])
    assert code["dx"][2:] == pytest.approx([100.0, 100 / 3, 100 / 13])
    assert code["adx"][3:] == pytest.approx([200 / 3, 1450 / 39])
    assert code["rsi"][2:] == pytest.approx([200 / 3, 100 - 100 / 1.4, 100 - 100 / 3.8])
    assert np.isnan(code["adx"][:3]).all() and np.isnan(code["rsi"][:2]).all()


def test_first_defined_indices_are_exact():
    out = wilder_components(*(frame("wave", 120)[c] for c in ("high", "low", "close")))
    for name in ("atr", "rsi", "plus_di", "minus_di", "dx"):
        assert first_defined(out[name].tolist()) == PERIOD
    assert first_defined(out["adx"].tolist()) == 2 * PERIOD - 1


@pytest.mark.parametrize("n,has_rsi,has_adx", [(1, False, False), (14, False, False), (15, True, False),
                                               (27, True, False), (28, True, True)])
def test_warm_up_boundaries_are_undefined_not_filled(n, has_rsi, has_adx):
    out = indicators(frame("wave", n))
    assert (not np.isnan(out["rsi"].iloc[-1])) == has_rsi
    assert (not np.isnan(out["atr"].iloc[-1])) == has_rsi
    assert (not np.isnan(out["adx"].iloc[-1])) == has_adx


def test_a_missing_input_is_not_filled():
    df = frame("wave", 80)
    df.loc[50, "high"] = np.nan
    out = indicators(df)
    assert np.isnan(out["atr"].iloc[50:]).all() and not np.isnan(out["atr"].iloc[49])
    assert np.isnan(out["adx"].iloc[50:]).all()


def test_a_flat_start_does_not_leave_adx_undefined_for_ever():
    close = [30000.0] * 40 + [30000.0 + 7.0 * i for i in range(1, 100)]
    for spread in (10.0, 0.0):
        high = [c + spread for c in close]
        low = [c - spread for c in close]
        code = wilder_components(high, low, close)
        ref = wilder_reference(high, low, close)
        for name in SERIES:
            assert_series(code[name], ref[name], (spread, name))
        assert code["dx"][PERIOD] == 0.0 and code["adx"][2 * PERIOD - 1] == 0.0
        assert code["adx"][-1] > 20.0


def test_no_movement_is_zero_but_missing_input_stays_undefined():
    flat = [100.0] * 60
    code = wilder_components(flat, flat, flat)
    assert (code["dx"][PERIOD:] == 0.0).all() and (code["adx"][2 * PERIOD - 1:] == 0.0).all()
    high = list(flat)
    high[5] = float("nan")
    broken = wilder_components(high, flat, flat)
    assert np.isnan(broken["adx"]).all() and np.isnan(broken["dx"][PERIOD:]).all()


def test_the_comparison_detects_the_previous_first_observation_seeding():
    df = frame("wave", 120)
    ref = reference_for(df)
    close, high, low = df["close"], df["high"], df["low"]
    previous = close.shift(1)
    tr = pd.concat([high - low, (high - previous).abs(), (low - previous).abs()], axis=1).max(axis=1)
    old_atr = tr.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    delta = close.diff()
    old_up = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    old_down = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    old_rsi = 100 - 100 / (1 + old_up / old_down)
    assert abs(old_atr.iloc[PERIOD] - ref["atr"][PERIOD]) > 1e-3
    assert abs(old_rsi.iloc[PERIOD + 1] - ref["rsi"][PERIOD + 1]) > 1e-3


def test_ema_is_unchanged_and_separate_from_wilder_smoothing():
    df = frame("wave", 300)
    out = indicators(df)
    for span in (20, 50, 200):
        np.testing.assert_allclose(out["ema%d" % span], df["close"].ewm(span=span, adjust=False).mean(), rtol=1e-12)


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
