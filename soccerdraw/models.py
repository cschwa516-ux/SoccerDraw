"""Shared data model for a scraped draw line."""

from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Optional


@dataclass
class DrawLine:
    """A single "draw" (tie) price for one soccer match from one book."""

    source: str  # "pinnacle" | "betonline"
    league: Optional[str]
    home_team: str
    away_team: str
    start_time: Optional[str]  # ISO-8601 string, book-local meaning preserved as given
    draw_american: Optional[int]  # e.g. +230, -110
    draw_decimal: Optional[float]  # e.g. 3.30
    scraped_at: str  # ISO-8601 UTC timestamp of when we captured the price

    @classmethod
    def now(cls) -> str:
        return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"

    def to_dict(self) -> dict:
        return asdict(self)
