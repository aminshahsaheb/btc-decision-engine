"""Shared checks for the data and decision contracts (ENG-010).

Pure standard library. No network, no files, no clock. Every check raises ContractError and names the field.
"""
from __future__ import annotations

import math
import numbers
import re
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from enum import Enum
from typing import Any

_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_HEX40 = re.compile(r"^[0-9a-f]{40}$")


class ContractError(ValueError):
    """A value violates a contract (a ValueError, like the existing validation module)."""


def assign(obj: Any, **values: Any) -> None:
    """Set fields of a frozen dataclass from inside __post_init__."""
    for key, value in values.items():
        object.__setattr__(obj, key, value)


def utc(value: Any, name: str) -> datetime:
    if not isinstance(value, datetime):
        raise ContractError(f"{name}: must be a datetime, got {type(value).__name__}")
    offset = value.utcoffset()
    if value.tzinfo is None or offset is None:
        raise ContractError(f"{name}: naive timestamps are rejected; use timezone-aware UTC")
    if offset != timedelta(0):
        raise ContractError(f"{name}: must be UTC (offset zero)")
    return value


def num(value: Any, name: str, *, positive: bool = False, non_negative: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        raise ContractError(f"{name}: must be a real number")
    x = float(value)
    if not math.isfinite(x):
        raise ContractError(f"{name}: must be finite (NaN and infinity are rejected)")
    if positive and x <= 0:
        raise ContractError(f"{name}: must be positive")
    if non_negative and x < 0:
        raise ContractError(f"{name}: must not be negative")
    return x


def integer(value: Any, name: str, *, non_negative: bool = False) -> int:
    if isinstance(value, bool) or not isinstance(value, numbers.Integral):
        raise ContractError(f"{name}: must be an integer")
    x = int(value)
    if non_negative and x < 0:
        raise ContractError(f"{name}: must not be negative")
    return x


def boolean(value: Any, name: str) -> bool:
    if not isinstance(value, bool):
        raise ContractError(f"{name}: must be true or false")
    return value


def text(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ContractError(f"{name}: must be a non-empty string")
    return value


def texts(values: Any, name: str) -> tuple[str, ...]:
    if isinstance(values, (str, bytes)) or not isinstance(values, Sequence):
        raise ContractError(f"{name}: must be a list or tuple of strings")
    return tuple(text(v, f"{name}[{i}]") for i, v in enumerate(values))


def sha256_hex(value: Any, name: str) -> str:
    if not isinstance(value, str) or not _HEX64.match(value):
        raise ContractError(f"{name}: must be 64 lowercase hexadecimal characters")
    return value


def git_sha(value: Any, name: str) -> str:
    if not isinstance(value, str) or not _HEX40.match(value):
        raise ContractError(f"{name}: must be 40 lowercase hexadecimal characters")
    return value


def member(value: Any, enum_cls: type[Enum], name: str):
    if isinstance(value, enum_cls):
        return value
    if isinstance(value, str):
        try:
            return enum_cls(value)
        except ValueError:
            pass
    raise ContractError(f"{name}: must be one of {[m.value for m in enum_cls]}, got {value!r}")


def pair_items(value: Any, name: str) -> list[tuple[Any, Any]]:
    """Accept a mapping or a sequence of (key, value) pairs (so that dataclasses.replace works); sort by key."""
    if isinstance(value, Mapping):
        items = list(value.items())
    elif isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        items = []
        for i, pair in enumerate(value):
            if isinstance(pair, (str, bytes)) or not isinstance(pair, Sequence) or len(pair) != 2:
                raise ContractError(f"{name}[{i}]: must be a (key, value) pair")
            items.append((pair[0], pair[1]))
    else:
        raise ContractError(f"{name}: must be a mapping or a sequence of pairs")
    keys = [str(k) for k, _ in items]
    if len(set(keys)) != len(keys):
        raise ContractError(f"{name}: duplicate keys")
    return sorted(items, key=lambda kv: str(kv[0]))


def float_pairs(value: Any, name: str) -> tuple[tuple[str, float], ...]:
    return tuple(
        (text(k, f"{name} key"), num(v, f"{name}[{k}]", non_negative=True)) for k, v in pair_items(value, name)
    )
