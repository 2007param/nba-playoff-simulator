"""Get current NBA team stats from ESPN's public standings feed, with a saved backup."""
import pandas as pd
import requests

URL = "https://site.api.espn.com/apis/v2/sports/basketball/nba/standings?level=2"
BACKUP = "team_stats.csv"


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
    return pd.DataFrame(rows)


def load_teams():
    """Return (table, True) for live data or (table, False) for the backup file."""
    try:
        return fetch_live(), True
    except (requests.RequestException, KeyError, ValueError, TypeError):
        return pd.read_csv(BACKUP), False


if __name__ == "__main__":
    fetch_live().to_csv(BACKUP, index=False)
