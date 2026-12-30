"""Super Bowl odds as they looked after each week of this season.

Each week uses only the games played by then. ESPN does not give old playoff
seeds, so the seeds here are ESTIMATED from the records at that point.
"""
import numpy as np
import pandas as pd

import db
import simulation

DIVISIONS = {
    "AFC East": ["Buffalo Bills", "Miami Dolphins", "New England Patriots", "New York Jets"],
    "AFC North": ["Baltimore Ravens", "Cincinnati Bengals", "Cleveland Browns", "Pittsburgh Steelers"],
    "AFC South": ["Houston Texans", "Indianapolis Colts", "Jacksonville Jaguars", "Tennessee Titans"],
    "AFC West": ["Denver Broncos", "Kansas City Chiefs", "Las Vegas Raiders", "Los Angeles Chargers"],
    "NFC East": ["Dallas Cowboys", "New York Giants", "Philadelphia Eagles", "Washington Commanders"],
    "NFC North": ["Chicago Bears", "Detroit Lions", "Green Bay Packers", "Minnesota Vikings"],
    "NFC South": ["Atlanta Falcons", "Carolina Panthers", "New Orleans Saints", "Tampa Bay Buccaneers"],
    "NFC West": ["Arizona Cardinals", "Los Angeles Rams", "San Francisco 49ers", "Seattle Seahawks"],
}
DIVISION_OF = {team: division for division, names in DIVISIONS.items() for team in names}


def estimate_seeds(table):
    """Seeds 1-4 are division leaders, 5-7 the best of the rest.

    Ties are broken by rating, which is simpler than the real NFL tiebreakers.
    """
    table = table.sort_values(["win_pct", "rating"], ascending=False)
    division = table["team"].map(DIVISION_OF)
    leader = ~division.duplicated()
    table = table.assign(leader=leader)
    table = table.sort_values(["conference", "leader", "win_pct", "rating"],
                              ascending=[True, False, False, False])
    return table.assign(seed=table.groupby("conference").cumcount() + 1).drop(columns="leader")


def standings_after(teams, games):
    """Wins, losses and ties counted from the games themselves."""
    results = games.assign(
        wins=(games["points_for"] > games["points_against"]).astype(int),
        losses=(games["points_for"] < games["points_against"]).astype(int),
        ties=(games["points_for"] == games["points_against"]).astype(int),
    )
    totals = results.groupby("team").agg(
        wins=("wins", "sum"), losses=("losses", "sum"), ties=("ties", "sum"),
        points_for=("points_for", "mean"), points_against=("points_against", "mean"),
    )
    return teams[["team", "conference"]].assign(seed=0).join(totals, on="team")


def weekly_odds(teams, games, first_week=4, n=3_000, edge=db.HOME_EDGE):
    """One row per week, one column per team: chance to win the Super Bowl."""
    weeks = {}
    for week in range(first_week, int(games["week"].max()) + 1):
        past = games[games["week"] <= week]
        table = db.query(standings_after(teams, past), past, "team_table", edge)
        np.random.seed(1)
        result = simulation.simulate_playoffs(estimate_seeds(table), n, edge)
        weeks[week] = result.set_index("team")["super_bowl"]
    # teams outside the top 7 that week had no chance in that week's bracket
    return pd.DataFrame(weeks).T.fillna(0).rename_axis("week")
