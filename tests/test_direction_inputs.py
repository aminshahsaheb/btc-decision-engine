import itertools

import pytest

from src.assessment import assess_direction


def old_rule(row, h1, h4, structure, deriv):
    """Frozen copy of the direction rule before ENG-020 (eight checks per side).

    It is used only as an oracle for one property: the new rule never gives a directional label
    that the old rule would not have given."""
    bull = sum([
        h1 == "BULLISH", h4 == "BULLISH", row["close"] > row["ema50"], row["ema20"] > row["ema50"],
        row["rsi"] >= 52, structure == "BULLISH BOS", deriv["book_imbalance"] > 0.10,
        deriv["funding_rate"] < 0.0005,
    ])
    bear = sum([
        h1 == "BEARISH", h4 == "BEARISH", row["close"] < row["ema50"], row["ema20"] < row["ema50"],
        row["rsi"] <= 48, structure == "BEARISH BOS", deriv["book_imbalance"] < -0.10,
        deriv["funding_rate"] > -0.0005,
    ])
    if bull >= 6 and bear <= 2:
        return "BULLISH"
    if bear >= 6 and bull <= 2:
        return "BEARISH"
    return "NEUTRAL"


BULL = ({"close": 110.0, "ema20": 108.0, "ema50": 105.0, "rsi": 60.0}, "BULLISH", "BULLISH", "BULLISH BOS")
BEAR = ({"close": 90.0, "ema20": 92.0, "ema50": 95.0, "rsi": 40.0}, "BEARISH", "BEARISH", "BEARISH BOS")
MIXED = ({"close": 100.0, "ema20": 100.0, "ema50": 100.0, "rsi": 50.0}, "MIXED", "MIXED", "RANGE / NO BOS")
CONFIGS = [BULL, BEAR, MIXED]
CONFIG_IDS = ["bull", "bear", "mixed"]
FUNDING_VALUES = [-0.01, -0.0005, -0.0001, 0.0, 0.0001, 0.0005, 0.01,
                  float("nan"), float("inf"), float("-inf"), None, "x", True]
FINITE_FUNDING = [-0.001, -0.0001, 0.0, 0.0001, 0.001]


def deriv(funding=0.0, imbalance=0.0):
    return {"funding_rate": funding, "book_imbalance": imbalance}


@pytest.mark.parametrize("config", CONFIGS, ids=CONFIG_IDS)
@pytest.mark.parametrize("funding", FUNDING_VALUES, ids=[repr(v) for v in FUNDING_VALUES])
def test_funding_never_changes_the_direction(config, funding):
    base = assess_direction(*config, deriv(0.0))
    got = assess_direction(*config, deriv(funding))
    for key in ("status", "bull", "bear", "bull_evidence", "bear_evidence"):
        assert got[key] == base[key]
    names = got["bull_evidence"] + got["bear_evidence"]
    assert not any("funding" in name for name in names)


def test_one_funding_observation_cannot_vote_for_both_sides():
    # Before ENG-020 a funding value inside (-0.0005, 0.0005) added one point to BOTH sides.
    for funding in FUNDING_VALUES:
        result = assess_direction(*MIXED, deriv(funding))
        assert result["bull"] == 0 and result["bear"] == 0


def test_funding_is_reported_as_information_without_a_vote():
    assert assess_direction(*BULL, deriv(0.0003))["informational"]["funding_rate"] == pytest.approx(0.0003)
    for bad in (float("nan"), float("inf"), float("-inf"), None, "x", True):
        assert assess_direction(*BULL, deriv(bad))["informational"]["funding_rate"] is None
    assert assess_direction(*BULL, {"book_imbalance": 0.0})["informational"]["funding_rate"] is None


def test_on_a_finite_grid_the_new_rule_never_creates_a_label_the_old_rule_would_not_give():
    """A bounded check over 4,860 listed combinations, not a proof for all real inputs."""
    checked = 0
    labelled = 0
    for h1, h4, structure, close, ema20, rsi, funding, imbalance in itertools.product(
        ("BULLISH", "BEARISH", "MIXED"), ("BULLISH", "BEARISH", "MIXED"),
        ("BULLISH BOS", "BEARISH BOS", "RANGE / NO BOS"), (110.0, 100.0), (108.0, 102.0),
        (60.0, 50.0, 40.0), FINITE_FUNDING, (-0.5, 0.0, 0.5),
    ):
        row = {"close": close, "ema20": ema20, "ema50": 105.0, "rsi": rsi}
        d = deriv(funding, imbalance)
        new = assess_direction(row, h1, h4, structure, d)["status"]
        checked += 1
        if new != "NEUTRAL":
            labelled += 1
            assert old_rule(row, h1, h4, structure, d) == new
    assert checked == 3 * 3 * 3 * 2 * 2 * 3 * len(FINITE_FUNDING) * 3
    assert labelled > 0


IMBALANCE_VALUES = [-5.0, -0.5, -0.11, -0.1, 0.0, 0.1, 0.11, 0.5, 5.0,
                    float("nan"), float("inf"), float("-inf"), None, "x", True]


@pytest.mark.parametrize("config", CONFIGS, ids=CONFIG_IDS)
@pytest.mark.parametrize("imbalance", IMBALANCE_VALUES, ids=[repr(v) for v in IMBALANCE_VALUES])
def test_a_single_order_book_snapshot_never_changes_the_direction(config, imbalance):
    base = assess_direction(*config, deriv(0.0, 0.0))
    got = assess_direction(*config, deriv(0.0, imbalance))
    for key in ("status", "bull", "bear", "bull_evidence", "bear_evidence"):
        assert got[key] == base[key]
    names = got["bull_evidence"] + got["bear_evidence"]
    assert not any("imbalance" in name or "order book" in name for name in names)


def test_five_of_six_price_checks_plus_a_strong_snapshot_is_still_not_directional():
    row = {"close": 110.0, "ema20": 108.0, "ema50": 105.0, "rsi": 60.0}
    for imbalance in (0.9, 0.0, -0.9):
        result = assess_direction(row, "BULLISH", "BULLISH", "RANGE / NO BOS", deriv(0.0, imbalance))
        assert result["status"] == "NEUTRAL" and result["bull"] == 5 and result["bear"] == 0


def test_a_snapshot_cannot_flip_or_remove_a_label():
    for imbalance in (0.9, -0.9, 0.0):
        assert assess_direction(*BULL, deriv(0.0, imbalance))["status"] == "BULLISH"
        assert assess_direction(*BEAR, deriv(0.0, imbalance))["status"] == "BEARISH"


def test_the_label_rule_needs_all_six_checks_of_one_side():
    assert assess_direction(*BULL, deriv())["bull"] == 6
    assert assess_direction(*BEAR, deriv())["bear"] == 6
    assert assess_direction(*MIXED, deriv())["status"] == "NEUTRAL"


def test_missing_empty_or_invalid_derivatives_do_not_break_the_direction():
    for odd in ({}, {"funding_rate": 0.0}, {"book_imbalance": 0.1}, None):
        result = assess_direction(*BULL, odd)
        assert result["status"] == "BULLISH"
        if odd is None or odd == {}:
            assert result["informational"] == {"funding_rate": None, "book_imbalance": None}


def test_the_order_book_snapshot_is_reported_as_information_only():
    result = assess_direction(*BULL, deriv(0.0001, 0.42))
    assert result["informational"]["book_imbalance"] == pytest.approx(0.42)
    for bad in (float("nan"), float("inf"), None, "x", True):
        assert assess_direction(*BULL, deriv(0.0, bad))["informational"]["book_imbalance"] is None
