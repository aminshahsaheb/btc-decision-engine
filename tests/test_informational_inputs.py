"""funding_rate and book_imbalance carry no vote, so they must not change the final decision
through the data gate either. These tests run the real assess_data inside decide()."""
import math

import pandas as pd
import pytest

from src import decision
from src.assessment import assess_data

NOW = pd.Timestamp("2026-11-11T01:07:00Z")
FREQ = {"15m": "15min", "1h": "1h", "4h": "4h"}
CFG = {
    "min_adx": 18.0, "min_atr_pct": 0.05, "max_atr_pct": 1.2, "min_volume_ratio": 0.8,
    "fee_pct_side": 0.05, "slippage_pct_side": 0.03, "min_net_rr": 1.5,
    "equity": 1000.0, "risk_pct": 0.5, "max_leverage": 2.0,
}
MISSING = object()
VALUES = [MISSING, 0.0001, -0.2, float("nan"), float("inf"), float("-inf"), None, "x", True]
IDS = ["missing" if v is MISSING else repr(v) for v in VALUES]


def invalid(value):
    if value is MISSING or isinstance(value, bool) or not isinstance(value, (int, float)):
        return True
    return not math.isfinite(value)


def candles(tf, count=220):
    step = pd.tseries.frequencies.to_offset(FREQ[tf])
    times = pd.date_range(end=NOW.floor(FREQ[tf]) - step, periods=count, freq=FREQ[tf])
    return pd.DataFrame({
        "time": times, "open": 100.0, "high": 103.0, "low": 99.0, "close": 101.0,
        "volume": 10.0, "taker_buy_base": 5.0, "taker_buy_quote": 500.0,
    })


def data():
    return {tf: candles(tf) for tf in FREQ}


def deriv(funding=0.0001, imbalance=0.5, **extra):
    out = {"mark_price": 65000.0, "open_interest": 1234.0}
    if funding is not MISSING:
        out["funding_rate"] = funding
    if imbalance is not MISSING:
        out["book_imbalance"] = imbalance
    out.update(extra)
    return out


def long_frame():
    n = 30
    return pd.DataFrame({
        "time": pd.date_range("2026-11-11", periods=n, freq="15min", tz="UTC"),
        "close": [100.0] * (n - 1) + [101.0], "ema20": [100.5] * (n - 1) + [100.6], "ema50": 99.0,
        "rsi": 55.0, "atr": 2.0, "adx": 25.0, "atr_pct": 0.3, "vol_ratio": 1.0, "low": 99.5, "high": 103.0,
    })


def bullish(monkeypatch):
    monkeypatch.setattr(decision, "indicators", lambda x: long_frame())
    monkeypatch.setattr(decision, "bias_of", lambda x: "BULLISH")
    monkeypatch.setattr(decision, "market_structure", lambda x: "BULLISH BOS")


@pytest.mark.parametrize("imbalance", VALUES, ids=IDS)
@pytest.mark.parametrize("funding", VALUES, ids=IDS)
def test_information_only_values_never_fail_the_data_gate(funding, imbalance):
    result = assess_data(data(), deriv(funding, imbalance), now=NOW)
    assert result["status"] == "VALID" and result["reasons"] == []
    text = " ".join(result["warnings"])
    assert ("funding_rate" in text) == invalid(funding)
    assert ("book_imbalance" in text) == invalid(imbalance)


@pytest.mark.parametrize("key", ["mark_price", "open_interest"])
@pytest.mark.parametrize("value", [MISSING, float("nan"), float("inf"), None, "x"],
                         ids=["missing", "nan", "inf", "none", "text"])
def test_required_derivative_inputs_still_block(key, value):
    d = deriv()
    if value is MISSING:
        del d[key]
    else:
        d[key] = value
    assert assess_data(data(), d, now=NOW)["status"] == "INVALID"


def test_non_positive_mark_price_still_blocks():
    assert assess_data(data(), deriv(mark_price=0.0), now=NOW)["status"] == "INVALID"


@pytest.mark.parametrize("imbalance", VALUES, ids=IDS)
@pytest.mark.parametrize("funding", VALUES, ids=IDS)
def test_the_full_decision_path_ignores_information_only_values(monkeypatch, funding, imbalance):
    bullish(monkeypatch)
    base = decision.decide(data(), deriv(), CFG, now=NOW)
    got = decision.decide(data(), deriv(funding, imbalance), CFG, now=NOW)
    assert base["label"] == "LONG SETUP"
    for key in ("label", "market", "setup", "executable", "error"):
        assert got[key] == base[key]
    for key in ("status", "bull", "bear", "bull_evidence", "bear_evidence"):
        assert got["direction"][key] == base["direction"][key]
    assert got["data"]["status"] == "VALID"
    info = got["direction"]["informational"]
    assert (info["funding_rate"] is None) == invalid(funding)
    assert (info["book_imbalance"] is None) == invalid(imbalance)


def test_a_missing_required_input_still_gives_no_trade_on_the_full_path(monkeypatch):
    bullish(monkeypatch)
    d = deriv()
    del d["open_interest"]
    result = decision.decide(data(), d, CFG, now=NOW)
    assert result["label"] == "NO TRADE" and result["data"]["status"] == "INVALID"
