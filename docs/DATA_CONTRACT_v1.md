# Data contract v1 (DRAFT, not implemented)

Status: DRAFT proposal derived from the owner's roadmap (sections 5.3 to 5.5 and tickets ENG-010, ENG-030, ENG-040). No code implements it. Field names are proposals. Before writing adapters, re-read the official exchange documents and pin their URL and revision date in a source record (not verified here).

**خلاصهٔ فارسی:** پیش‌نویس قرارداد داده. هنوز هیچ کدی آن را پیاده نکرده است.

## 1. General rules
- Every timestamp is UTC and timezone-aware; a naive timestamp is rejected.
- event_time (when the venue says it happened) is never assumed equal to received_at (when we received it).
- Every value has a type and a unit; unitless numbers, NaN and infinity are rejected.
- A decision at time t uses only data received at or before t, and only closed candles. Candles of several timeframes use the same cutoff time.
- Raw response bytes are kept unchanged; normalized values are derived. Hashes cover all effective content, not only the last timestamp.
- Each source has its own maximum age. A required source outside its limit means NO_TRADE or DATA_ERROR, never a neutral filler value.
- No venue name or endpoint appears in decision logic; adapters deliver these contracts.
- Open-interest history from the venue covers only a recent window (roadmap: about 30 days, to be re-checked); anything older is missing and stays missing.

## 2. Candle
venue, symbol, instrument_type, timeframe, open_time, close_time, open, high, low, close, volume; optional quote_volume, taker_buy_base, taker_buy_quote, trade_count; event_time, received_at, raw_hash, source_version, is_closed, quality_status.
Invariants: low <= open, close <= high; volume >= 0; taker volume <= total volume; no duplicate (venue, symbol, timeframe, open_time); rows ordered by open_time; is_closed is true before use.

## 3. DerivativeObservation
venue, symbol, metric (funding, open_interest, mark, index, basis), value, unit, event_time, received_at, valid_from and valid_until when the source provides them, raw_hash, quality_status.
Rule from the roadmap: until a concurrent history exists, derivative data is informational and gives no direction.

## 4. OrderBookSnapshot
venue, symbol, event_time, received_at, sequence_id when available, bids, asks, tick_size, quantity_unit, best_bid, best_ask, spread_bps, depth_notional_by_band, is_snapshot_complete, is_sequence_valid, quality_status.
Invariants: bids descending, asks ascending, no crossed book, positive prices and quantities. A snapshot without provable continuity is not history and gives no direction.

## 5. DataQualityReport (proposed by this draft)
data_status (VALID, INVALID, STALE, INCOMPLETE, CONFLICTED, UNSYNCED), reasons[], checked_at, per_source_age_ms, clock_skew_ms, missing_rows, duplicate_rows.

## 6. MarketSnapshot (proposed by this draft)
as_of_time_utc, closed candles per timeframe, derivative observations, optional order-book snapshot, DataQualityReport, input_hash, raw_data_hashes.

## 7. Hashing and replay
Canonical serialization (sorted fields, fixed decimal representation, UTC ISO 8601, no NaN). Separate hashes for raw bytes and for normalized rows. A data_manifest per source: symbol, interval, count, start and end time, missing rows, hash, received range. Changing one effective OHLCV value must change the input hash; the same input, config and code must give the same output.

## Implementation note 2026-12-07 (ENG-010)
The types and checks of this draft exist in src/contracts (standard library only; tests in tests/test_contracts.py). They are NOT wired into decide(), the scheduler, the journal or any Telegram path. Differences from the draft above:
- close_time of a candle is the exclusive end: open_time plus one timeframe (supported timeframes 1m, 5m, 15m, 1h, 4h, 1d).
- Candle gains price_unit and volume_unit; prices are in the quote currency, volumes in the base asset.
- OrderBookSnapshot: best_bid, best_ask and spread_bps are validated against the levels; a VALID snapshot must be complete; an empty side is not a snapshot.
- MarketSnapshot rejects open candles, candles that close after the cutoff, and any data with received_at after as_of_time_utc. For archived history, received_at must be the time the value became knowable, never the download time.
- Canonical serialization and hashing are NOT implemented (ENG-040); hash fields are only checked for the 64-character hexadecimal form.
- Clock-skew, freshness limits and gap detection are not implemented (ENG-030).
