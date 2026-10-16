"""Domain primitives independent of Discord and database adapters."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import timedelta

_DURATION_RE = re.compile(r"^(?P<amount>[1-9][0-9]*)\s*(?P<unit>m|h|d)$", re.IGNORECASE)


@dataclass(frozen=True)
class Duration:
    amount: int
    unit: str

    @property
    def delta(self) -> timedelta:
        return {"m": timedelta(minutes=self.amount), "h": timedelta(hours=self.amount), "d": timedelta(days=self.amount)}[self.unit]


def parse_duration(value: str) -> Duration:
    match = _DURATION_RE.fullmatch(value.strip())
    if not match:
        raise ValueError("Duration must be a positive number followed by m, h, or d")
    return Duration(int(match.group("amount")), match.group("unit").lower())
