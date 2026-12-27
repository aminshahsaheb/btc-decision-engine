from __future__ import annotations
import math
import time
import requests
import pandas as pd

from src.validation import validate_ohlcv

BASE = "https://fapi.binance.com"
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "BTC-Decision-Engine/0.2"})

def get_json(path: str, params: dict | None = None):
    response = SESSION.get(BASE + path, params=params or {}, timeout=15)
    response.raise_for_status()
    data = response.json()
    if isinstance(data, dict) and data.get("code") is not None and int(data.get("code", 0)) < 0:
        raise RuntimeError(data.get("msg", "Binance API error"))
    return data

def fetch_klines(interval: str, limit: int = 500) -> pd.DataFrame:
    raw = get_json("/fapi/v1/klines", {"symbol": "BTCUSDT", "interval": interval, "limit": limit})
    if not isinstance(raw, list) or len(raw) < 220:
        raise ValueError(f"کندل کافی برای {interval} دریافت نشد.")
    cols = ["open_time","open","high","low","close","volume","close_time",
            "quote_volume","trades","taker_buy_base","taker_buy_quote","ignore"]
    df = pd.DataFrame(raw, columns=cols)
    df["time"] = pd.to_datetime(pd.to_numeric(df.open_time), unit="ms", utc=True)
    df["close_time"] = pd.to_numeric(df.close_time, errors="coerce")

    if df["close_time"].isna().any() or not df["close_time"].map(
        lambda value: pd.notna(value) and value >= 0
    ).all():
        raise ValueError("Invalid candle close_time received from Binance.")
    for col in ["open","high","low","close","volume","taker_buy_base","taker_buy_quote"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    # Keep only fully closed candles; never use the forming candle.
    now_ms = int(time.time() * 1000)
    df = df[df.close_time < now_ms].copy()
    df = df[["time","open","high","low","close","volume","taker_buy_base","taker_buy_quote"]].copy()

    if len(df) < 210:
        raise ValueError(f"پس از حذف کندل باز، دادهٔ کافی برای {interval} باقی نماند.")

    validate_ohlcv(df, interval)
    return df

def _optional_funding(premium: dict):
    """Information only (D-009): a missing or invalid funding rate is None, never an error."""
    raw = premium.get("lastFundingRate")
    if isinstance(raw, bool):
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def _book_side_quantity(levels) -> float:
    """Total quantity of the best 20 levels. Raises ValueError for any invalid level."""
    if not isinstance(levels, list) or not levels:
        raise ValueError("Order book must contain bids and asks.")
    total = 0.0
    for level in levels[:20]:
        if not isinstance(level, (list, tuple)) or len(level) != 2:
            raise ValueError("Invalid order book level.")
        try:
            price = float(level[0])
            quantity = float(level[1])
        except (TypeError, ValueError) as exc:
            raise ValueError("Invalid order book number.") from exc
        if not math.isfinite(price) or not math.isfinite(quantity) or price <= 0 or quantity <= 0:
            raise ValueError("Order book values must be finite and positive.")
        total += quantity
    return total


def _optional_book() -> dict:
    """Information only (D-010): a failed or invalid order book request gives None values."""
    unavailable = {"book_imbalance": None, "book_bid_qty": None, "book_ask_qty": None}
    try:
        depth = get_json("/fapi/v1/depth", {"symbol": "BTCUSDT", "limit": 100})
        if not isinstance(depth, dict):
            raise ValueError("Invalid order book response.")
        bid_qty = _book_side_quantity(depth.get("bids"))
        ask_qty = _book_side_quantity(depth.get("asks"))
    except (requests.RequestException, RuntimeError, ValueError):
        return unavailable
    denom = bid_qty + ask_qty
    if not math.isfinite(denom) or denom <= 0:
        return unavailable
    return {"book_imbalance": (bid_qty - ask_qty) / denom, "book_bid_qty": bid_qty, "book_ask_qty": ask_qty}


def fetch_derivatives_snapshot() -> dict:
    """Mark price and open interest are required. Funding and order book are information only."""
    premium = get_json("/fapi/v1/premiumIndex", {"symbol": "BTCUSDT"})
    oi = get_json("/fapi/v1/openInterest", {"symbol": "BTCUSDT"})

    if not isinstance(premium, dict):
        raise ValueError("Invalid premiumIndex response.")
    if not isinstance(oi, dict):
        raise ValueError("Invalid openInterest response.")

    try:
        mark_price = float(premium["markPrice"])
        open_interest = float(oi["openInterest"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("Missing or invalid derivatives value.") from exc

    if not math.isfinite(mark_price) or mark_price <= 0:
        raise ValueError("Mark price must be finite and positive.")
    if not math.isfinite(open_interest) or open_interest <= 0:
        raise ValueError("Open interest must be finite and positive.")

    return {
        "funding_rate": _optional_funding(premium),
        "mark_price": mark_price,
        "open_interest": open_interest,
        **_optional_book(),
        "snapshot_time": pd.Timestamp.now(tz="UTC"),
    }

def load_all():
    data = {tf: fetch_klines(tf) for tf in ["15m","1h","4h"]}
    deriv = fetch_derivatives_snapshot()
    return data, deriv
