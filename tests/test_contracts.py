import ast
from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from src.contracts import (
    Candle,
    ContractError,
    DataQualityReport,
    DataStatus,
    Decision,
    DerivativeMetric,
    DerivativeObservation,
    DirectionalBias,
    DirectionalState,
    EvidenceFamily,
    EvidenceItem,
    FinalDecision,
    InstrumentType,
    MarketRegime,
    MarketSnapshot,
    MarketStatus,
    OrderBookSnapshot,
    PolicyStatus,
    SetupStatus,
    Side,
    StrategyPolicy,
    compute_spread_bps,
)

T0 = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
H64 = "a" * 64
H40 = "b" * 40
NAIVE = datetime(2026, 12, 1, 11, 0)
PLUS3 = timezone(timedelta(hours=3))


def rejects(factory, pattern, **kw):
    with pytest.raises(ContractError, match=pattern):
        factory(**kw)


def candle(**kw):
    base = dict(
        venue="binance_usdm", symbol="BTCUSDT", instrument_type=InstrumentType.PERPETUAL, timeframe="1h",
        open_time=T0 - timedelta(hours=1), close_time=T0, open=100.0, high=102.0, low=99.0, close=101.0,
        volume=10.0, price_unit="USDT", volume_unit="BTC", event_time=T0, received_at=T0, raw_hash=H64,
        source_version="v1", is_closed=True, quality_status=DataStatus.VALID,
    )
    base.update(kw)
    return Candle(**base)


def deriv(**kw):
    base = dict(
        venue="binance_usdm", symbol="BTCUSDT", metric=DerivativeMetric.FUNDING_RATE, value=0.0001,
        unit="rate_per_8h", event_time=T0, received_at=T0, raw_hash=H64, quality_status=DataStatus.VALID,
    )
    base.update(kw)
    return DerivativeObservation(**base)


def book(**kw):
    base = dict(
        venue="binance_usdm", symbol="BTCUSDT", event_time=T0, received_at=T0,
        bids=[(100.0, 1.0), (99.9, 2.0)], asks=[(100.1, 1.5), (100.2, 1.0)], tick_size=0.1,
        quantity_unit="BTC", best_bid=100.0, best_ask=100.1, spread_bps=compute_spread_bps(100.0, 100.1),
        depth_notional_by_band={"25bps": 2500.0, "10bps": 1000.0}, is_snapshot_complete=True,
        is_sequence_valid=False, quality_status=DataStatus.VALID, raw_hash=H64,
    )
    base.update(kw)
    return OrderBookSnapshot(**base)


def quality(**kw):
    base = dict(data_status=DataStatus.VALID, reasons=[], checked_at=T0,
                per_source_age_ms={"binance_usdm": 1500.0}, missing_rows=0, duplicate_rows=0, clock_skew_ms=20.0)
    base.update(kw)
    return DataQualityReport(**base)


def snap(**kw):
    c1 = candle(open_time=T0 - timedelta(hours=2), close_time=T0 - timedelta(hours=1),
                received_at=T0 - timedelta(hours=1))
    c2 = candle()
    base = dict(as_of_time_utc=T0, candles={"1h": [c1, c2]}, derivatives=[deriv()], quality=quality(),
                input_hash=H64, raw_data_hashes=[H64])
    base.update(kw)
    return MarketSnapshot(**base)


def evidence(**kw):
    base = dict(
        family=EvidenceFamily.PRICE, feature_name="ema20_minus_ema50_pct", value=0.4, unit="percent",
        directional_state=DirectionalState.BULL, source_refs=["candle:1h:2026-12-01T11:00Z"], event_time=T0,
        received_at=T0, age_ms=1000.0, quality=DataStatus.VALID, limitations=[],
        correlation_group="price_trend", feature_version="1", input_hash=H64,
    )
    base.update(kw)
    return EvidenceItem(**base)


def policy(**kw):
    base = dict(
        strategy_id="trend_v1", version="1", allowed_sides=[Side.LONG], valid_regimes=[MarketRegime.TREND_UP],
        entry_semantics="next 1m open after the decision", exit_semantics="stop 1R, target 2R",
        max_holding_hours=72, round_trip_cost_pct=0.16, preregistration_id="PREREG-X", code_hash=H64,
        expires_at=T0 + timedelta(days=30), status=PolicyStatus.PASS,
    )
    base.update(kw)
    return StrategyPolicy(**base)


def long_decision(**kw):
    base = dict(
        decision_id="d-1", decision_time_utc=T0, as_of_time_utc=T0, engine_version="0.3", git_sha=H40,
        config_hash=H64, input_hash=H64, raw_data_hashes=[H64], data_status=DataStatus.VALID,
        market_status=MarketStatus.TRADEABLE, market_regime=MarketRegime.TREND_UP,
        directional_bias=DirectionalBias.BULLISH, setup_status=SetupStatus.VALID_LONG,
        final_decision=FinalDecision.LONG, evidence=[evidence()], conflicts=[], warnings=[],
        reasons=["setup valid"], strategy_id="trend_v1", strategy_version="1", policy_hash=H64,
        policy_status=PolicyStatus.PASS,
    )
    base.update(kw)
    return Decision(**base)


def short_decision(**kw):
    base = dict(directional_bias=DirectionalBias.BEARISH, setup_status=SetupStatus.VALID_SHORT,
                final_decision=FinalDecision.SHORT, market_regime=MarketRegime.TREND_DOWN)
    base.update(kw)
    return long_decision(**base)


def no_trade(**kw):
    base = dict(
        data_status=DataStatus.INVALID, market_status=MarketStatus.UNKNOWN, market_regime=MarketRegime.UNKNOWN,
        directional_bias=DirectionalBias.NOT_ASSESSED, setup_status=SetupStatus.NO_ENTRY,
        final_decision=FinalDecision.NO_TRADE, evidence=[], raw_data_hashes=[], reasons=["data not valid"],
        strategy_id=None, strategy_version=None, policy_hash=None, policy_status=None,
    )
    base.update(kw)
    return long_decision(**base)


# ---------------------------------------------------------------- enums


def test_state_sets_are_the_documented_ones():
    assert {m.value for m in FinalDecision} == {"LONG", "SHORT", "NO_TRADE"}
    assert {m.value for m in SetupStatus} == {"VALID_LONG", "VALID_SHORT", "NO_ENTRY"}
    assert {m.value for m in DataStatus} == {"VALID", "INVALID", "STALE", "INCOMPLETE", "CONFLICTED", "UNSYNCED"}
    assert "NOT_ASSESSED" in {m.value for m in DirectionalBias}
    assert {m.value for m in PolicyStatus} == {"PASS", "FAIL", "INCONCLUSIVE"}


# ---------------------------------------------------------------- candle


def test_valid_candle_and_string_enums_are_coerced():
    c = candle(instrument_type="PERPETUAL", quality_status="VALID")
    assert c.instrument_type is InstrumentType.PERPETUAL and c.quality_status is DataStatus.VALID
    assert c.close_time - c.open_time == timedelta(hours=1)


def test_candle_is_immutable_and_replace_revalidates():
    c = candle()
    with pytest.raises(FrozenInstanceError):
        c.close = 5.0
    assert replace(c, close=100.5).close == 100.5
    with pytest.raises(ContractError, match="positive"):
        replace(c, close=0.0)


def test_candle_accepts_optional_fields():
    c = candle(quote_volume=1000.0, taker_buy_base=4.0, taker_buy_quote=400.0, trade_count=12)
    assert c.trade_count == 12 and c.taker_buy_base == 4.0


def test_open_candle_can_be_built_but_is_marked_open():
    assert candle(is_closed=False).is_closed is False


CANDLE_BAD = [
    ("naive_open_time", dict(open_time=NAIVE), "naive"),
    ("not_utc", dict(open_time=datetime(2026, 12, 1, 14, 0, tzinfo=PLUS3)), "must be UTC"),
    ("nan_price", dict(open=float("nan")), "finite"),
    ("inf_price", dict(high=float("inf")), "finite"),
    ("zero_price", dict(close=0.0), "positive"),
    ("negative_volume", dict(volume=-1.0), "not be negative"),
    ("close_above_high", dict(high=100.5), "OHLC"),
    ("open_below_low", dict(low=100.5), "OHLC"),
    ("wrong_length", dict(close_time=T0 + timedelta(minutes=1)), "close_time"),
    ("misaligned", dict(open_time=T0 - timedelta(minutes=30), close_time=T0 + timedelta(minutes=30)), "aligned"),
    ("unknown_timeframe", dict(timeframe="2h"), "timeframe"),
    ("taker_above_volume", dict(taker_buy_base=11.0), "taker_buy_base"),
    ("bad_hash", dict(raw_hash="xyz"), "raw_hash"),
    ("is_closed_not_bool", dict(is_closed="yes"), "is_closed"),
    ("blank_unit", dict(price_unit=" "), "price_unit"),
    ("negative_trades", dict(trade_count=-1), "trade_count"),
    ("bool_trades", dict(trade_count=True), "integer"),
    ("bad_quality", dict(quality_status="FINE"), "quality_status"),
    ("bad_instrument", dict(instrument_type="SWAPLET"), "instrument_type"),
]


@pytest.mark.parametrize("kw,pattern", [(c[1], c[2]) for c in CANDLE_BAD], ids=[c[0] for c in CANDLE_BAD])
def test_invalid_candles_are_rejected(kw, pattern):
    rejects(candle, pattern, **kw)


# ---------------------------------------------------------------- derivative observation


def test_funding_can_be_negative():
    assert deriv(value=-0.0003).value == -0.0003


DERIV_BAD = [
    ("nan", dict(value=float("nan")), "finite"),
    ("negative_open_interest", dict(metric=DerivativeMetric.OPEN_INTEREST, value=-1.0), "not be negative"),
    ("zero_mark_price", dict(metric=DerivativeMetric.MARK_PRICE, value=0.0), "positive"),
    ("window_reversed", dict(valid_from=T0, valid_until=T0 - timedelta(hours=1)), "valid_from"),
    ("blank_unit", dict(unit=""), "unit"),
    ("naive_received_at", dict(received_at=NAIVE), "naive"),
    ("bad_metric", dict(metric="BASIS_POINTS"), "metric"),
]


@pytest.mark.parametrize("kw,pattern", [(c[1], c[2]) for c in DERIV_BAD], ids=[c[0] for c in DERIV_BAD])
def test_invalid_derivative_observations_are_rejected(kw, pattern):
    rejects(deriv, pattern, **kw)


# ---------------------------------------------------------------- order book


def test_valid_book_is_normalised():
    b = book()
    assert b.bids[0] == (100.0, 1.0) and b.depth_notional_by_band == (("10bps", 1000.0), ("25bps", 2500.0))
    assert replace(b, tick_size=0.5).tick_size == 0.5


def test_incomplete_book_is_allowed_only_with_a_non_valid_status():
    assert book(is_snapshot_complete=False, quality_status=DataStatus.INCOMPLETE).quality_status is DataStatus.INCOMPLETE


BOOK_BAD = [
    ("crossed", dict(bids=[(100.2, 1.0), (100.0, 1.0)], best_bid=100.2, spread_bps=0.0), "crossed"),
    ("bids_not_descending", dict(bids=[(99.9, 1.0), (100.0, 1.0)]), "descending"),
    ("asks_not_ascending", dict(asks=[(100.2, 1.0), (100.1, 1.0)]), "ascending"),
    ("zero_quantity", dict(bids=[(100.0, 0.0)]), "positive"),
    ("best_bid_mismatch", dict(best_bid=99.95), "best_bid"),
    ("spread_mismatch", dict(spread_bps=50.0), "spread_bps"),
    ("empty_bids", dict(bids=[]), "at least one"),
    ("valid_but_incomplete", dict(is_snapshot_complete=False), "complete"),
    ("negative_sequence", dict(sequence_id=-1), "sequence_id"),
    ("zero_tick", dict(tick_size=0.0), "positive"),
    ("negative_band_depth", dict(depth_notional_by_band={"10bps": -1.0}), "negative"),
]


@pytest.mark.parametrize("kw,pattern", [(c[1], c[2]) for c in BOOK_BAD], ids=[c[0] for c in BOOK_BAD])
def test_invalid_books_are_rejected(kw, pattern):
    rejects(book, pattern, **kw)


# ---------------------------------------------------------------- data quality report


def test_quality_report_rules():
    assert quality().data_status is DataStatus.VALID
    assert quality(data_status=DataStatus.STALE, reasons=["no update for 3 intervals"]).reasons == ("no update for 3 intervals",)
    rejects(DataQualityReport, "reason", **{**dict(data_status=DataStatus.INVALID, reasons=[], checked_at=T0,
                                                   per_source_age_ms={}, missing_rows=0, duplicate_rows=0)})
    rejects(quality, "missing_rows", missing_rows=2)
    rejects(quality, "per_source_age_ms", per_source_age_ms={"x": -1.0})
    rejects(quality, "clock_skew_ms", clock_skew_ms=float("nan"))
    rejects(quality, "naive", checked_at=NAIVE)


# ---------------------------------------------------------------- market snapshot


def test_valid_snapshot_and_replace_keeps_nested_structures():
    s = snap()
    assert len(s.candles_for("1h")) == 2 and s.candles_for("4h") == ()
    assert replace(s, input_hash=H64).candles_for("1h") == s.candles_for("1h")


def test_snapshot_accepts_a_book_received_before_the_cutoff():
    assert snap(order_book=book()).order_book is not None


def test_snapshot_rejections():
    c1 = candle(open_time=T0 - timedelta(hours=2), close_time=T0 - timedelta(hours=1), received_at=T0 - timedelta(hours=1))
    c2 = candle()
    rejects(snap, "open candle", candles={"1h": [candle(is_closed=False)]})
    rejects(snap, "closes after", as_of_time_utc=T0 - timedelta(minutes=30))
    rejects(snap, "received after", candles={"1h": [c1, candle(received_at=T0 + timedelta(seconds=1))]})
    rejects(snap, "strictly increasing", candles={"1h": [c2, c1]})
    rejects(snap, "strictly increasing", candles={"1h": [c2, c2]})
    rejects(snap, "timeframe", candles={"4h": [c1, c2]})
    rejects(snap, "timeframe", candles={"2h": [c1, c2]})
    rejects(snap, "at least one candle", candles={"1h": []})
    rejects(snap, "naive", as_of_time_utc=datetime(2026, 12, 1, 12, 0))
    rejects(snap, "raw_data_hashes", raw_data_hashes=[])
    rejects(snap, "received after", derivatives=[deriv(received_at=T0 + timedelta(seconds=1))])
    rejects(snap, "received after", order_book=book(received_at=T0 + timedelta(seconds=1)))
    rejects(snap, "Candle", candles={"1h": ["not a candle"]})


def test_snapshot_without_raw_hashes_is_allowed_only_when_data_is_not_valid():
    q = quality(data_status=DataStatus.INCOMPLETE, reasons=["missing candle"], missing_rows=1)
    assert snap(quality=q, raw_data_hashes=[]).raw_data_hashes == ()


# ---------------------------------------------------------------- evidence


def test_evidence_valid_cases():
    assert evidence().directional_state is DirectionalState.BULL
    assert evidence(family="DERIVATIVES").family is EvidenceFamily.DERIVATIVES
    info = evidence(directional_state=DirectionalState.INFORMATIONAL, value=None, source_refs=[])
    assert info.value is None
    gone = evidence(directional_state=DirectionalState.UNAVAILABLE, value=None, quality=DataStatus.STALE)
    assert gone.quality is DataStatus.STALE


EVIDENCE_BAD = [
    ("bull_on_stale_data", dict(quality=DataStatus.STALE), "VALID"),
    ("bull_without_value", dict(value=None), "value"),
    ("bull_without_source", dict(source_refs=[]), "source_refs"),
    ("neutral_without_value", dict(directional_state=DirectionalState.NEUTRAL, value=None), "NEUTRAL"),
    ("neutral_on_bad_data", dict(directional_state=DirectionalState.NEUTRAL, quality=DataStatus.INVALID), "NEUTRAL"),
    ("unavailable_with_value", dict(directional_state=DirectionalState.UNAVAILABLE, quality=DataStatus.STALE), "UNAVAILABLE"),
    ("unavailable_but_valid", dict(directional_state=DirectionalState.UNAVAILABLE, value=None), "UNAVAILABLE"),
    ("no_correlation_group", dict(correlation_group=""), "correlation_group"),
    ("negative_age", dict(age_ms=-1.0), "age_ms"),
    ("nan_value", dict(value=float("nan")), "finite"),
    ("bad_hash", dict(input_hash="1234"), "input_hash"),
]


@pytest.mark.parametrize("kw,pattern", [(c[1], c[2]) for c in EVIDENCE_BAD], ids=[c[0] for c in EVIDENCE_BAD])
def test_invalid_evidence_is_rejected(kw, pattern):
    rejects(evidence, pattern, **kw)


# ---------------------------------------------------------------- strategy policy


def test_policy_permits_only_inside_its_limits():
    p = policy()
    assert p.permits(Side.LONG, MarketRegime.TREND_UP, T0)
    assert not p.permits(Side.SHORT, MarketRegime.TREND_UP, T0)
    assert not p.permits(Side.LONG, MarketRegime.RANGE, T0)
    assert not p.permits(Side.LONG, MarketRegime.TREND_UP, T0 + timedelta(days=31))
    assert not policy(status=PolicyStatus.FAIL).permits(Side.LONG, MarketRegime.TREND_UP, T0)
    assert not policy(status=PolicyStatus.INCONCLUSIVE).permits(Side.LONG, MarketRegime.TREND_UP, T0)
    rejects(p.permits, "naive", side=Side.LONG, regime=MarketRegime.TREND_UP, at=NAIVE)


def test_short_needs_a_recorded_approval():
    rejects(policy, "short_approval_ref", allowed_sides=[Side.LONG, Side.SHORT])
    assert Side.SHORT in policy(allowed_sides=[Side.SHORT], short_approval_ref="OWNER-APPROVAL-1").allowed_sides


POLICY_BAD = [
    ("pass_without_sides", dict(allowed_sides=[]), "allowed_sides"),
    ("pass_without_regimes", dict(valid_regimes=[]), "allowed_sides"),
    ("duplicate_sides", dict(allowed_sides=[Side.LONG, Side.LONG]), "duplicate"),
    ("naive_expiry", dict(expires_at=datetime(2027, 1, 1)), "naive"),
    ("zero_holding", dict(max_holding_hours=0), "positive"),
    ("negative_cost", dict(round_trip_cost_pct=-0.1), "negative"),
    ("bad_code_hash", dict(code_hash="abc"), "code_hash"),
    ("bad_status", dict(status="APPROVED"), "status"),
]


@pytest.mark.parametrize("kw,pattern", [(c[1], c[2]) for c in POLICY_BAD], ids=[c[0] for c in POLICY_BAD])
def test_invalid_policies_are_rejected(kw, pattern):
    rejects(policy, pattern, **kw)


def test_policy_that_is_not_pass_may_be_empty():
    assert policy(status=PolicyStatus.INCONCLUSIVE, allowed_sides=[], valid_regimes=[]).allowed_sides == ()


# ---------------------------------------------------------------- decision


def test_valid_decisions():
    assert long_decision().final_decision is FinalDecision.LONG
    assert short_decision().final_decision is FinalDecision.SHORT
    assert no_trade().final_decision is FinalDecision.NO_TRADE
    d = long_decision()
    assert d.confidence is None and d.executable is False
    with pytest.raises(FrozenInstanceError):
        d.final_decision = FinalDecision.SHORT


def test_policy_disabled_gives_no_trade_even_with_a_valid_setup():
    d = long_decision(final_decision=FinalDecision.NO_TRADE, policy_status=PolicyStatus.FAIL,
                      reasons=["policy disabled"])
    assert d.setup_status is SetupStatus.VALID_LONG and d.final_decision is FinalDecision.NO_TRADE


def test_bias_alone_is_not_an_entry():
    ok = long_decision(final_decision=FinalDecision.NO_TRADE, setup_status=SetupStatus.NO_ENTRY,
                       reasons=["no valid setup"])
    assert ok.directional_bias is DirectionalBias.BULLISH
    rejects(long_decision, "setup_status", setup_status=SetupStatus.NO_ENTRY)


DECISION_BAD = [
    ("confidence_given", dict(confidence=0.7), "confidence"),
    ("executable_true", dict(executable=True), "executable"),
    ("no_trade_without_reason", dict(final_decision=FinalDecision.NO_TRADE, reasons=[]), "reason"),
    ("invalid_data_but_long", dict(data_status=DataStatus.STALE), "data_status"),
    ("long_wrong_setup", dict(setup_status=SetupStatus.VALID_SHORT), "setup_status"),
    ("long_not_tradeable", dict(market_status=MarketStatus.NOT_TRADEABLE), "market_status"),
    ("long_bearish_bias", dict(directional_bias=DirectionalBias.BEARISH), "directional_bias"),
    ("long_without_policy", dict(strategy_id=None, strategy_version=None, policy_hash=None, policy_status=None), "policy"),
    ("long_policy_inconclusive", dict(policy_status=PolicyStatus.INCONCLUSIVE), "policy_status"),
    ("decision_before_as_of", dict(decision_time_utc=T0 - timedelta(seconds=1)), "decision_time_utc"),
    ("bad_git_sha", dict(git_sha="abc"), "git_sha"),
    ("valid_data_without_raw_hashes", dict(raw_data_hashes=[]), "raw_data_hashes"),
    ("evidence_not_an_item", dict(evidence=["x"]), "EvidenceItem"),
    ("naive_decision_time", dict(decision_time_utc=datetime(2026, 12, 1, 12, 0)), "naive"),
]


@pytest.mark.parametrize("kw,pattern", [(c[1], c[2]) for c in DECISION_BAD], ids=[c[0] for c in DECISION_BAD])
def test_invalid_decisions_are_rejected(kw, pattern):
    rejects(long_decision, pattern, **kw)


def test_short_contradicting_bias_is_rejected():
    rejects(short_decision, "directional_bias", directional_bias=DirectionalBias.BULLISH)


def test_missing_data_is_never_neutral_in_a_decision():
    rejects(no_trade, "NOT_ASSESSED", directional_bias=DirectionalBias.NEUTRAL)
    rejects(no_trade, "setup_status", setup_status=SetupStatus.VALID_LONG)
    rejects(no_trade, "data_status", final_decision=FinalDecision.LONG)


# ---------------------------------------------------------------- architecture


ALLOWED_IMPORTS = {"__future__", "collections", "dataclasses", "datetime", "enum", "math", "numbers", "re", "typing"}
FORBIDDEN_CALL_NAMES = {"open", "eval", "exec", "compile", "__import__"}
FORBIDDEN_ATTRS = {"now", "utcnow", "today", "environ", "getenv", "urlopen", "system", "popen"}


def contract_files():
    pkg = Path(__file__).resolve().parent.parent / "src" / "contracts"
    return sorted(pkg.glob("*.py"))


def test_contracts_import_only_the_standard_library_subset():
    files = contract_files()
    assert len(files) >= 5
    for f in files:
        tree = ast.parse(f.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] in ALLOWED_IMPORTS, f"{f.name} imports {alias.name}"
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                assert (node.module or "").split(".")[0] in ALLOWED_IMPORTS, f"{f.name} imports {node.module}"


def violations(source):
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Attribute) and node.attr in FORBIDDEN_ATTRS:
            found.append(f"line {node.lineno}: .{node.attr}")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_CALL_NAMES:
            found.append(f"line {node.lineno}: {node.func.id}()")
    return found


def test_the_detector_itself_catches_violations():
    assert violations("import datetime\nx = datetime.datetime.now()")
    assert violations("import os\nx = os.environ['A']")
    assert violations("x = open('f')")
    assert violations("x = 1\n") == []
    assert violations("x = a.timestamp()") == []


def test_contracts_do_not_read_the_clock_the_network_or_the_environment():
    for f in contract_files():
        assert violations(f.read_text(encoding="utf-8")) == [], f.name
