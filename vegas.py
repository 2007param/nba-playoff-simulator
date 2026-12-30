"""Compare the model with real DraftKings lines saved on Dec 29, 2026.

vegas_week17.csv: point spreads, from ESPN's NFL scoreboard feed
vegas_futures.csv: Super Bowl odds, from CBS Sports
https://www.cbssports.com/betting/news/super-bowl-futures-odds-2026-2027-nfl-season-how-where-to-bet-super-bowl-61/
Lines move, so these are a snapshot and not live.
"""
from pathlib import Path

import pandas as pd

from simulation import win_chance

FOLDER = Path(__file__).parent


def implied_chance(american_odds):
    """+260 means bet 100 to win 260, so the break-even chance is 100 / 360."""
    if american_odds > 0:
        return 100 / (american_odds + 100)
    return -american_odds / (-american_odds + 100)


def game_lines(table, edge):
    """Vegas and model margin for each week 17 game. Positive = home team favored."""
    rating = dict(zip(table["team"], table["rating"]))
    lines = pd.read_csv(FOLDER / "vegas_week17.csv")
    rows = []
    for g in lines.itertuples():
        home_edge = 0 if g.neutral else edge
        rows.append({
            "date": g.game_date,
            "home": g.home,
            "away": g.away,
            "vegas_home_by": -g.home_spread,
            "model_home_by": round(rating[g.home] - rating[g.away] + home_edge, 1),
            "model_home_win": win_chance(rating[g.home], rating[g.away], home_edge),
        })
    return pd.DataFrame(rows)


def futures(result):
    """Super Bowl chance: model next to DraftKings.

    Sportsbook chances add up to more than 100% (their profit), so they are
    scaled down to add to 100%.
    """
    odds = pd.read_csv(FOLDER / "vegas_futures.csv")
    chance = odds["american_odds"].apply(implied_chance)
    odds = odds.assign(vegas=chance / chance.sum())
    table = result[["team", "super_bowl"]].merge(odds[["team", "vegas"]], on="team", how="left")
    return table.rename(columns={"super_bowl": "model"}).sort_values("vegas", ascending=False)
