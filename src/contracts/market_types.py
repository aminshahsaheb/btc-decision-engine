"""Market data contracts (ENG-010). Pure standard library; construction validates and raises ContractError.

Conventions:
- every timestamp is timezone-aware UTC;
- price fields are in price_unit (the quote currency), volume fields in volume_unit (the base asset);
- close_time is the exclusive end of a candle: open_time plus one timeframe;
- received_at is when we could first know the value. For archived history it must be the time the value
  became knowable, never the time of the download.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from .base import (
    ContractError,
    assign,
    boolean,
    float_pairs,
    integer,
    member,
    num,
    pair_items,
    sha256_hex,
    text,
    texts,
    utc,
)
from .enums import DataStatus, DerivativeMetric, InstrumentType

TIMEFRAME_SECONDS = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}
_REL = 1e-9


def compute_spread_bps(best_bid: float, best_ask: float) -> float:
    mid = (best_ask + best_bid) / 2.0
    return (best_ask - best_bid) / mid * 10_000.0


@dataclass(frozen=True, slots=True, kw_only=True)
class Candle:
    venue: str
    symbol: str
    instrument_type: InstrumentType
    timeframe: str
    open_time: datetime
    close_time: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float
    price_unit: str
    volume_unit: str
    event_time: datetime
    received_at: datetime
    raw_hash: str
    source_version: str
    is_closed: bool
    quality_status: DataStatus
    quote_volume: float | None = None
    taker_buy_base: float | None = None
    taker_buy_quote: float | None = None
    trade_count: int | None = None

    def __post_init__(self) -> None:
        seconds = TIMEFRAME_SECONDS.get(self.timeframe) if isinstance(self.timeframe, str) else None
        if seconds is None:
            raise ContractError(f"timeframe: must be one of {sorted(TIMEFRAME_SECONDS)}")
        open_time = utc(self.open_time, "open_time")
        close_time = utc(self.close_time, "close_time")
        if open_time.microsecond != 0 or int(open_time.timestamp()) % seconds != 0:
            raise ContractError("open_time: not aligned to the timeframe grid")
        if close_time - open_time != timedelta(seconds=seconds):
            raise ContractError("close_time: must equal open_time plus one timeframe (exclusive end)")
        o = num(self.open, "open", positive=True)
        h = num(self.high, "high", positive=True)
        low = num(self.low, "low", positive=True)
        c = num(self.close, "close", positive=True)
        vol = num(self.volume, "volume", non_negative=True)
        if low > min(o, c) or h < max(o, c):
            raise ContractError("invalid OHLC relationship (low and high must contain open and close)")
        quote_volume = None if self.quote_volume is None else num(self.quote_volume, "quote_volume", non_negative=True)
        taker_base = None
        if self.taker_buy_base is not None:
            taker_base = num(self.taker_buy_base, "taker_buy_base", non_negative=True)
            if taker_base > vol + _REL * max(1.0, vol):
                raise ContractError("taker_buy_base: exceeds total volume")
        taker_quote = None
        if self.taker_buy_quote is not None:
            taker_quote = num(self.taker_buy_quote, "taker_buy_quote", non_negative=True)
            if quote_volume is not None and taker_quote > quote_volume + _REL * max(1.0, quote_volume):
                raise ContractError("taker_buy_quote: exceeds total quote volume")
        trade_count = None if self.trade_count is None else integer(self.trade_count, "trade_count", non_negative=True)
        assign(
            self,
            venue=text(self.venue, "venue"),
            symbol=text(self.symbol, "symbol"),
            instrument_type=member(self.instrument_type, InstrumentType, "instrument_type"),
            open_time=open_time,
            close_time=close_time,
            open=o,
            high=h,
            low=low,
            close=c,
            volume=vol,
            price_unit=text(self.price_unit, "price_unit"),
            volume_unit=text(self.volume_unit, "volume_unit"),
            event_time=utc(self.event_time, "event_time"),
            received_at=utc(self.received_at, "received_at"),
            raw_hash=sha256_hex(self.raw_hash, "raw_hash"),
            source_version=text(self.source_version, "source_version"),
            is_closed=boolean(self.is_closed, "is_closed"),
            quality_status=member(self.quality_status, DataStatus, "quality_status"),
            quote_volume=quote_volume,
            taker_buy_base=taker_base,
            taker_buy_quote=taker_quote,
            trade_count=trade_count,
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class DerivativeObservation:
    venue: str
    symbol: str
    metric: DerivativeMetric
    value: float
    unit: str
    event_time: datetime
    received_at: datetime
    raw_hash: str
    quality_status: DataStatus
    valid_from: datetime | None = None
    valid_until: datetime | None = None

    def __post_init__(self) -> None:
        metric = member(self.metric, DerivativeMetric, "metric")
        value = num(self.value, f"value ({metric.value})")
        if metric == DerivativeMetric.OPEN_INTEREST and value < 0:
            raise ContractError("value (OPEN_INTEREST): must not be negative")
        if metric in (DerivativeMetric.MARK_PRICE, DerivativeMetric.INDEX_PRICE) and value <= 0:
            raise ContractError(f"value ({metric.value}): must be positive")
        valid_from = None if self.valid_from is None else utc(self.valid_from, "valid_from")
        valid_until = None if self.valid_until is None else utc(self.valid_until, "valid_until")
        if valid_from is not None and valid_until is not None and valid_from >= valid_until:
            raise ContractError("valid_from: must be before valid_until")
        assign(
            self,
            venue=text(self.venue, "venue"),
            symbol=text(self.symbol, "symbol"),
            metric=metric,
            value=value,
            unit=text(self.unit, "unit"),
            event_time=utc(self.event_time, "event_time"),
            received_at=utc(self.received_at, "received_at"),
            raw_hash=sha256_hex(self.raw_hash, "raw_hash"),
            quality_status=member(self.quality_status, DataStatus, "quality_status"),
            valid_from=valid_from,
            valid_until=valid_until,
        )


def _levels(value, name: str, descending: bool) -> tuple[tuple[float, float], ...]:
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence) or len(value) == 0:
        raise ContractError(f"{name}: needs at least one (price, quantity) level")
    out = []
    for i, level in enumerate(value):
        if isinstance(level, (str, bytes)) or not isinstance(level, Sequence) or len(level) != 2:
            raise ContractError(f"{name}[{i}]: must be a (price, quantity) pair")
        out.append((num(level[0], f"{name}[{i}] price", positive=True),
                    num(level[1], f"{name}[{i}] quantity", positive=True)))
    prices = [p for p, _ in out]
    for a, b in zip(prices, prices[1:]):
        if (descending and not a > b) or (not descending and not a < b):
            raise ContractError(f"{name}: prices must be strictly {'descending' if descending else 'ascending'}")
    return tuple(out)


@dataclass(frozen=True, slots=True, kw_only=True)
class OrderBookSnapshot:
    venue: str
    symbol: str
    event_time: datetime
    received_at: datetime
    bids: tuple[tuple[float, float], ...]
    asks: tuple[tuple[float, float], ...]
    tick_size: float
    quantity_unit: str
    best_bid: float
    best_ask: float
    spread_bps: float
    depth_notional_by_band: tuple[tuple[str, float], ...]
    is_snapshot_complete: bool
    is_sequence_valid: bool
    quality_status: DataStatus
    raw_hash: str
    sequence_id: int | None = None

    def __post_init__(self) -> None:
        bids = _levels(self.bids, "bids", descending=True)
        asks = _levels(self.asks, "asks", descending=False)
        best_bid = num(self.best_bid, "best_bid", positive=True)
        best_ask = num(self.best_ask, "best_ask", positive=True)
        if abs(best_bid - bids[0][0]) > _REL * best_bid:
            raise ContractError("best_bid: does not match the first bid level")
        if abs(best_ask - asks[0][0]) > _REL * best_ask:
            raise ContractError("best_ask: does not match the first ask level")
        if best_bid >= best_ask:
            raise ContractError("crossed or locked book: best_bid must be below best_ask")
        spread = num(self.spread_bps, "spread_bps", non_negative=True)
        expected = compute_spread_bps(best_bid, best_ask)
        if abs(spread - expected) > 1e-6 * max(1.0, abs(expected)):
            raise ContractError("spread_bps: does not match best_bid and best_ask")
        quality = member(self.quality_status, DataStatus, "quality_status")
        complete = boolean(self.is_snapshot_complete, "is_snapshot_complete")
        if quality == DataStatus.VALID and not complete:
            raise ContractError("is_snapshot_complete: a VALID snapshot must be complete")
        sequence_ok = boolean(self.is_sequence_valid, "is_sequence_valid")
        if quality == DataStatus.VALID and not sequence_ok:
            raise ContractError(
                "is_sequence_valid: a VALID order book needs provable continuity "
                "(mark it UNSYNCED, or leave it out of the snapshot)")
        sequence_id = None if self.sequence_id is None else integer(self.sequence_id, "sequence_id", non_negative=True)
        if quality == DataStatus.VALID and sequence_id is None:
            raise ContractError(
                "sequence_id: a VALID order book needs the sequence reference its continuity claim rests on")
        assign(
            self,
            venue=text(self.venue, "venue"),
            symbol=text(self.symbol, "symbol"),
            event_time=utc(self.event_time, "event_time"),
            received_at=utc(self.received_at, "received_at"),
            bids=bids,
            asks=asks,
            tick_size=num(self.tick_size, "tick_size", positive=True),
            quantity_unit=text(self.quantity_unit, "quantity_unit"),
            best_bid=best_bid,
            best_ask=best_ask,
            spread_bps=spread,
            depth_notional_by_band=float_pairs(self.depth_notional_by_band, "depth_notional_by_band"),
            is_snapshot_complete=complete,
            is_sequence_valid=boolean(self.is_sequence_valid, "is_sequence_valid"),
            quality_status=quality,
            raw_hash=sha256_hex(self.raw_hash, "raw_hash"),
            sequence_id=sequence_id,
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class DataQualityReport:
    data_status: DataStatus
    reasons: tuple[str, ...]
    checked_at: datetime
    per_source_age_ms: tuple[tuple[str, float], ...]
    missing_rows: int
    duplicate_rows: int
    clock_skew_ms: float | None = None

    def __post_init__(self) -> None:
        status = member(self.data_status, DataStatus, "data_status")
        reasons = texts(self.reasons, "reasons")
        missing = integer(self.missing_rows, "missing_rows", non_negative=True)
        duplicate = integer(self.duplicate_rows, "duplicate_rows", non_negative=True)
        if status != DataStatus.VALID and not reasons:
            raise ContractError("reasons: a status other than VALID needs at least one reason")
        if status == DataStatus.VALID and (missing or duplicate):
            raise ContractError("missing_rows: a VALID report cannot have missing or duplicate rows")
        skew = None if self.clock_skew_ms is None else num(self.clock_skew_ms, "clock_skew_ms")
        assign(
            self,
            data_status=status,
            reasons=reasons,
            checked_at=utc(self.checked_at, "checked_at"),
            per_source_age_ms=float_pairs(self.per_source_age_ms, "per_source_age_ms"),
            missing_rows=missing,
            duplicate_rows=duplicate,
            clock_skew_ms=skew,
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class MarketSnapshot:
    as_of_time_utc: datetime
    candles: tuple[tuple[str, tuple[Candle, ...]], ...]
    derivatives: tuple[DerivativeObservation, ...]
    quality: DataQualityReport
    input_hash: str
    raw_data_hashes: tuple[str, ...]
    order_book: OrderBookSnapshot | None = None

    def __post_init__(self) -> None:
        as_of = utc(self.as_of_time_utc, "as_of_time_utc")
        if not isinstance(self.quality, DataQualityReport):
            raise ContractError("quality: must be a DataQualityReport")
        valid = self.quality.data_status == DataStatus.VALID
        groups = []
        for tf, seq in pair_items(self.candles, "candles"):
            if tf not in TIMEFRAME_SECONDS:
                raise ContractError(f"candles: unknown timeframe {tf!r}")
            if isinstance(seq, (str, bytes)) or not isinstance(seq, Sequence) or len(seq) == 0:
                raise ContractError(f"candles[{tf}]: needs at least one candle")
            rows = tuple(seq)
            last_open = None
            for i, c in enumerate(rows):
                where = f"candles[{tf}][{i}]"
                if not isinstance(c, Candle):
                    raise ContractError(f"{where}: must be a Candle")
                if c.timeframe != tf:
                    raise ContractError(f"{where}: timeframe {c.timeframe} does not match the group {tf}")
                if not c.is_closed:
                    raise ContractError(f"{where}: an open candle cannot be used")
                if c.close_time > as_of:
                    raise ContractError(f"{where}: closes after the decision cutoff")
                if c.event_time > as_of:
                    raise ContractError(f"{where}: event_time is after the decision cutoff")
                if c.received_at > as_of:
                    raise ContractError(f"{where}: received after the decision cutoff")
                if valid and c.quality_status != DataStatus.VALID:
                    raise ContractError(f"{where}: quality_status {c.quality_status.value} inside a VALID snapshot")
                if last_open is not None and c.open_time <= last_open:
                    raise ContractError(f"{where}: open_time must be strictly increasing")
                last_open = c.open_time
            groups.append((tf, rows))
        if valid and not groups:
            raise ContractError("candles: a VALID snapshot needs candle data")
        if isinstance(self.derivatives, (str, bytes)) or not isinstance(self.derivatives, Sequence):
            raise ContractError("derivatives: must be a list or tuple")
        derivs = tuple(self.derivatives)
        for i, d in enumerate(derivs):
            if not isinstance(d, DerivativeObservation):
                raise ContractError(f"derivatives[{i}]: must be a DerivativeObservation")
            if d.event_time > as_of:
                raise ContractError(f"derivatives[{i}]: event_time is after the decision cutoff")
            if d.received_at > as_of:
                raise ContractError(f"derivatives[{i}]: received after the decision cutoff")
            if valid and d.quality_status != DataStatus.VALID:
                raise ContractError(f"derivatives[{i}]: quality_status {d.quality_status.value} inside a VALID snapshot")
            if valid and d.valid_from is not None and d.valid_from > as_of:
                raise ContractError(f"derivatives[{i}]: valid_from is after the decision cutoff (not applicable yet)")
            if valid and d.valid_until is not None and d.valid_until <= as_of:
                raise ContractError(f"derivatives[{i}]: valid_until is not after the decision cutoff (expired)")
        book = self.order_book
        if book is not None:
            if not isinstance(book, OrderBookSnapshot):
                raise ContractError("order_book: must be an OrderBookSnapshot or None")
            if book.event_time > as_of:
                raise ContractError("order_book: event_time is after the decision cutoff")
            if book.received_at > as_of:
                raise ContractError("order_book: received after the decision cutoff")
            if valid and book.quality_status != DataStatus.VALID:
                raise ContractError(f"order_book: quality_status {book.quality_status.value} inside a VALID snapshot")
        hashes = tuple(sha256_hex(h, f"raw_data_hashes[{i}]") for i, h in enumerate(self.raw_data_hashes))
        if valid and not hashes:
            raise ContractError("raw_data_hashes: a VALID snapshot needs at least one raw data hash")
        assign(
            self,
            as_of_time_utc=as_of,
            candles=tuple(groups),
            derivatives=derivs,
            order_book=book,
            input_hash=sha256_hex(self.input_hash, "input_hash"),
            raw_data_hashes=hashes,
        )

    def candles_for(self, timeframe: str) -> tuple[Candle, ...]:
        for tf, rows in self.candles:
            if tf == timeframe:
                return rows
        return ()
