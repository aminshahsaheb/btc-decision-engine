"""Funding and order book are information only at the adapter level too. No network: get_json is replaced."""
import ast
from pathlib import Path

import pandas as pd
import pytest
import requests

from src import data, decision
from src.assessment import assess_data
from src.journal import input_fingerprint

ROOT = Path(__file__).resolve().parent.parent
PREMIUM, OI, DEPTH = "/fapi/v1/premiumIndex", "/fapi/v1/openInterest", "/fapi/v1/depth"
NOW = pd.Timestamp("2026-11-11T01:07:00Z")
FREQ = {"15m": "15min", "1h": "1h", "4h": "4h"}
CFG = {
    "min_adx": 18.0, "min_atr_pct": 0.05, "max_atr_pct": 1.2, "min_volume_ratio": 0.8,
    "fee_pct_side": 0.05, "slippage_pct_side": 0.03, "min_net_rr": 1.5,
    "equity": 1000.0, "risk_pct": 0.5, "max_leverage": 2.0,
}
MISSING = object()


def responses():
    return {
        PREMIUM: {"lastFundingRate": "0.0001", "markPrice": "65000"},
        OI: {"openInterest": "1234"},
        DEPTH: {"bids": [["64999", "2"], ["64998", "3"]], "asks": [["65001", "1"], ["65002", "4"]]},
    }


def serve(monkeypatch, table):
    def fake(path, params=None):
        value = table[path]
        if isinstance(value, BaseException):
            raise value
        return value

    monkeypatch.setattr(data, "get_json", fake)


@pytest.mark.parametrize("raw", [MISSING, "nan", "inf", "-inf", "x", "", None, True, []])
def test_unusable_funding_is_unavailable_not_an_error(monkeypatch, raw):
    table = responses()
    if raw is MISSING:
        del table[PREMIUM]["lastFundingRate"]
    else:
        table[PREMIUM]["lastFundingRate"] = raw
    serve(monkeypatch, table)
    result = data.fetch_derivatives_snapshot()
    assert result["funding_rate"] is None
    assert result["mark_price"] == 65000 and result["open_interest"] == 1234
    assert result["book_imbalance"] == pytest.approx(0)


BAD_BOOKS = [
    {"bids": [], "asks": []},
    {"bids": [["1", "1"]]},
    {"bids": "x", "asks": "y"},
    {"bids": [["1"]], "asks": [["2", "1"]]},
    {"bids": [["1", "-1"]], "asks": [["2", "1"]]},
    {"bids": [["x", "1"]], "asks": [["2", "1"]]},
    {"bids": [["1", "nan"]], "asks": [["2", "1"]]},
    [],
    requests.ConnectionError("down"),
    requests.Timeout("slow"),
    requests.HTTPError("500"),
    RuntimeError("api error"),
    ValueError("bad json"),
]


@pytest.mark.parametrize("book", BAD_BOOKS, ids=[str(i) for i in range(len(BAD_BOOKS))])
def test_an_unusable_order_book_is_unavailable_not_an_error(monkeypatch, book):
    table = responses()
    table[DEPTH] = book
    serve(monkeypatch, table)
    result = data.fetch_derivatives_snapshot()
    assert result["book_imbalance"] is None
    assert result["book_bid_qty"] is None and result["book_ask_qty"] is None
    assert result["funding_rate"] == pytest.approx(0.0001)


def test_a_programming_error_is_not_swallowed(monkeypatch):
    table = responses()
    table[DEPTH] = ZeroDivisionError("bug")
    serve(monkeypatch, table)
    with pytest.raises(ZeroDivisionError):
        data.fetch_derivatives_snapshot()


@pytest.mark.parametrize("path,value", [
    (PREMIUM, {"lastFundingRate": "0.0001"}),
    (PREMIUM, {"lastFundingRate": "0.0001", "markPrice": "0"}),
    (PREMIUM, requests.ConnectionError("down")),
    (OI, {}),
    (OI, {"openInterest": "0"}),
    (OI, requests.ConnectionError("down")),
])
def test_required_inputs_still_stop_the_cycle(monkeypatch, path, value):
    table = responses()
    table[path] = value
    serve(monkeypatch, table)
    with pytest.raises((ValueError, requests.RequestException)):
        data.fetch_derivatives_snapshot()


def candles(tf, count=220):
    step = pd.tseries.frequencies.to_offset(FREQ[tf])
    times = pd.date_range(end=NOW.floor(FREQ[tf]) - step, periods=count, freq=FREQ[tf])
    return pd.DataFrame({
        "time": times, "open": 100.0, "high": 103.0, "low": 99.0, "close": 101.0,
        "volume": 10.0, "taker_buy_base": 5.0, "taker_buy_quote": 500.0,
    })


def long_frame():
    n = 30
    return pd.DataFrame({
        "time": pd.date_range("2026-11-11", periods=n, freq="15min", tz="UTC"),
        "close": [100.0] * (n - 1) + [101.0], "ema20": [100.5] * (n - 1) + [100.6], "ema50": 99.0,
        "rsi": 55.0, "atr": 2.0, "adx": 25.0, "atr_pct": 0.3, "vol_ratio": 1.0, "low": 99.5, "high": 103.0,
    })


def test_adapter_to_decision_with_both_values_unavailable(monkeypatch):
    table = responses()
    del table[PREMIUM]["lastFundingRate"]
    table[DEPTH] = requests.ConnectionError("down")
    serve(monkeypatch, table)
    monkeypatch.setattr(data, "utc_now", lambda: NOW)
    deriv = data.fetch_derivatives_snapshot()
    market = {tf: candles(tf) for tf in FREQ}

    gate = assess_data(market, deriv, now=NOW)
    assert gate["status"] == "VALID" and len(gate["warnings"]) == 2
    # computable with unavailable values; complete hashing is ENG-040
    assert len(input_fingerprint(market, deriv, CFG)) == 64

    monkeypatch.setattr(decision, "indicators", lambda x: long_frame())
    monkeypatch.setattr(decision, "bias_of", lambda x: "BULLISH")
    monkeypatch.setattr(decision, "market_structure", lambda x: "BULLISH BOS")
    result = decision.decide(market, deriv, CFG, now=NOW)
    assert result["label"] == "LONG SETUP" and result["error"] is None
    assert result["direction"]["informational"] == {"funding_rate": None, "book_imbalance": None}
    assert len(result["data"]["warnings"]) == 2


def metric_value(relative, label, deriv):
    """Evaluate the real expression that the UI passes to .metric(label, ...)."""
    tree = ast.parse((ROOT / relative).read_text(encoding="utf-8"))
    found = [
        node.args[1] for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "metric"
        and node.args and isinstance(node.args[0], ast.Constant) and node.args[0].value == label
    ]
    assert len(found) == 1
    code = compile(ast.Expression(body=found[0]), relative, "eval")
    return eval(code, {"deriv": deriv, "fmt": lambda value, spec: format(value, spec)})


BOOK_LABEL = "\u062f\u0641\u062a\u0631 \u0633\u0641\u0627\u0631\u0634"


@pytest.mark.parametrize("relative,book_text", [("app.py", "+0.250"), ("panel.py", "+0.25")])
def test_the_screens_show_a_dash_for_unavailable_values(relative, book_text):
    empty = {"funding_rate": None, "book_imbalance": None}
    full = {"funding_rate": 0.0001, "book_imbalance": 0.25}
    assert metric_value(relative, "Funding", empty) == "\u2014"
    assert metric_value(relative, BOOK_LABEL, empty) == "\u2014"
    assert metric_value(relative, "Funding", full) == "0.0100%"
    assert metric_value(relative, BOOK_LABEL, full) == book_text
