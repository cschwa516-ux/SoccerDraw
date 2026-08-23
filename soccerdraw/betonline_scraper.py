"""Scrape current soccer draw (3-way moneyline, full-time) odds from BetOnline.

BetOnline's sportsbook is a JS-rendered single-page app with no public/stable
JSON API, so this uses Playwright to load the real page and read the odds out
of the rendered DOM.

IMPORTANT - this WILL need tuning before it works:
    BetOnline's markup (class names, data-* attributes, layout) is not
    documented and changes without notice. The CSS selectors below are
    written generically and marked with `# ADJUST SELECTOR`. Before relying
    on this, open the soccer page in a real browser, use "Inspect Element"
    on a match row and on the draw-odds button, and update SELECTORS to
    match what you find. Running with --headed (headless=False) while you
    do this is the fastest way to iterate.

Also: review BetOnline's Terms of Service / robots.txt before scraping their
site, keep request volume low (this module scrapes a single page load, not a
per-match crawl), and don't use this for anything beyond personal,
non-commercial line-watching.
"""

from __future__ import annotations

import re
from typing import List, Optional

from .models import DrawLine
from .odds_utils import american_to_decimal

SOCCER_URL = "https://www.betonline.ag/sportsbook/soccer"

# CSS selectors for the rendered page. Update these after inspecting the
# live DOM -- see module docstring.
SELECTORS = {
    # One element per match row/card, containing the two team names and the
    # moneyline (1X2) odds buttons.
    "match_row": "[data-testid='event-row'], [class*='EventRow'], [class*='event-row']",
    # Team name elements within a match row (expects exactly 2: home, away).
    "team_name": "[data-testid='participant-name'], [class*='team-name'], [class*='participant']",
    # The three moneyline odds buttons within a match row, in Home/Draw/Away
    # order (BetOnline's default "1 X 2" market layout for soccer).
    "moneyline_odds": (
        "[data-testid='moneyline'] [data-testid='odds-button'], "
        "[class*='moneyline'] [class*='odds'], "
        "[class*='Moneyline'] button"
    ),
    "league_header": "[data-testid='league-header'], [class*='league-title'], [class*='LeagueHeader']",
}

AMERICAN_ODDS_RE = re.compile(r"[+-]\d{2,5}")


class BetOnlineScraper:
    def __init__(self, headless: bool = True, nav_timeout_ms: int = 30000):
        self.headless = headless
        self.nav_timeout_ms = nav_timeout_ms

    def get_draw_lines(self) -> List[DrawLine]:
        # Imported lazily so `pip install` of the rest of the package doesn't
        # require Playwright + a browser download unless this scraper is used.
        from playwright.sync_api import sync_playwright

        lines: List[DrawLine] = []

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=self.headless)
            page = browser.new_page(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
                )
            )
            page.set_default_timeout(self.nav_timeout_ms)
            page.goto(SOCCER_URL, wait_until="networkidle")

            # SPA odds boards render asynchronously after the initial navigation.
            page.wait_for_selector(SELECTORS["match_row"], timeout=self.nav_timeout_ms)

            rows = page.query_selector_all(SELECTORS["match_row"])
            current_league: Optional[str] = None

            for row in rows:
                league_el = row.query_selector(SELECTORS["league_header"])
                if league_el:
                    text = league_el.inner_text().strip()
                    if text:
                        current_league = text

                team_els = row.query_selector_all(SELECTORS["team_name"])
                if len(team_els) < 2:
                    continue  # ADJUST SELECTOR: didn't find both team names
                home = team_els[0].inner_text().strip()
                away = team_els[1].inner_text().strip()

                odds_els = row.query_selector_all(SELECTORS["moneyline_odds"])
                if len(odds_els) < 3:
                    continue  # not a 3-way (draw) market, or market not offered/visible

                draw_text = odds_els[1].inner_text().strip()
                match = AMERICAN_ODDS_RE.search(draw_text)
                if not match:
                    continue
                draw_american = int(match.group())

                lines.append(
                    DrawLine(
                        source="betonline",
                        league=current_league,
                        home_team=home,
                        away_team=away,
                        start_time=None,  # ADJUST SELECTOR if BetOnline shows a start time per row
                        draw_american=draw_american,
                        draw_decimal=american_to_decimal(draw_american),
                        scraped_at=DrawLine.now(),
                    )
                )

            browser.close()

        return lines


def scrape(headless: bool = True) -> List[DrawLine]:
    return BetOnlineScraper(headless=headless).get_draw_lines()
