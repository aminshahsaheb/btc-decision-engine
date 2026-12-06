# Telegram paths and freeze list

Date: 2026-12-06. Basis: origin/main 7746cf75118a218584b23337c797ed79994f0e35 and the controlling engineering prompt (section 4). Only the names of secrets appear here; their values were never read. Evidence IDs refer to docs/EVIDENCE_LEDGER.md.

**خلاصهٔ فارسی:** این سند مسیرهای ارسال تلگرام و فهرست چیزهای منجمد را ثبت می‌کند. هیچ‌کدام بدون اجازهٔ جدا و صریح مالک عوض نمی‌شوند.

## 1. Paths found
| Path | Components | Schedule | Records on the alert-log branch |
|---|---|---|---|
| A. Main BTC alert | .github/workflows/alerts.yml; scripts/alerts.py (Telegram request at line 205); docs/ALERT_RULES_v1.md and docs/ALERT_RULES_v2.md | cron `5 * * * *` (alerts.yml line 4) | alerts.csv (v1), alerts_v2.csv (v2) |
| B. Trend daily | .github/workflows/trend-daily.yml; scripts/trend_state.py, scripts/trend_notify.py, scripts/trend_common.py; docs/TREND_ALERT_v1.md; vendor/trend-setup/ (hash pinned) | cron `15 0 * * *` (trend-daily.yml line 5) | trend_daily.csv (and trend_msgs.csv once a message is sent) |
| C. Manual, can send a real message | .github/workflows/alert-plumbing-test.yml (fixed test text, curl at line 23); .github/workflows/source-check.yml with scripts/source_check.py (request at line 82) | workflow_dispatch only (alert-plumbing-test.yml line 3; source-check.yml line 3) | none |
Secrets referenced by the four workflows: TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID (alert-plumbing-test.yml lines 19 to 20; alerts.yml 43 to 44; source-check.yml 14 to 15; trend-daily.yml 70 to 71).
Path B imports scripts/alerts.py: scripts/trend_notify.py line 12 is "import alerts as al" (E-35). The freeze of scripts/alerts.py therefore covers both paths, and a change to it could alter both.

## 2. Frozen: no change without a separate, explicit owner authorisation
- Signal definitions, thresholds, timeframes, data source and candle scanning rules.
- Maximum alert age, cooldown rules, deduplication.
- Message content and format; alert schedule.
- The PENDING, SENT and UNCERTAIN handling, recovery rules and concurrency rules.
- CSV schemas and every existing historical record; the alert-log branch itself.
- For path B: schedule, signal logic, message path, vendor code and its hashes, historical records.
A future v3 of the alert rules must be a new file (ALERT_RULES_v3.md) and run first in shadow mode without sending messages.

## 3. Safety rules for audits and tests
- Do not dispatch alerts.yml, trend-daily.yml or alert-plumbing-test.yml; do not run source-check.yml either. All four workflows have a manual trigger (workflow_dispatch; E-28), so a manual dispatch is possible and must not be done.
- Do not run a script that sends a message; do not read or print the token; no test may reach the real bot.
- The new decision engine is not connected to any Telegram path.

## 4. Evaluation stays separate
Delivery reliability (did the message arrive, how late, was a row logged) is judged apart from market usefulness. A message that matched a later move is one observation, not statistical evidence. Owner feedback about matches is kept apart from the original alert records and is not used to tune rules.
