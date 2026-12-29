"""Data quality and time gate (ENG-030). Pure: no network, no clock, no files.

One meaning per status. When several apply, the first in this list wins:
INVALID     a value cannot be true (non-finite, non-positive price, broken OHLC, negative volume,
            naive, non-UTC, off-grid or out-of-order time, the same candle twice, a candle not yet closed,
            a receive time after the decision time).
CONFLICTED  two different rows claim the same candle.
INCOMPLETE  required data is missing (timeframe, column, rows, or a gap between candles).
UNSYNCED    inputs describe different moments (a higher timeframe ahead of the 15m decision candle, or a
            source clock that differs from the receive time by more than the limit).
STALE       the newest candle that must exist is missing, or derivative values are older than their limit.
VALID       every check passed.
Nothing is filled, repaired or interpolated.
"""
from __future__ import annotations

import hashlib
import math
import numbers
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

from src.contracts import (
    Candle,
    DataQualityReport,
    DataStatus,
    DerivativeMetric,
    DerivativeObservation,
    InstrumentType,
    MarketSnapshot,
)

TIMEFRAME_SECONDS = {"15m": 900, "1h": 3600, "4h": 14400}
DECISION_TIMEFRAME = "15m"
MIN_CANDLES = 220
# Engineering defaults, not research results (ENG-030 record).
PUBLICATION_GRACE_SECONDS = 60
MAX_DERIVATIVE_AGE_SECONDS = 60
MAX_CLOCK_SKEW_SECONDS = 30
REQUIRED_DERIVATIVE_KEYS = ("mark_price", "open_interest")
INFORMATIONAL_KEYS = ("funding_rate", "book_imbalance")
SEVERITY = ("INVALID", "CONFLICTED", "INCOMPLETE", "UNSYNCED", "STALE")

EPOCH = pd.Timestamp("1970-01-01", tz="UTC")
PRICE_COLUMNS = ("open", "high", "low", "close")
VALUE_COLUMNS = (*PRICE_COLUMNS, "volume")


def is_finite_number(value) -> bool:
    return (
        isinstance(value, numbers.Real)
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _seconds(stamp) -> float:
    return (pd.Timestamp(stamp) - EPOCH) / pd.Timedelta(seconds=1)


class _Findings:
    def __init__(self):
        self.items = []
        self.missing = 0
        self.duplicates = 0

    def add(self, status, reason):
        self.items.append((status, reason))

    def status(self) -> str:
        present = {status for status, _ in self.items}
        return next((status for status in SEVERITY if status in present), "VALID")


def _check_values(tf, df, found):
    values = df[list(VALUE_COLUMNS)].apply(pd.to_numeric, errors="coerce").to_numpy(dtype=float)
    if not np.isfinite(values).all():
        found.add("INVALID", f"{tf}: non-finite price or volume")
        return
    o, h, l, c, v = values.T
    if (values[:, :4] <= 0).any():
        found.add("INVALID", f"{tf}: price is not positive")
    if ((l > np.minimum(o, c)) | (h < np.maximum(o, c))).any():
        found.add("INVALID", f"{tf}: broken OHLC relation")
    if (v < 0).any():
        found.add("INVALID", f"{tf}: negative volume")
    if "taker_buy_base" in df.columns:
        taker = pd.to_numeric(df["taker_buy_base"], errors="coerce").to_numpy(dtype=float)
        if not np.isfinite(taker).all() or (taker < 0).any() or (taker > v * (1 + 1e-9) + 1e-9).any():
            found.add("INVALID", f"{tf}: taker buy volume is impossible")


def _check_frame(tf, df, as_of_s, found):
    """Returns the open time (epoch seconds) of the newest candle, or None when times are unusable."""
    step = TIMEFRAME_SECONDS[tf]
    if not isinstance(df, pd.DataFrame):
        found.add("INCOMPLETE", f"{tf}: insufficient candles (timeframe missing)")
        return None
    absent = [c for c in ("time", *VALUE_COLUMNS) if c not in df.columns]
    if absent:
        found.add("INCOMPLETE", f"{tf}: missing column(s) {', '.join(absent)}")
        return None
    if len(df) < MIN_CANDLES:
        found.add("INCOMPLETE", f"{tf}: insufficient candles ({len(df)} < {MIN_CANDLES})")
    if len(df) == 0:
        return None
    times = df["time"]
    if getattr(times.dtype, "tz", None) is None:
        found.add("INVALID", f"{tf}: times are naive or not datetimes")
        return None
    if times.isna().any():
        found.add("INVALID", f"{tf}: a time is missing")
        return None
    if times.iloc[0].utcoffset().total_seconds() != 0:
        found.add("INVALID", f"{tf}: times are not UTC")
        return None
    secs = ((times - EPOCH) / pd.Timedelta(seconds=1)).to_numpy(dtype=float)
    if (np.mod(secs, step) != 0).any():
        found.add("INVALID", f"{tf}: a candle is not aligned to the timeframe grid")
        return None
    if (secs + step > as_of_s).any():
        found.add("INVALID", f"{tf}: contains a candle that has not closed at the decision time")
    _check_values(tf, df, found)

    repeated = times.duplicated(keep=False)
    if repeated.any():
        found.duplicates += int(times.duplicated().sum())
        distinct = df.loc[repeated, ["time", *VALUE_COLUMNS]].drop_duplicates()
        if distinct["time"].duplicated().any():
            found.add("CONFLICTED", f"{tf}: two different candles for the same time")
        else:
            found.add("INVALID", f"{tf}: duplicate candle")
    if (np.diff(secs) < 0).any():
        found.add("INVALID", f"{tf}: candles are not in time order")
    unique = np.unique(secs)
    lost = int(sum(int(d // step) - 1 for d in np.diff(unique) if d > step))
    if lost:
        found.missing += lost
        found.add("INCOMPLETE", f"{tf}: gap, {lost} candle(s) missing")

    newest = float(unique[-1])
    required = math.floor((as_of_s - PUBLICATION_GRACE_SECONDS) / step) * step - step
    if newest < required:
        found.add("STALE", f"{tf}: stale, newest closed candle is {int((required - newest) // step)} candle(s) behind")
    return newest


def _check_alignment(newest, as_of_s, found):
    """Every timeframe must describe the same moment: the close of the newest 15m candle."""
    if any(newest.get(tf) is None for tf in TIMEFRAME_SECONDS):
        return
    decision_close = newest[DECISION_TIMEFRAME] + TIMEFRAME_SECONDS[DECISION_TIMEFRAME]
    for tf, step in TIMEFRAME_SECONDS.items():
        if tf == DECISION_TIMEFRAME:
            continue
        expected = math.floor(decision_close / step) * step
        actual = newest[tf] + step
        if actual > expected:
            found.add("UNSYNCED", f"{tf}: newer than the {DECISION_TIMEFRAME} decision candle")
        elif actual < expected and as_of_s - expected >= PUBLICATION_GRACE_SECONDS:
            found.add("STALE", f"{tf}: stale, lags the {DECISION_TIMEFRAME} decision candle")


def _check_derivatives(deriv, as_of_s, found, ages):
    values = deriv if isinstance(deriv, dict) else {}
    for key in REQUIRED_DERIVATIVE_KEYS:
        if not is_finite_number(values.get(key)):
            found.add("INVALID", f"derivatives: {key} missing or not finite")
    if is_finite_number(values.get("mark_price")) and values["mark_price"] <= 0:
        found.add("INVALID", "derivatives: mark_price must be positive")
    warnings = [
        f"derivatives: {key} missing or not finite (information only)"
        for key in INFORMATIONAL_KEYS if not is_finite_number(values.get(key))
    ]

    stamps = {}
    for name in ("source_time", "received_at"):
        stamp = values.get(name)
        if stamp is None:
            continue
        if not isinstance(stamp, datetime) or pd.isna(stamp) or stamp.tzinfo is None:
            found.add("INVALID", f"derivatives: {name} is not a timezone-aware time")
            continue
        stamps[name] = _seconds(stamp)

    skew_ms = None
    if "received_at" in stamps and stamps["received_at"] > as_of_s:
        found.add("INVALID", "derivatives: received after the decision time")
    if len(stamps) == 2:
        skew = stamps["received_at"] - stamps["source_time"]
        skew_ms = skew * 1000.0
        if abs(skew) > MAX_CLOCK_SKEW_SECONDS:
            found.add("UNSYNCED", f"derivatives: clock skew of {skew:.0f} s between source and receive time")
    if stamps:
        age = as_of_s - stamps.get("source_time", stamps.get("received_at"))
        ages["derivatives"] = max(age, 0.0) * 1000.0
        if age > MAX_DERIVATIVE_AGE_SECONDS:
            found.add("STALE", f"derivatives: stale, values are {age:.0f} s old")
    return warnings, skew_ms


def check_quality(data, deriv, as_of):
    """Returns (DataQualityReport, warnings). `as_of` is the decision time and must be timezone-aware."""
    as_of = pd.Timestamp(as_of)
    if as_of.tzinfo is None:
        raise ValueError("as_of must be timezone-aware")
    as_of = as_of.tz_convert("UTC").floor("us")
    as_of_s = _seconds(as_of)
    frames = data if isinstance(data, dict) else {}
    found = _Findings()
    ages = {}
    newest = {}
    for tf, step in TIMEFRAME_SECONDS.items():
        newest[tf] = _check_frame(tf, frames.get(tf), as_of_s, found)
        if newest[tf] is not None:
            ages[f"candles:{tf}"] = max(as_of_s - (newest[tf] + step), 0.0) * 1000.0
    _check_alignment(newest, as_of_s, found)
    warnings, skew_ms = _check_derivatives(deriv, as_of_s, found, ages)
    report = DataQualityReport(
        data_status=DataStatus(found.status()),
        reasons=[reason for _, reason in found.items],
        checked_at=as_of.to_pydatetime(),
        per_source_age_ms=ages,
        missing_rows=found.missing,
        duplicate_rows=found.duplicates,
        clock_skew_ms=skew_ms,
    )
    return report, warnings


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _utc_datetime(stamp):
    return pd.Timestamp(stamp).tz_convert("UTC").floor("us").to_pydatetime()


def build_snapshot(data, deriv, as_of, report) -> MarketSnapshot:
    """The inputs as a MarketSnapshot; the contract re-checks them.

    The hashes are PROVISIONAL: they are hashes of the normalised frames, not of the exchange
    responses. Canonical hashing of raw and normalised data is ENG-040.
    """
    as_of = _utc_datetime(as_of)
    groups = {}
    hashes = []
    for tf, step in TIMEFRAME_SECONDS.items():
        df = data[tf]
        frame_hash = _digest(df[["time", *VALUE_COLUMNS]].to_csv(index=False))
        hashes.append(frame_hash)
        received = df.attrs.get("received_at")
        received = as_of if received is None else _utc_datetime(received)
        taker = df["taker_buy_base"].tolist() if "taker_buy_base" in df.columns else [None] * len(df)
        rows = []
        for opened, o, h, l, c, v, t in zip(df["time"], *(df[col].tolist() for col in VALUE_COLUMNS), taker):
            opened = _utc_datetime(opened)
            closed = opened + timedelta(seconds=step)
            rows.append(Candle(
                venue="binance_usdm", symbol="BTCUSDT", instrument_type=InstrumentType.PERPETUAL,
                timeframe=tf, open_time=opened, close_time=closed, open=float(o), high=float(h),
                low=float(l), close=float(c), volume=float(v), price_unit="USDT", volume_unit="BTC",
                taker_buy_base=None if t is None else float(t), event_time=closed, received_at=received,
                raw_hash=frame_hash, source_version="normalized-frame-v0", is_closed=True,
                quality_status=report.data_status,
            ))
        groups[tf] = rows

    received = deriv.get("received_at")
    received = as_of if received is None else _utc_datetime(received)
    source = deriv.get("source_time")
    source = received if source is None else _utc_datetime(source)
    # Within the allowed skew a source time ahead of the receive time is recorded as the receive time.
    event = min(source, received)
    present = [(DerivativeMetric.MARK_PRICE, "mark_price", "USDT"),
               (DerivativeMetric.OPEN_INTEREST, "open_interest", "BTC")]
    if is_finite_number(deriv.get("funding_rate")):
        present.append((DerivativeMetric.FUNDING_RATE, "funding_rate", "rate"))
    derivative_hash = _digest(repr([(key, float(deriv[key])) for _, key, _ in present]))
    hashes.append(derivative_hash)
    observations = [
        DerivativeObservation(
            venue="binance_usdm", symbol="BTCUSDT", metric=metric, value=float(deriv[key]), unit=unit,
            event_time=event, received_at=received, raw_hash=derivative_hash,
            quality_status=report.data_status,
        )
        for metric, key, unit in present
    ]
    return MarketSnapshot(
        as_of_time_utc=as_of, candles=groups, derivatives=observations, quality=report,
        input_hash=_digest("|".join(hashes)), raw_data_hashes=hashes,
    )
