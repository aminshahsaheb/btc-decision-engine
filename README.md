# BTC Decision Engine

Decision-support tool for BTC/USDT perpetual futures (public Binance market data).

## Status
Version 0.3 is under development. It is NOT validated.

- It does NOT place orders and needs no API keys.
- No backtest, walk-forward or paper-trading evidence exists yet.
- Nothing here is financial advice and no profitability is claimed.
- Tests passing means the code behaves as tested, not that any strategy is profitable.

## Run
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py

## Tests
pip install pytest && python -m pytest -q

## Documents
- ARCHITECTURE_SPEC.md: proposed design
- PROJECT_LOG.md: project log
- project_control/: status, decisions, changelog, test evidence

No license is granted yet (all rights reserved by default).

## Python support

The locked runtime is supported on Python 3.12–3.14. The lock file pins NumPy 2.5.4, which requires Python 3.12 or newer. Python 3.10 reached end of life on 2026-10-01 and is not supported by this dependency lock. The CI workflow tests Python 3.12, 3.13 and 3.14.
