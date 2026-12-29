"""Get current NBA team stats from ESPN's public standings feed, with a saved backup."""
import csv
import io
import math
from pathlib import Path

import requests

from db import COLUMNS

URL = "https://site.api.espn.com/apis/v2/sports/basketball/nba/standings?level=2"
BACKUP = Path(__file__).with_name("team_stats.csv")


def fetch_live():
    response = requests.get(URL, timeout=10)
    response.raise_for_status()
    rows = []
    for conference in response.json()["children"]:
        for entry in conference["standings"]["entries"]:
            stats = {s["name"]: s.get("value") for s in entry["stats"]}
            rows.append({
                "team": entry["team"]["displayName"],
                "conference": conference["name"].replace(" Conference", ""),
                "wins": int(stats["wins"]),
                "losses": int(stats["losses"]),
                "points_for": round(stats["avgPointsFor"], 1),
                "points_against": round(stats["avgPointsAgainst"], 1),
            })
    if len(rows) != 30:
        raise ValueError(f"expected 30 teams, got {len(rows)}")
    return rows


def parse_csv(text):
    """Read and check a team-stats CSV (the backup file or a visitor's upload)."""
    reader = csv.DictReader(io.StringIO(text))
    if not set(COLUMNS) <= set(reader.fieldnames or []):
        raise ValueError("CSV needs these columns: " + ", ".join(COLUMNS))
    rows = []
    for line in reader:
        row = {"team": (line["team"] or "").strip()[:60], "conference": (line["conference"] or "").strip()}
        for column in ("wins", "losses"):
            row[column] = int(line[column])
        for column in ("points_for", "points_against"):
            row[column] = float(line[column])
        numbers = [row[c] for c in COLUMNS[2:]]
        if not row["team"] or row["conference"] not in ("Eastern", "Western") \
                or not all(math.isfinite(x) and 0 <= x <= 250 for x in numbers):
            raise ValueError("Bad row: " + row["team"])
        rows.append(row)
        if len(rows) > 60:
            raise ValueError("Too many rows.")
    if len({r["team"] for r in rows}) != len(rows):
        raise ValueError("Each team can appear only once.")
    for conference in ("Eastern", "Western"):
        if sum(r["conference"] == conference for r in rows) < 10:
            raise ValueError("Each conference needs at least 10 teams.")
    return rows


def to_csv(rows, columns=None):
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=columns or list(rows[0]), extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def load_teams():
    """Return (rows, True) for live data or (rows, False) for the backup file."""
    try:
        return fetch_live(), True
    except (requests.RequestException, KeyError, ValueError, TypeError):
        return parse_csv(BACKUP.read_text(encoding="utf-8")), False


if __name__ == "__main__":
    BACKUP.write_text(to_csv(fetch_live(), COLUMNS), encoding="utf-8")
