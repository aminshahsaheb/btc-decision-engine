# Data contract v1 (types implemented in src/contracts; the remaining parts are a draft)

Status: DRAFT proposal derived from the owner's roadmap (sections 5.3 to 5.5 and tickets ENG-010, ENG-030, ENG-040). The types and construction checks exist in src/contracts (ENG-010); the checks listed as not implemented in the notes at the end do not. Field names follow the code where they differ from the first draft. Before writing adapters, re-read the official exchange documents and pin their URL and revision date in a source record (not verified here).

**خلاصهٔ فارسی:** قرارداد داده. نوع‌ها و بررسی‌های ساخت در src/contracts پیاده شده‌اند؛ بقیه هنوز پیش‌نویس است.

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
venue, symbol, event_time, received_at, sequence_id (optional only while the status is not VALID; a VALID book requires it, see the corrections sections), bids, asks, tick_size, quantity_unit, best_bid, best_ask, spread_bps, depth_notional_by_band, is_snapshot_complete, is_sequence_valid, quality_status.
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
- OrderBookSnapshot: best_bid, best_ask and spread_bps are validated against the levels; a VALID snapshot must be complete, must claim continuity (is_sequence_valid true) and must carry a sequence_id (see the corrections sections); an empty side is not a snapshot.
- MarketSnapshot rejects open candles, candles that close after the cutoff, and any data with received_at after as_of_time_utc. For archived history, received_at must be the time the value became knowable, never the download time.
- Canonical serialization and hashing are NOT implemented (ENG-040); hash fields are only checked for the 64-character hexadecimal form.
- Clock-skew, freshness limits and gap detection are not implemented (ENG-030).

## Corrections after the independent review of PR #9 (2026-12-12)
Status: the types and construction checks below exist in src/contracts; nothing else in this document is implemented. The full-project runtime requires Python 3.12 or newer: requirements-lock.txt pins numpy==2.5.4, whose package metadata requires Python >=3.12. The CI matrix tests Python 3.12, 3.13 and 3.14. The dataclass features alone need Python 3.10, but that is not the runtime minimum. Python 3.10 reached end of life on 2026-10-01.

Enforced at construction:
- every timestamp is timezone-aware UTC; NaN and infinity are rejected; prices are positive, volumes not negative, OHLC is consistent; a candle close_time is the exclusive end;
- order book: level ordering, no crossed book, best bid, best ask and spread consistent with the levels, a VALID snapshot is complete, claims continuity and carries a sequence_id;
- MarketSnapshot: no open candle; event_time and received_at of every candle, derivative observation and order book must not be after as_of_time_utc (event time and receive time are kept apart; download time is never a receive time); a VALID snapshot needs candle data and every component it contains must itself be VALID; a snapshot that is not VALID may carry non-valid components (it states what is wrong); optional data is represented by absence;
- DataQualityReport.checked_at is the time of the validation. It may be after as_of_time_utc, is not market information time, and is not compared with the cutoff.

Not implemented here (ENG-030): which timeframes and sources a strategy requires, freshness limits per source, gap detection, clock-skew limits, cross-source conflict detection, alignment of timeframes.
Not implemented here (ENG-040): canonical serialization and hashing; hash fields are checked only for form.
Claims that must not be made before those stages: that a snapshot is complete for any strategy, that data is fresh, or that an input hash covers every effective value.

## Second independent review of PR #9 (2026-12-12): corrections
- An order book with quality_status VALID must also have is_sequence_valid true. A book without provable continuity (for example a single REST snapshot) must carry a non-VALID status such as UNSYNCED and cannot be part of a VALID MarketSnapshot; leave it out instead (optional data is represented by absence). This agrees with D-010: one snapshot gives no directional vote.
- Trust boundary: the contract checks that event_time and received_at are not after as_of_time_utc, but it cannot prove that received_at is honest. A data source could record a late value with an early receive time. That needs source provenance and a trusted adapter (ENG-090). Do not claim "no look-ahead" for any data source because of these checks alone.

## Third independent review of PR #9 (2026-12-12): corrections
- Order book continuity: a VALID order book needs is_sequence_valid true and a sequence_id. Both are claims. The code cannot tell a stream-maintained book from a single REST snapshot, so it enforces that the claim and its sequence reference are present, not that the claim is true. is_sequence_valid=true must be the result of a trusted adapter that checked continuity with the source's own sequence rules (ENG-090). Until then do not claim that any order book in a snapshot is proven continuous.
- Derivative validity window: valid_from and valid_until, when given, describe the half-open interval [valid_from, valid_until). In a VALID snapshot every observation that carries a window must apply at as_of_time_utc: valid_from not after as_of and valid_until after as_of. A value that is not yet applicable, or has expired, can appear only in a snapshot that is not VALID. Observations without a window are checked only by their event_time and received_at.
- VALID does not mean sufficient for any strategy; the required data of a strategy is defined in ENG-030.

## Fourth review of PR #9 (2026-12-16): documentation clarifications
- A missing validity endpoint means the interval is open on that side: no valid_from means applicable from the beginning, no valid_until means no known expiry. An observation with neither endpoint is checked only by its event_time and received_at.
- sequence_id is optional only while an order book is not VALID. A VALID book needs it, together with is_snapshot_complete and is_sequence_valid. The code checks that it is present, not that it matches a real stream.
