# ENG-030 execution record (2026-12-29): data quality and time

Status: IMPLEMENTED on branch feat/eng-030-data-quality-2026-12-29, stacked on ENG-020 (c7a9b6d356a7a999839e5627e6f30790090ef264); not merged; not reviewed.
Authority: the owner's directive of 2026-12-26 in the working conversation (a record, not observed in GitHub).
All tests are synthetic and by the same author as the code. Nothing here was run against a live exchange.

## Before
assess_data() checked candle count, validate_ohlcv() and derivative numbers, and knew VALID, INVALID and STALE. Gaps, duplicates, grid alignment, cross-timeframe alignment, clock skew and receive times were not classified. MarketSnapshot and DataQualityReport existed but nothing used them. Every request had one attempt and one error shape.

## After
src/quality.py (pure) returns the DataQualityReport contract. Severity: INVALID, CONFLICTED, INCOMPLETE, UNSYNCED, STALE, VALID (meanings in the module text). decide() still returns NO TRADE for every status other than VALID. A VALID status also has to pass validate_ohlcv() and the MarketSnapshot contract.

## Engineering defaults (not research results)
| Limit | Value | Reason |
|---|---|---|
| publication grace | 60 s | a candle that just closed may not be served yet |
| derivative age | 60 s | one cycle fetches and decides within seconds |
| clock skew | 30 s | larger differences make event times untrustworthy |
| minimum candles | 220 per timeframe | unchanged from before |

## Strict choices and their effect
- Any gap anywhere in a fetched frame makes the data INCOMPLETE. Nothing is filled.
- A higher timeframe that is newer than the 15m decision candle makes the data UNSYNCED.
- A local clock that differs from the exchange by more than 30 s stops decisions.

## Adapter
Error kinds: TIMEOUT, NETWORK, SERVER, RATE_LIMIT, HTTP, PARTIAL, CONTENT. Only TIMEOUT, NETWORK and SERVER are retried (3 attempts, waits 1 s and 2 s), public GET only. The optional order book is never retried. Candles carry their receive time; derivative values carry the exchange time of the premium index (when given) and the receive time.

## Required derivative values (finding)
mark_price and open_interest stay required, but no rule in decide() uses either of them after ENG-020. Keeping or dropping the requirement is an open question; it was not changed.

## Limits
- The snapshot hashes are provisional hashes of normalised frames, not of exchange responses (ENG-040).
- Price consistency between timeframes is not checked (no justified tolerance yet).
- A failed fetch is still not journalled (ENG-050).
- The order book is not put into the snapshot: one REST snapshot has no proven continuity.
- Behaviour against the live exchange is NOT VERIFIED.

## Tests changed on purpose
tests/test_assessment.py: a short and a missing timeframe are INCOMPLETE, not INVALID. tests/test_adapter_optional.py: the adapter clock is fixed to the test's decision time.

## Tests
python -m pytest -q: 705 passed before, 757 passed after (owner machine).
Commits: 63d6122, d07750b.

## Open items (not decided)
1. The three limits above. 2. Whether any gap should block, or only a gap inside the last N candles. 3. Cross-timeframe price consistency. 4. Whether mark_price and open_interest stay required.

## Follow-up: deprecation warnings (found in the first run)
The first run of this branch raised 1442 DeprecationWarnings on the owner machine (pandas 2.3.3, NumPy 2.5.4): building a pandas Timedelta from keywords or text warns there. The gate did that twice per call and its tests did it often; the author had only pandas 3.0.6, where the warning does not appear. Both now use epoch seconds, and one test fails if the gate raises a DeprecationWarning. After the change: 758 passed with no warnings (owner machine). No threshold or status rule changed.
