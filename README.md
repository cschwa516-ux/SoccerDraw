# SoccerDraw
Selling Draws in Non Group Stage Games

## Draw-odds scraper

`soccerdraw/` pulls the current "draw" (tie) price for every soccer match
listed on Pinnacle and/or BetOnline.

- **Pinnacle** (`soccerdraw/pinnacle_scraper.py`): calls Pinnacle's own
  (unofficial, undocumented) JSON API directly over HTTPS. Fast and doesn't
  need a browser, but requires an API key captured from your browser's dev
  tools — see the docstring at the top of that file for the exact steps.
- **BetOnline** (`soccerdraw/betonline_scraper.py`): BetOnline has no public
  API, so this drives a headless Chromium browser via Playwright and reads
  odds out of the rendered page. The CSS selectors are marked
  `# ADJUST SELECTOR` and will likely need updating to match BetOnline's
  current markup — run with `--headed` while you fix them so you can watch
  the page load.

Before running either scraper, read that book's Terms of Service /
robots.txt and make sure automated access is something you're allowed to
do; keep request volume low regardless.

### Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium   # only needed for the BetOnline scraper
export PINNACLE_API_KEY=...   # only needed for the Pinnacle scraper
```

### Usage

```bash
# Both books, printed as a table
python -m soccerdraw.cli --source both

# Just Pinnacle, as JSON
python -m soccerdraw.cli --source pinnacle --format json

# Just BetOnline, visible browser (for debugging selectors), write to CSV
python -m soccerdraw.cli --source betonline --headed --format csv --out draws.csv
```

Or use the scrapers directly in Python:

```python
from soccerdraw.pinnacle_scraper import PinnacleScraper
from soccerdraw.betonline_scraper import BetOnlineScraper

pinnacle_lines = PinnacleScraper(api_key="...").get_draw_lines()
betonline_lines = BetOnlineScraper().get_draw_lines()
```

Each result is a `DrawLine` (see `soccerdraw/models.py`) with the matchup's
teams, league, start time (Pinnacle only), and the draw price in both
American and decimal odds.
