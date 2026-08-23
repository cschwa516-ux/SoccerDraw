"""Scrape current soccer draw (3-way moneyline, full-time) odds from Pinnacle.

Pinnacle's public web client (pinnacle.com) is a JS app that pulls its data
from a JSON API at ``guest.api.arcadia.pinnacle.com``. That API is not
officially documented or supported, has no auth beyond a static "app" API
key that ships in Pinnacle's own front-end bundle (visible to any browser
that loads pinnacle.com), and its response shape can and does drift over
time. Treat this module as a starting point you may need to patch, not a
guaranteed-stable integration. Always check Pinnacle's Terms of Service
before running this against their production systems, keep request volume
low, and cache results instead of polling tightly.

How to get PINNACLE_API_KEY:
    1. Open https://www.pinnacle.com/en/soccer/matchups in a browser.
    2. Open DevTools -> Network, filter for "arcadia.pinnacle.com".
    3. Pick any XHR request to that host and copy the ``X-API-Key`` request
       header value.
    4. Export it: ``export PINNACLE_API_KEY=...`` (or pass api_key= directly).
"""

from __future__ import annotations

import os
import time
from typing import Iterable, List, Optional

import requests

from .models import DrawLine
from .odds_utils import american_to_decimal

BASE_URL = "https://guest.api.arcadia.pinnacle.com/0.1"
SOCCER_SPORT_ID = 29  # Pinnacle's internal sport id for Soccer
FULL_TIME_PERIOD = 0  # period 0 == full match (not 1st/2nd half)
REQUEST_TIMEOUT = 15


class PinnacleScraper:
    def __init__(self, api_key: Optional[str] = None, session: Optional[requests.Session] = None):
        self.api_key = api_key or os.environ.get("PINNACLE_API_KEY")
        if not self.api_key:
            raise ValueError(
                "Missing Pinnacle API key. Pass api_key=... or set the "
                "PINNACLE_API_KEY environment variable (see module docstring "
                "for how to capture one from your browser's dev tools)."
            )
        self.session = session or requests.Session()
        self.session.headers.update(
            {
                "X-API-Key": self.api_key,
                "User-Agent": (
                    "Mozilla/5.0 (compatible; SoccerDraw/1.0; "
                    "+https://github.com/) requests"
                ),
                "Accept": "application/json",
            }
        )

    def _get(self, path: str, params: Optional[dict] = None) -> dict:
        resp = self.session.get(f"{BASE_URL}{path}", params=params, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        return resp.json()

    def _list_matchups(self) -> List[dict]:
        """All upcoming/live soccer matchups (all leagues)."""
        data = self._get(f"/sports/{SOCCER_SPORT_ID}/matchups", params={"withSpecials": "false"})
        # Some matchups are parents that only group live "specials" (e.g. player props)
        # and have no direct moneyline market of their own; skip those.
        return [m for m in data if not m.get("isSpecial")]

    def _draw_market_for(self, matchup_id: int) -> Optional[dict]:
        markets = self._get(f"/matchups/{matchup_id}/markets/related/straight")
        for market in markets:
            if (
                market.get("type") == "moneyline"
                and market.get("period") == FULL_TIME_PERIOD
                and market.get("status") == "open"
            ):
                return market
        return None

    @staticmethod
    def _extract_draw_price(market: dict) -> Optional[int]:
        for price in market.get("prices", []):
            if price.get("designation") == "draw":
                return price.get("price")
        return None

    def get_draw_lines(self, delay_between_requests: float = 0.3) -> List[DrawLine]:
        """Fetch current draw odds for every soccer match Pinnacle lists.

        ``delay_between_requests`` throttles the per-matchup market lookups
        so we're not hammering the API; increase it if you see 429s.
        """
        lines: List[DrawLine] = []
        for matchup in self._list_matchups():
            participants = matchup.get("participants", [])
            home = next((p.get("name") for p in participants if p.get("alignment") == "home"), None)
            away = next((p.get("name") for p in participants if p.get("alignment") == "away"), None)
            if not home or not away:
                continue

            try:
                market = self._draw_market_for(matchup["id"])
            except requests.HTTPError:
                continue
            finally:
                if delay_between_requests:
                    time.sleep(delay_between_requests)

            if not market:
                continue  # e.g. a 2-way market (no draw offered), or market closed

            draw_price = self._extract_draw_price(market)
            if draw_price is None:
                continue

            league = (matchup.get("league") or {}).get("name")
            lines.append(
                DrawLine(
                    source="pinnacle",
                    league=league,
                    home_team=home,
                    away_team=away,
                    start_time=matchup.get("startTime"),
                    draw_american=draw_price,
                    draw_decimal=american_to_decimal(draw_price),
                    scraped_at=DrawLine.now(),
                )
            )
        return lines


def scrape(api_key: Optional[str] = None) -> List[DrawLine]:
    return PinnacleScraper(api_key=api_key).get_draw_lines()
