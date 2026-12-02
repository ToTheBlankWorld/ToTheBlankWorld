#!/usr/bin/env python3
"""Scrape the public GitHub contribution calendar into data/contributions.json.

No dependencies, no token: this reads the same HTML fragment the profile page
loads (https://github.com/users/<user>/contributions). GitHub renders every day
as a <td class="ContributionCalendar-day"> with data-date / data-level, and a
<tool-tip for="..."> carrying the exact count.

Usage:
    python scripts/fetch_contributions.py [username]
"""

from __future__ import annotations

import json
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "contributions.json"
USER = sys.argv[1] if len(sys.argv) > 1 else "ToTheBlankWorld"
URL = f"https://github.com/users/{USER}/contributions"

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

TD_RE = re.compile(r"<td\b[^>]*ContributionCalendar-day[^>]*>", re.I)
TIP_RE = re.compile(
    r'<tool-tip\b[^>]*\bfor="([^"]+)"[^>]*>(.*?)</tool-tip>', re.I | re.S
)
ID_RE = re.compile(r'\bid="([^"]+)"')
DATE_RE = re.compile(r'\bdata-date="([^"]+)"')
LEVEL_RE = re.compile(r'\bdata-level="([0-9])"')
TOTAL_RE = re.compile(r"([\d,]+)\s+contributions?\s+in\s+the\s+last\s+year", re.I)


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", errors="replace")


def profile_stats(user: str) -> dict:
    """Public repo / follower counts. Best effort: the calendar is the priority."""
    try:
        req = urllib.request.Request(
            f"https://api.github.com/users/{user}",
            headers={"User-Agent": UA, "Accept": "application/vnd.github+json"},
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            api = json.loads(resp.read().decode("utf-8"))
        return {
            "public_repos": api.get("public_repos", 0),
            "followers": api.get("followers", 0),
        }
    except Exception as exc:  # noqa: BLE001 - never fail the run over a vanity number
        print(f"warn: profile stats unavailable ({exc})", file=sys.stderr)
        return {}



def parse_counts(html: str) -> dict[str, int]:
    """Map element id -> contribution count, using the tooltip text."""
    counts: dict[str, int] = {}
    for target, tip in TIP_RE.findall(html):
        text = re.sub(r"<[^>]+>", " ", tip)
        m = re.search(r"(\d+|No)\s+contributions?\b", text, re.I)
        if not m:
            continue
        value = m.group(1).lower()
        counts[target] = 0 if value == "no" else int(value)
    return counts


def main() -> int:
    html = fetch(URL)
    counts = parse_counts(html)

    days: list[dict] = []
    for tag in TD_RE.findall(html):
        date_m, level_m, id_m = DATE_RE.search(tag), LEVEL_RE.search(tag), ID_RE.search(tag)
        if not (date_m and level_m and id_m):
            continue
        elem_id = id_m.group(1)
        days.append(
            {
                "date": date_m.group(1),
                "count": int(counts.get(elem_id, 0)),
                "level": int(level_m.group(1)),
            }
        )

    if not days:
        print("error: no contribution days parsed (GitHub markup changed?)", file=sys.stderr)
        return 1

    # GitHub renders columns (weeks) in order, each column being one weekday,
    # so the returned list is chronological by week but not by date. Sort by date.
    days.sort(key=lambda d: d["date"])

    total_m = TOTAL_RE.search(html)
    total = int(total_m.group(1).replace(",", "")) if total_m else sum(d["count"] for d in days)

    payload = {
        "username": USER,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total": total,
        "from": days[0]["date"],
        "to": days[-1]["date"],
        **profile_stats(USER),
        "days": days,
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8")
    print(f"{total} contributions | {len(days)} days | {payload['from']} -> {payload['to']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
