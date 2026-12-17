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
SEC = timedelta(seconds=1)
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


def older_candle(**kw):
    base = dict(open_time=T0 - timedelta(hours=2), close_time=T0 - timedelta(hours=1),
                event_time=T0 - timedelta(hours=1), received_at=T0 - timedelta(hours=1))
    base.update(kw)
    return candle(**base)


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
        is_sequence_valid=True, quality_status=DataStatus.VALID, raw_hash=H64, sequence_id=1000,
    )
    base.update(kw)
    return OrderBookSnapshot(**base)


def quality(**kw):
    base = dict(data_status=DataStatus.VALID, reasons=[], checked_at=T0,
                per_source_age_ms={"binance_usdm": 1500.0}, missing_rows=0, duplicate_rows=0, clock_skew_ms=20.0)
    base.update(kw)
    return DataQualityReport(**base)


def snap(**kw):
    base = dict(as_of_time_utc=T0, candles={"1h": [older_candle(), candle()]}, derivatives=[deriv()],
                quality=quality(), input_hash=H64, raw_data_hashes=[H64])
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


def short_policy(**kw):
    base = dict(allowed_sides=[Side.SHORT], valid_regimes=[MarketRegime.TREND_DOWN],
                short_approval_ref="OWNER-APPROVAL-1")
    base.update(kw)
    return policy(**base)


def long_decision(**kw):
    base = dict(
        decision_id="d-1", decision_time_utc=T0, as_of_time_utc=T0, engine_version="0.3", git_sha=H40,
        config_hash=H64, input_hash=H64, raw_data_hashes=[H64], data_status=DataStatus.VALID,
        market_status=MarketStatus.TRADEABLE, market_regime=MarketRegime.TREND_UP,
        directional_bias=DirectionalBias.BULLISH, setup_status=SetupStatus.VALID_LONG,
        final_decision=FinalDecision.LONG, evidence=[evidence()], conflicts=[], warnings=[],
        reasons=["setup valid"], policy=policy(), strategy_id="trend_v1", strategy_version="1",
        policy_hash=H64, policy_status=PolicyStatus.PASS,
    )
    base.update(kw)
    return Decision(**base)


def short_decision(**kw):
    base = dict(directional_bias=DirectionalBias.BEARISH, setup_status=SetupStatus.VALID_SHORT,
                final_decision=FinalDecision.SHORT, market_regime=MarketRegime.TREND_DOWN,
                evidence=[evidence(directional_state=DirectionalState.BEAR)], policy=short_policy())
    base.update(kw)
    return long_decision(**base)


def no_trade(**kw):
    base = dict(
        data_status=DataStatus.INVALID, market_status=MarketStatus.UNKNOWN, market_regime=MarketRegime.UNKNOWN,
        directional_bias=DirectionalBias.NOT_ASSESSED, setup_status=SetupStatus.NO_ENTRY,
        final_decision=FinalDecision.NO_TRADE, evidence=[], raw_data_hashes=[], reasons=["data not valid"],
        policy=None, strategy_id=None, strategy_version=None, policy_hash=None, policy_status=None,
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
    ("valid_without_sequence_continuity", dict(is_sequence_valid=False), "is_sequence_valid"),
    ("valid_without_sequence_id", dict(sequence_id=None), "sequence_id"),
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
    rejects(DataQualityReport, "reason", **dict(data_status=DataStatus.INVALID, reasons=[], checked_at=T0,
                                                per_source_age_ms={}, missing_rows=0, duplicate_rows=0))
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
    c1, c2 = older_candle(), candle()
    rejects(snap, "open candle", candles={"1h": [candle(is_closed=False)]})
    rejects(snap, "closes after", as_of_time_utc=T0 - timedelta(minutes=30))
    rejects(snap, "received after", candles={"1h": [c1, candle(received_at=T0 + SEC)]})
    rejects(snap, "strictly increasing", candles={"1h": [c2, c1]})
    rejects(snap, "strictly increasing", candles={"1h": [c2, c2]})
    rejects(snap, "timeframe", candles={"4h": [c1, c2]})
    rejects(snap, "timeframe", candles={"2h": [c1, c2]})
    rejects(snap, "at least one candle", candles={"1h": []})
    rejects(snap, "naive", as_of_time_utc=datetime(2026, 12, 1, 12, 0))
    rejects(snap, "raw_data_hashes", raw_data_hashes=[])
    rejects(snap, "received after", derivatives=[deriv(received_at=T0 + SEC)])
    rejects(snap, "received after", order_book=book(received_at=T0 + SEC))
    rejects(snap, "Candle", candles={"1h": ["not a candle"]})


def test_snapshot_without_raw_hashes_is_allowed_only_when_data_is_not_valid():
    q = quality(data_status=DataStatus.INCOMPLETE, reasons=["missing candle"], missing_rows=1)
    assert snap(quality=q, raw_data_hashes=[]).raw_data_hashes == ()


def test_snapshot_rejects_future_event_times():
    c1 = older_candle()
    rejects(snap, "event_time", candles={"1h": [c1, candle(event_time=T0 + SEC)]})
    rejects(snap, "event_time", derivatives=[deriv(event_time=T0 + SEC)])
    rejects(snap, "event_time", order_book=book(event_time=T0 + SEC))


def test_historical_snapshot_keeps_event_and_receive_time_apart():
    c1 = older_candle(received_at=T0 - timedelta(minutes=50))
    s = snap(as_of_time_utc=T0 + timedelta(hours=3), candles={"1h": [c1, candle()]})
    assert s.candles_for("1h")[0].event_time == T0 - timedelta(hours=1)
    assert s.candles_for("1h")[0].received_at == T0 - timedelta(minutes=50)


def test_validation_may_finish_after_the_data_cutoff():
    assert snap(quality=quality(checked_at=T0 + timedelta(hours=1))).quality.checked_at > T0


def test_a_valid_snapshot_needs_candle_data():
    rejects(snap, "needs candle data", candles={})


def test_a_valid_snapshot_cannot_contain_non_valid_components():
    c1 = older_candle()
    rejects(snap, "inside a VALID snapshot", candles={"1h": [older_candle(quality_status=DataStatus.STALE), candle()]})
    rejects(snap, "inside a VALID snapshot", candles={"1h": [c1, candle(quality_status=DataStatus.INVALID)]})
    rejects(snap, "inside a VALID snapshot", derivatives=[deriv(quality_status=DataStatus.STALE)])
    rejects(snap, "inside a VALID snapshot", derivatives=[deriv(quality_status=DataStatus.INVALID)])
    rejects(snap, "inside a VALID snapshot",
            order_book=book(quality_status=DataStatus.INCOMPLETE, is_snapshot_complete=False))


def test_a_non_valid_snapshot_may_carry_non_valid_components_and_no_candles():
    q = quality(data_status=DataStatus.INCOMPLETE, reasons=["stale and incomplete inputs"], missing_rows=1)
    s = snap(quality=q, raw_data_hashes=[],
             candles={"1h": [older_candle(quality_status=DataStatus.STALE), candle(quality_status=DataStatus.INVALID)]},
             derivatives=[deriv(quality_status=DataStatus.STALE)],
             order_book=book(quality_status=DataStatus.INCOMPLETE, is_snapshot_complete=False))
    assert s.quality.data_status is DataStatus.INCOMPLETE
    assert snap(quality=q, raw_data_hashes=[], candles={}).candles == ()


def test_optional_components_may_be_absent_in_a_valid_snapshot():
    s = snap(derivatives=[], order_book=None)
    assert s.derivatives == () and s.order_book is None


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


# ---------------------------------------------------------------- decision: basics


def test_valid_decisions():
    assert long_decision().final_decision is FinalDecision.LONG
    assert short_decision().final_decision is FinalDecision.SHORT
    assert no_trade().final_decision is FinalDecision.NO_TRADE
    d = long_decision()
    assert d.confidence is None and d.executable is False
    with pytest.raises(FrozenInstanceError):
        d.final_decision = FinalDecision.SHORT


def test_policy_disabled_gives_no_trade_even_with_a_valid_setup():
    d = long_decision(final_decision=FinalDecision.NO_TRADE, policy=policy(status=PolicyStatus.FAIL),
                      policy_status=PolicyStatus.FAIL, reasons=["policy disabled"])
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
    ("decision_before_as_of", dict(decision_time_utc=T0 - SEC), "decision_time_utc"),
    ("bad_git_sha", dict(git_sha="abc"), "git_sha"),
    ("valid_data_without_raw_hashes", dict(raw_data_hashes=[]), "raw_data_hashes"),
    ("evidence_not_an_item", dict(evidence=["x"]), "EvidenceItem"),
    ("naive_decision_time", dict(decision_time_utc=datetime(2026, 12, 1, 12, 0)), "naive"),
]


@pytest.mark.parametrize("kw,pattern", [(c[1], c[2]) for c in DECISION_BAD], ids=[c[0] for c in DECISION_BAD])
def test_invalid_decisions_are_rejected(kw, pattern):
    rejects(long_decision, pattern, **kw)


def test_missing_data_is_never_neutral_in_a_decision():
    rejects(no_trade, "NOT_ASSESSED", directional_bias=DirectionalBias.NEUTRAL)
    rejects(no_trade, "setup_status", setup_status=SetupStatus.VALID_LONG)
    rejects(no_trade, "data_status", final_decision=FinalDecision.LONG)


# ---------------------------------------------------------------- decision: correction A (policy link)


POLICY_LINK_BAD = [
    ("side_not_permitted", dict(policy=policy(allowed_sides=[Side.SHORT], short_approval_ref="X")), "policy:"),
    ("regime_not_permitted", dict(policy=policy(valid_regimes=[MarketRegime.RANGE])), "policy:"),
    ("status_fail", dict(policy=policy(status=PolicyStatus.FAIL), policy_status=PolicyStatus.FAIL), "policy:"),
    ("status_inconclusive",
     dict(policy=policy(status=PolicyStatus.INCONCLUSIVE), policy_status=PolicyStatus.INCONCLUSIVE), "policy:"),
    ("policy_expired_at_decision_time", dict(policy=policy(expires_at=T0)), "policy:"),
    ("strategy_id_mismatch", dict(strategy_id="other"), "strategy_id"),
    ("strategy_version_mismatch", dict(strategy_version="2"), "strategy_version"),
    ("policy_status_mismatch", dict(policy_status=PolicyStatus.FAIL), "policy_status"),
    ("strategy_fields_without_the_object", dict(policy=None), "policy"),
    ("policy_is_only_a_string", dict(policy="PASS"), "policy"),
    ("missing_policy_hash", dict(policy_hash=None), "policy_hash"),
]


@pytest.mark.parametrize("kw,pattern", [(c[1], c[2]) for c in POLICY_LINK_BAD], ids=[c[0] for c in POLICY_LINK_BAD])
def test_a_directional_decision_must_match_the_real_policy(kw, pattern):
    rejects(long_decision, pattern, **kw)


def test_policy_expiry_is_judged_at_the_decision_time_not_only_at_the_data_cutoff():
    rejects(long_decision, "policy:", decision_time_utc=T0 + timedelta(minutes=5),
            policy=policy(expires_at=T0 + timedelta(minutes=1)))
    assert long_decision(decision_time_utc=T0 + timedelta(minutes=5),
                         policy=policy(expires_at=T0 + timedelta(minutes=10))).decision_time_utc > T0


def test_a_short_decision_needs_a_policy_that_allows_short_and_the_regime():
    assert short_decision().policy.allowed_sides == (Side.SHORT,)
    rejects(short_decision, "policy:", policy=policy())
    rejects(short_decision, "policy:", policy=short_policy(valid_regimes=[MarketRegime.RANGE]))


def test_identity_fields_are_taken_from_the_policy_object():
    d = long_decision(strategy_id=None, strategy_version=None, policy_status=None)
    assert d.strategy_id == "trend_v1" and d.strategy_version == "1" and d.policy_status is PolicyStatus.PASS


def test_strategy_fields_without_a_policy_object_are_rejected_even_for_no_trade():
    rejects(no_trade, "policy", strategy_id="trend_v1")
    rejects(no_trade, "policy", policy_hash=H64)
    rejects(no_trade, "policy", policy_status=PolicyStatus.PASS)


# ---------------------------------------------------------------- decision: correction B (bias)


@pytest.mark.parametrize("bias", [DirectionalBias.NEUTRAL, DirectionalBias.NOT_ASSESSED, DirectionalBias.BEARISH])
def test_long_requires_a_bullish_bias(bias):
    rejects(long_decision, "directional_bias", directional_bias=bias)


@pytest.mark.parametrize("bias", [DirectionalBias.NEUTRAL, DirectionalBias.NOT_ASSESSED, DirectionalBias.BULLISH])
def test_short_requires_a_bearish_bias(bias):
    rejects(short_decision, "directional_bias", directional_bias=bias)


def test_matching_bias_is_accepted():
    assert long_decision().directional_bias is DirectionalBias.BULLISH
    assert short_decision().directional_bias is DirectionalBias.BEARISH


@pytest.mark.parametrize("bias", list(DirectionalBias))
def test_no_trade_is_valid_with_every_bias_when_the_data_is_valid(bias):
    d = long_decision(final_decision=FinalDecision.NO_TRADE, setup_status=SetupStatus.NO_ENTRY,
                      directional_bias=bias, reasons=["no valid setup"])
    assert d.directional_bias is bias


# ---------------------------------------------------------------- decision: corrections D and E (time, evidence)


EVIDENCE_NEEDED = [
    ("no_evidence", dict(evidence=[])),
    ("only_opposite_evidence", dict(evidence=[evidence(directional_state=DirectionalState.BEAR)])),
    ("only_informational_evidence",
     dict(evidence=[evidence(directional_state=DirectionalState.INFORMATIONAL, value=None, source_refs=[])])),
    ("only_unavailable_evidence",
     dict(evidence=[evidence(directional_state=DirectionalState.UNAVAILABLE, value=None, quality=DataStatus.STALE)])),
]


@pytest.mark.parametrize("kw", [c[1] for c in EVIDENCE_NEEDED], ids=[c[0] for c in EVIDENCE_NEEDED])
def test_long_needs_valid_bullish_evidence(kw):
    rejects(long_decision, "evidence:", **kw)


def test_short_needs_valid_bearish_evidence():
    rejects(short_decision, "evidence:", evidence=[])
    rejects(short_decision, "evidence:", evidence=[evidence()])


def test_directional_evidence_cannot_be_stale_or_invalid():
    rejects(evidence, "VALID", quality=DataStatus.STALE)
    rejects(evidence, "VALID", quality=DataStatus.INVALID)


def test_conflicting_evidence_is_kept_and_listed():
    d = long_decision(evidence=[evidence(), evidence(directional_state=DirectionalState.BEAR, feature_name="rsi")],
                      conflicts=["price trend versus momentum"])
    assert len(d.evidence) == 2 and d.conflicts == ("price trend versus momentum",)


def test_evidence_must_not_come_from_the_future():
    rejects(long_decision, "look-ahead", evidence=[evidence(event_time=T0 + SEC)])
    rejects(long_decision, "look-ahead", evidence=[evidence(received_at=T0 + SEC)])
    rejects(no_trade, "look-ahead", evidence=[evidence(event_time=T0 + SEC)])


def test_historical_evidence_with_correct_times_is_accepted():
    d = long_decision(evidence=[evidence(event_time=T0 - timedelta(hours=1), received_at=T0 - timedelta(minutes=59))])
    assert d.evidence[0].event_time < d.as_of_time_utc


# ---------------------------------------------------------------- architecture (a regression guard, not a sandbox)


ALLOWED_IMPORTS = {"__future__", "collections", "dataclasses", "datetime", "enum", "math", "numbers", "re", "typing"}
INTERNAL_MODULES = {"base", "enums", "market_types", "decision_types"}
FORBIDDEN_NAMES = {"open", "eval", "exec", "compile", "__import__", "getattr", "setattr", "delattr",
                   "globals", "locals", "vars", "__builtins__"}
FORBIDDEN_ATTRS = {"now", "utcnow", "today", "environ", "getenv", "urlopen", "system", "popen",
                   "__import__", "__builtins__", "__dict__", "__getattribute__"}


def import_violations(source):
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] not in ALLOWED_IMPORTS:
                    found.append(f"line {node.lineno}: import {alias.name}")
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0:
                if (node.module or "").split(".")[0] not in ALLOWED_IMPORTS:
                    found.append(f"line {node.lineno}: from {node.module} import")
            elif node.level == 1:
                if node.module is None:
                    for alias in node.names:
                        if alias.name not in INTERNAL_MODULES:
                            found.append(f"line {node.lineno}: from . import {alias.name}")
                elif node.module not in INTERNAL_MODULES:
                    found.append(f"line {node.lineno}: from .{node.module} import")
            else:
                found.append(f"line {node.lineno}: relative import leaves the package (level {node.level})")
    return found


def call_violations(source):
    """Listed syntactic forms only: a regression guard, not a proof that no clock, file or network access exists."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Attribute) and node.attr in FORBIDDEN_ATTRS:
            found.append(f"line {node.lineno}: .{node.attr}")
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id in FORBIDDEN_NAMES:
            found.append(f"line {node.lineno}: {node.id}")
    return found


IMPORT_OK = [
    "from .base import ContractError",
    "from .enums import DataStatus",
    "from . import enums",
    "from __future__ import annotations",
    "import math",
    "from collections.abc import Sequence",
    "from datetime import datetime",
]
IMPORT_BAD = [
    "from ..data import load_all",
    "from .. import data",
    "from ...src import x",
    "from . import data",
    "from .data import x",
    "from .base.sub import x",
    "import requests",
    "import os",
    "from os import environ",
    "from src.data import load_all",
    "import src.data",
    "import urllib.request",
    "from pandas import DataFrame",
    "import importlib",
]
CALL_BAD = [
    "import datetime\nx = datetime.datetime.now()",
    "import datetime\nx = datetime.datetime.utcnow()",
    "import datetime\nx = datetime.date.today()",
    "import os\nx = os.environ['A']",
    "import os\nx = os.getenv('A')",
    "import urllib.request\nx = urllib.request.urlopen('u')",
    "import os\nos.system('ls')",
    "import os\nx = os.popen('ls')",
    "x = open('f')",
    "x = eval('1')",
    "exec('1')",
    "x = compile('1', 'f', 'eval')",
    "x = __import__('os')",
    "from datetime import datetime\nnow = getattr(datetime, 'now')\nx = now()",
    "g = getattr\nx = g(1, 'a')",
    "x = __builtins__['open']",
    "from datetime import datetime\nx = datetime.__dict__['now']",
    "x = vars(1)",
    "x = globals()",
    "setattr(a, 'b', 1)",
    "from datetime import datetime\nnow = type.__getattribute__(datetime, 'now')\nx = now()",
]
CALL_OK = ["x = a.timestamp()", "import re\nx = re.compile('a')", "x = 1\n"]


@pytest.mark.parametrize("source", IMPORT_OK)
def test_allowed_imports_pass_the_detector(source):
    assert import_violations(source) == []


@pytest.mark.parametrize("source", IMPORT_BAD)
def test_forbidden_imports_are_caught_including_parent_level_relative_imports(source):
    assert import_violations(source) != []


@pytest.mark.parametrize("source", CALL_BAD)
def test_listed_forbidden_forms_are_caught_including_getattr_and_builtins_bypasses(source):
    assert call_violations(source) != []


@pytest.mark.parametrize("source", CALL_OK)
def test_harmless_code_passes_the_call_detector(source):
    assert call_violations(source) == []


def contract_files():
    pkg = Path(__file__).resolve().parent.parent / "src" / "contracts"
    return sorted(pkg.glob("*.py"))


def test_contract_package_files_are_present():
    names = {f.stem for f in contract_files()}
    assert {"__init__", "base", "enums", "market_types", "decision_types"} <= names


def test_contracts_import_only_the_standard_library_subset_and_their_own_modules():
    for f in contract_files():
        assert import_violations(f.read_text(encoding="utf-8")) == [], f.name


def test_contracts_do_not_use_listed_forbidden_syntax():
    for f in contract_files():
        assert call_violations(f.read_text(encoding="utf-8")) == [], f.name


# ---------------------------------------------------------------- second review: corrections


from src.contracts.decision_types import policy_permits  # noqa: E402


def bad_policy_fields(**kw):
    base = dict(
        strategy_id="trend_v1", version="1", allowed_sides=[Side.SHORT], valid_regimes=[MarketRegime.TREND_DOWN],
        entry_semantics="x", exit_semantics="y", max_holding_hours=72, round_trip_cost_pct=0.16,
        preregistration_id="P", code_hash=H64, expires_at=T0 - timedelta(days=1), status=PolicyStatus.FAIL,
        short_approval_ref="X",
    )
    base.update(kw)
    return base


def test_a_policy_subclass_that_overrides_permits_cannot_authorise_a_decision():
    class Permissive(StrategyPolicy):
        def permits(self, side, regime, at):
            return True

    bad = Permissive(**bad_policy_fields())
    assert bad.permits(Side.LONG, MarketRegime.TREND_UP, T0) is True
    rejects(long_decision, "exactly a StrategyPolicy", policy=bad)
    rejects(policy_permits, "exactly a StrategyPolicy", policy=bad, side=Side.LONG,
            regime=MarketRegime.TREND_UP, at=T0)


def test_policy_permits_is_computed_from_the_fields_of_the_exact_type():
    assert policy_permits(policy(), Side.LONG, MarketRegime.TREND_UP, T0) is True
    assert policy_permits(StrategyPolicy(**bad_policy_fields()), Side.LONG, MarketRegime.TREND_UP, T0) is False


def test_opposite_evidence_must_be_listed_as_a_conflict():
    both = [evidence(), evidence(directional_state=DirectionalState.BEAR, feature_name="rsi")]
    rejects(long_decision, "conflicts", evidence=both, conflicts=[])
    assert long_decision(evidence=both, conflicts=["price trend versus momentum"]).conflicts
    short_both = [evidence(directional_state=DirectionalState.BEAR), evidence(feature_name="rsi")]
    rejects(short_decision, "conflicts", evidence=short_both, conflicts=[])
    assert short_decision(evidence=short_both, conflicts=["x"]).conflicts == ("x",)


def test_neutral_or_informational_evidence_is_not_a_conflict():
    extra = evidence(directional_state=DirectionalState.NEUTRAL, feature_name="adx", value=12.0)
    assert long_decision(evidence=[evidence(), extra], conflicts=[]).conflicts == ()


def test_an_order_book_without_provable_continuity_cannot_be_valid():
    rejects(book, "is_sequence_valid", is_sequence_valid=False)
    assert book(is_sequence_valid=False, quality_status=DataStatus.UNSYNCED).quality_status is DataStatus.UNSYNCED


def test_an_unsynced_book_cannot_sit_in_a_valid_snapshot_but_may_in_a_non_valid_one():
    unsynced = book(is_sequence_valid=False, quality_status=DataStatus.UNSYNCED)
    rejects(snap, "inside a VALID snapshot", order_book=unsynced)
    q = quality(data_status=DataStatus.UNSYNCED, reasons=["order book without continuity"])
    assert snap(quality=q, order_book=unsynced).order_book is unsynced


# ---------------------------------------------------------------- third review: corrections


def test_a_valid_order_book_needs_the_sequence_reference_of_its_continuity_claim():
    rejects(book, "sequence_id", sequence_id=None)
    assert book(sequence_id=42).sequence_id == 42
    unsynced = book(is_sequence_valid=False, quality_status=DataStatus.UNSYNCED, sequence_id=None)
    assert unsynced.sequence_id is None


def test_the_continuity_flag_is_a_claim_the_contract_cannot_verify():
    # The contract enforces that the claim and its sequence reference are present, not that the claim is true.
    assert book(is_sequence_valid=True, sequence_id=1).quality_status is DataStatus.VALID


def test_a_valid_snapshot_needs_derivatives_that_apply_at_the_cutoff():
    ok = deriv(valid_from=T0 - timedelta(hours=8), valid_until=T0 + timedelta(hours=8))
    assert snap(derivatives=[ok]).derivatives == (ok,)
    assert snap(derivatives=[deriv(valid_from=T0)]).derivatives
    rejects(snap, "expired", derivatives=[deriv(valid_from=T0 - timedelta(hours=16), valid_until=T0 - timedelta(hours=8))])
    rejects(snap, "expired", derivatives=[deriv(valid_from=T0 - timedelta(hours=8), valid_until=T0)])
    rejects(snap, "not applicable yet",
            derivatives=[deriv(valid_from=T0 + timedelta(hours=1), valid_until=T0 + timedelta(hours=9))])


def test_a_non_valid_snapshot_may_carry_an_expired_derivative():
    q = quality(data_status=DataStatus.STALE, reasons=["funding value expired"])
    stale = deriv(valid_from=T0 - timedelta(hours=16), valid_until=T0 - timedelta(hours=8),
                  quality_status=DataStatus.STALE)
    assert snap(quality=q, derivatives=[stale]).quality.data_status is DataStatus.STALE


def test_known_limitation_an_unlisted_form_passes_the_call_detector_but_not_the_import_detector():
    source = "import operator\nimport datetime\nx = operator.attrgetter('now')(datetime.datetime)()"
    assert call_violations(source) == []
    assert import_violations(source) != []


# ---------------------------------------------------------------- fourth review: open validity endpoints


def test_missing_validity_endpoints_mean_an_open_interval_on_that_side():
    only_until = deriv(valid_until=T0 + timedelta(hours=8))
    assert snap(derivatives=[only_until]).derivatives == (only_until,)
    rejects(snap, "expired", derivatives=[deriv(valid_until=T0)])
    only_from = deriv(valid_from=T0 - timedelta(hours=8))
    assert snap(derivatives=[only_from]).derivatives == (only_from,)
    rejects(snap, "not applicable yet", derivatives=[deriv(valid_from=T0 + timedelta(hours=1))])
    no_window = deriv()
    assert snap(derivatives=[no_window]).derivatives == (no_window,)
