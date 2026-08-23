"""CLI: pull current soccer draw odds from Pinnacle and/or BetOnline.

Examples:
    python -m soccerdraw.cli --source pinnacle
    python -m soccerdraw.cli --source betonline --headed
    python -m soccerdraw.cli --source both --format csv --out draws.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from typing import List

from .models import DrawLine


def _run_pinnacle(args: argparse.Namespace) -> List[DrawLine]:
    from .pinnacle_scraper import PinnacleScraper

    return PinnacleScraper(api_key=args.pinnacle_api_key).get_draw_lines()


def _run_betonline(args: argparse.Namespace) -> List[DrawLine]:
    from .betonline_scraper import BetOnlineScraper

    return BetOnlineScraper(headless=not args.headed).get_draw_lines()


def collect(args: argparse.Namespace) -> List[DrawLine]:
    lines: List[DrawLine] = []
    errors: List[str] = []

    if args.source in ("pinnacle", "both"):
        try:
            lines.extend(_run_pinnacle(args))
        except Exception as exc:  # noqa: BLE001 - surface as a warning, keep going
            errors.append(f"pinnacle: {exc}")

    if args.source in ("betonline", "both"):
        try:
            lines.extend(_run_betonline(args))
        except Exception as exc:  # noqa: BLE001
            errors.append(f"betonline: {exc}")

    for err in errors:
        print(f"warning: {err}", file=sys.stderr)

    return lines


def write_output(lines: List[DrawLine], fmt: str, out: str | None) -> None:
    rows = [line.to_dict() for line in lines]

    if fmt == "json":
        text = json.dumps(rows, indent=2)
    elif fmt == "csv":
        import io

        buf = io.StringIO()
        fieldnames = list(rows[0].keys()) if rows else [f.name for f in DrawLine.__dataclass_fields__.values()]
        writer = csv.DictWriter(buf, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
        text = buf.getvalue()
    else:  # table
        if not rows:
            text = "(no draw lines found)"
        else:
            headers = ["source", "league", "home_team", "away_team", "draw_american", "draw_decimal"]
            widths = [max(len(h), max((len(str(r.get(h, ""))) for r in rows), default=0)) for h in headers]
            lines_out = [" | ".join(h.ljust(w) for h, w in zip(headers, widths))]
            lines_out.append("-+-".join("-" * w for w in widths))
            for r in rows:
                lines_out.append(" | ".join(str(r.get(h, "")).ljust(w) for h, w in zip(headers, widths)))
            text = "\n".join(lines_out)

    if out:
        with open(out, "w", newline="") as f:
            f.write(text)
    else:
        print(text)


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", choices=["pinnacle", "betonline", "both"], default="both")
    parser.add_argument("--format", choices=["table", "json", "csv"], default="table")
    parser.add_argument("--out", help="Write output to this file instead of stdout")
    parser.add_argument(
        "--pinnacle-api-key",
        default=None,
        help="Overrides PINNACLE_API_KEY env var (see pinnacle_scraper.py docstring)",
    )
    parser.add_argument(
        "--headed",
        action="store_true",
        help="Run the BetOnline browser with a visible window (useful while fixing selectors)",
    )
    args = parser.parse_args(argv)

    lines = collect(args)
    write_output(lines, args.format, args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
