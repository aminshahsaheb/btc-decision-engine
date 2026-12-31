"""Quality gate, snapshot wiring and adapter errors (ENG-030). No network: every request is replaced."""
import warnings
from datetime import timezone, timedelta

import pandas as pd
import pytest
import requests

from src import data, decision, quality
from src.assessment import assess_data
from src.journal import input_fingerprint

NOW = pd.Timestamp("2026-11-11T01:07:00Z")
FREQ = {"15m": "15min", "1h": "1h", "4h": "4h"}
CFG = {
    "min_adx": 18.0, "min_atr_pct": 0.05, "max_atr_pct": 1.2, "min_volume_ratio": 0.8,
    "fee_pct_side": 0.05, "slippage_pct_side": 0.03, "min_net_rr": 1.5,
    "equity": 1000.0, "risk_pct": 0.5, "max_leverage": 2.0,
}


def at(seconds):
    """NOW shifted by whole seconds, built without a pandas Timedelta (it warns on pandas 2.3 with NumPy 2.5)."""
    return pd.Timestamp(int(NOW.timestamp()) + seconds, unit="s", tz="UTC")


def frame(tf, count=230, last_open=None):
    step = quality.TIMEFRAME_SECONDS[tf]
    newest = int(NOW.timestamp()) // step * step - step
    end = pd.Timestamp(newest, unit="s", tz="UTC") if last_open is None else pd.Timestamp(last_open)
    return pd.DataFrame({
        "time": pd.date_range(end=end, periods=count, freq=FREQ[tf]),
        "open": 100.0, "high": 103.0, "low": 99.0, "close": 101.0,
        "volume": 10.0, "taker_buy_base": 5.0, "taker_buy_quote": 500.0,
    })


def market(**changes):
    out = {tf: frame(tf) for tf in FREQ}
    out.update(changes)
    return out


def deriv(**changes):
    out = {"mark_price": 65000.0, "open_interest": 1234.0, "funding_rate": 0.0001, "book_imbalance": 0.0}
    out.update(changes)
    return out


def status(d=None, v=None, now=NOW):
    return assess_data(market() if d is None else d, deriv() if v is None else v, now=now)


def changed(column, value, row=100):
    df = frame("15m")
    df.loc[row, column] = value
    return df


def test_healthy_data_is_valid_and_builds_a_snapshot():
    result = status()
    assert result["status"] == "VALID" and result["reasons"] == [] and result["warnings"] == []
    assert result["quality"]["per_source_age_ms"]["candles:15m"] == 420000.0
    assert result["quality"]["missing_rows"] == 0 and result["quality"]["duplicate_rows"] == 0
    report, _ = quality.check_quality(market(), deriv(), NOW)
    snap = quality.build_snapshot(market(), deriv(), NOW, report)
    assert [len(snap.candles_for(tf)) for tf in FREQ] == [230, 230, 230]
    assert {o.metric.value for o in snap.derivatives} == {"MARK_PRICE", "OPEN_INTEREST", "FUNDING_RATE"}
    assert snap.order_book is None and len(snap.input_hash) == 64


@pytest.mark.parametrize("data_in", [
    {"15m": None, "1h": None, "4h": None},
    {},
    None,
], ids=["none-frames", "empty", "not-a-dict"])
def test_absent_timeframes_are_incomplete(data_in):
    assert assess_data(data_in, deriv(), now=NOW)["status"] == "INCOMPLETE"


def test_missing_column_and_short_history_are_incomplete():
    assert status(market(**{"1h": frame("1h").drop(columns=["low"])}))["status"] == "INCOMPLETE"
    assert status(market(**{"4h": frame("4h", count=219)}))["status"] == "INCOMPLETE"
    assert status(market(**{"4h": frame("4h", count=220)}))["status"] == "VALID"


def test_a_gap_is_incomplete_and_counted():
    result = status(market(**{"15m": frame("15m").drop(index=[100, 101]).reset_index(drop=True)}))
    assert result["status"] == "INCOMPLETE" and result["quality"]["missing_rows"] == 2


def test_identical_duplicate_is_invalid_and_differing_duplicate_is_conflicted():
    base = frame("15m")
    same = pd.concat([base.iloc[:101], base.iloc[[100]], base.iloc[101:]]).reset_index(drop=True)
    result = status(market(**{"15m": same}))
    assert result["status"] == "INVALID" and result["quality"]["duplicate_rows"] == 1
    other = same.copy()
    other.loc[101, "close"] = 101.5
    result = status(market(**{"15m": other}))
    assert result["status"] == "CONFLICTED" and result["quality"]["duplicate_rows"] == 1


BAD_FRAMES = {
    "nan_close": lambda: changed("close", float("nan")),
    "infinite_volume": lambda: changed("volume", float("inf")),
    "zero_price": lambda: changed("low", 0.0),
    "high_below_close": lambda: changed("high", 100.5),
    "low_above_open": lambda: changed("low", 100.5),
    "negative_volume": lambda: changed("volume", -1.0),
    "taker_above_volume": lambda: changed("taker_buy_base", 11.0),
    "off_grid": lambda: frame("15m").assign(time=lambda d: pd.to_datetime([int(t.timestamp()) + 60 for t in d["time"]], unit="s", utc=True)),
    "naive": lambda: frame("15m").assign(time=lambda d: d["time"].dt.tz_localize(None)),
    "not_utc": lambda: frame("15m").assign(time=lambda d: d["time"].dt.tz_convert(timezone(timedelta(hours=3)))),
    "out_of_order": lambda: frame("15m").iloc[::-1].reset_index(drop=True),
    "forming_candle": lambda: frame("15m", last_open="2026-11-11T01:00:00Z"),
}


@pytest.mark.parametrize("name", list(BAD_FRAMES))
def test_impossible_candles_are_invalid(name):
    assert status(market(**{"15m": BAD_FRAMES[name]()}))["status"] == "INVALID"


def test_old_data_is_stale():
    result = status(now=at(36000))
    assert result["status"] == "STALE" and any("stale" in r for r in result["reasons"])


def test_publication_grace_allows_the_previous_candle_for_sixty_seconds():
    d = {"15m": frame("15m", last_open="2026-11-11T00:30:00Z"),
         "1h": frame("1h", last_open="2026-11-10T23:00:00Z"),
         "4h": frame("4h", last_open="2026-11-10T20:00:00Z")}
    assert quality.check_quality(d, deriv(), pd.Timestamp("2026-11-11T01:00:30Z"))[0].data_status.value == "VALID"
    assert quality.check_quality(d, deriv(), pd.Timestamp("2026-11-11T01:01:30Z"))[0].data_status.value == "STALE"


def test_a_higher_timeframe_ahead_of_the_decision_candle_is_unsynced():
    d = {"15m": frame("15m", last_open="2026-11-11T00:30:00Z"),
         "1h": frame("1h", last_open="2026-11-11T00:00:00Z"),
         "4h": frame("4h", last_open="2026-11-10T20:00:00Z")}
    report, _ = quality.check_quality(d, deriv(), pd.Timestamp("2026-11-11T01:00:30Z"))
    assert report.data_status.value == "UNSYNCED"


def test_a_higher_timeframe_lagging_the_decision_candle_is_stale():
    result = status(market(**{"1h": frame("1h", last_open="2026-11-10T23:00:00Z")}))
    assert result["status"] == "STALE"


def test_clock_skew_beyond_the_limit_is_unsynced():
    result = status(v=deriv(source_time=at(-45), received_at=NOW))
    assert result["status"] == "UNSYNCED" and result["quality"]["clock_skew_ms"] == 45000.0


def test_old_derivative_values_are_stale():
    old = at(-120)
    assert status(v=deriv(source_time=old, received_at=old))["status"] == "STALE"
    assert status(v=deriv(received_at=old))["status"] == "STALE"


def test_fresh_derivative_times_are_kept_apart_in_the_snapshot():
    v = deriv(source_time=at(-1), received_at=NOW)
    report, _ = quality.check_quality(market(), v, NOW)
    obs = quality.build_snapshot(market(), v, NOW, report).derivatives[0]
    assert obs.event_time == at(-1) and obs.received_at == NOW
    ahead = deriv(source_time=at(2), received_at=NOW)
    assert status(v=ahead)["status"] == "VALID"
    report, _ = quality.check_quality(market(), ahead, NOW)
    assert quality.build_snapshot(market(), ahead, NOW, report).derivatives[0].event_time == NOW


def test_receive_times_after_the_decision_time_and_naive_times_are_invalid():
    assert status(v=deriv(received_at=at(1)))["status"] == "INVALID"
    assert status(v=deriv(source_time=pd.Timestamp("2026-11-11T01:07:00"), received_at=NOW))["status"] == "INVALID"
    late = market()
    late["15m"].attrs["received_at"] = at(1)
    result = status(late)
    assert result["status"] == "INVALID" and any("snapshot contract" in r for r in result["reasons"])


def test_required_values_block_and_information_only_values_do_not():
    for key in ("mark_price", "open_interest"):
        assert status(v=deriv(**{key: None}))["status"] == "INVALID"
    assert status(v=deriv(mark_price=0.0))["status"] == "INVALID"
    result = status(v=deriv(funding_rate=None, book_imbalance=None))
    assert result["status"] == "VALID" and len(result["warnings"]) == 2


def test_the_most_severe_status_wins():
    gap = frame("15m").drop(index=[100]).reset_index(drop=True)
    broken = gap.copy()
    broken.loc[10, "close"] = float("nan")
    assert status(market(**{"15m": broken}))["status"] == "INVALID"
    assert status(market(**{"15m": gap}), now=at(36000))["status"] == "INCOMPLETE"


def test_a_naive_decision_time_is_refused():
    with pytest.raises(ValueError):
        quality.check_quality(market(), deriv(), pd.Timestamp("2026-11-11T01:07:00"))


NOT_VALID = {
    "INVALID": (lambda: market(**{"15m": changed("close", float("nan"))}), deriv, NOW),
    "INCOMPLETE": (lambda: market(**{"15m": frame("15m").drop(index=[5])}), deriv, NOW),
    "STALE": (market, deriv, at(36000)),
    "UNSYNCED": (market, lambda: deriv(source_time=at(-45), received_at=NOW), NOW),
    "CONFLICTED": (lambda: market(**{"15m": pd.concat([frame("15m"), frame("15m").tail(1).assign(close=102.0)])}),
                   deriv, NOW),
}


@pytest.mark.parametrize("expected", list(NOT_VALID))
def test_every_status_other_than_valid_gives_no_trade(expected):
    make_data, make_deriv, now = NOT_VALID[expected]
    result = decision.decide(make_data(), make_deriv(), CFG, now=now)
    assert result["data"]["status"] == expected
    assert result["label"] == "NO TRADE" and result["setup"]["status"] == "NO_ENTRY"
    assert result["executable"] is False and result["error"] is None


def test_fetch_times_do_not_change_the_manual_fingerprint():
    base = input_fingerprint(market(), deriv(), CFG)
    timed = deriv(source_time=NOW, received_at=NOW, snapshot_time=NOW)
    assert input_fingerprint(market(), timed, CFG) == base
    assert input_fingerprint(market(), deriv(mark_price=65001.0), CFG) != base


class Response:
    def __init__(self, status_code=200, body=None, broken=False):
        self.status_code, self.body, self.broken = status_code, body, broken

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"status {self.status_code}")

    def json(self):
        if self.broken:
            raise ValueError("cut off")
        return self.body


def fake_session(monkeypatch, outcomes):
    calls, waits = [], []

    def get(url, params=None, timeout=None):
        calls.append(url)
        outcome = outcomes[min(len(calls), len(outcomes)) - 1]
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome

    monkeypatch.setattr(data.SESSION, "get", get)
    monkeypatch.setattr(data, "_sleep", waits.append)
    return calls, waits


ERRORS = {
    "timeout": (requests.Timeout("slow"), "TIMEOUT", 3),
    "network": (requests.ConnectionError("down"), "NETWORK", 3),
    "server": (Response(503), "SERVER", 3),
    "rate_limit": (Response(429), "RATE_LIMIT", 1),
    "banned": (Response(418), "RATE_LIMIT", 1),
    "restricted": (Response(451), "HTTP", 1),
    "partial": (Response(200, broken=True), "PARTIAL", 1),
    "content": (Response(200, body={"code": -1121, "msg": "bad symbol"}), "CONTENT", 1),
}


@pytest.mark.parametrize("name", list(ERRORS))
def test_request_errors_are_told_apart_and_retried_only_when_safe(monkeypatch, name):
    outcome, kind, expected_calls = ERRORS[name]
    calls, waits = fake_session(monkeypatch, [outcome])
    with pytest.raises(data.SourceError) as caught:
        data.get_json("/fapi/v1/premiumIndex")
    assert caught.value.kind == kind and len(calls) == expected_calls
    assert waits == list(data.RETRY_DELAYS[: expected_calls - 1])
    assert isinstance(caught.value, requests.RequestException) and isinstance(caught.value, RuntimeError)


def test_one_timeout_then_success_returns_the_real_answer(monkeypatch):
    calls, waits = fake_session(monkeypatch, [requests.Timeout("slow"), Response(200, body={"markPrice": "1"})])
    assert data.get_json("/fapi/v1/premiumIndex") == {"markPrice": "1"}
    assert len(calls) == 2 and waits == [1.0]


def test_the_optional_order_book_is_not_retried(monkeypatch):
    calls, waits = fake_session(monkeypatch, [requests.Timeout("slow")])
    with pytest.raises(data.SourceError):
        data.get_json("/fapi/v1/depth")
    assert len(calls) == 1 and waits == []


@pytest.mark.parametrize("given,expected", [
    (1794359219000, at(-1)), (None, None), ("x", None), (True, None), (-5, None),
], ids=["ms", "none", "text", "bool", "negative"])
def test_the_adapter_records_source_and_receive_times(monkeypatch, given, expected):
    premium = {"lastFundingRate": "0.0001", "markPrice": "65000"}
    if given is not None:
        premium["time"] = given
    table = {
        "/fapi/v1/premiumIndex": premium,
        "/fapi/v1/openInterest": {"openInterest": "1234"},
        "/fapi/v1/depth": {"bids": [["1", "1"]], "asks": [["2", "1"]]},
    }
    monkeypatch.setattr(data, "get_json", lambda path, params=None: table[path])
    monkeypatch.setattr(data, "utc_now", lambda: NOW)
    result = data.fetch_derivatives_snapshot()
    assert result["received_at"] == NOW and result["source_time"] == expected


def test_fetched_candles_carry_their_receive_time(monkeypatch):
    newest = int(pd.Timestamp.now(tz="UTC").timestamp()) // 900 * 900 - 900
    rows = [[t * 1000, "100", "103", "99", "101", "10", t * 1000 + 899999, "0", 1, "5", "500", "0"]
            for t in range(newest - 229 * 900, newest + 1, 900)]
    monkeypatch.setattr(data, "get_json", lambda path, params=None: rows)
    monkeypatch.setattr(data, "utc_now", lambda: NOW)
    assert data.fetch_klines("15m").attrs["received_at"] == NOW


def test_the_gate_raises_no_deprecation_warning():
    data_in, deriv_in = market(), deriv(source_time=NOW, received_at=NOW)
    with warnings.catch_warnings():
        warnings.simplefilter("error", DeprecationWarning)
        report, _ = quality.check_quality(data_in, deriv_in, NOW)
        quality.build_snapshot(data_in, deriv_in, NOW, report)
