"""Monte Carlo simulation of NBA playoff series and the playoffs."""
from math import erf, sqrt

import numpy as np
import pandas as pd

HOME_EDGE = 2.5      # points the home team gets
MARGIN_SD = 13.0     # how much a game's margin varies around what we expect
PRIOR_GAMES = 15     # pretend every team also played this many average games
# True = the team with the better record is at home (2-2-1-1-1 format)
HOME_PATTERN = [True, True, False, False, True, False, True]


def add_ratings(teams):
    """Rating = average point margin, pulled toward 0 when few games are played."""
    teams = teams.copy()
    games = teams["wins"] + teams["losses"]
    margin = teams["points_for"] - teams["points_against"]
    teams["rating"] = margin * games / (games + PRIOR_GAMES)
    teams["win_pct"] = teams["wins"] / games.clip(lower=1)
    return teams


def game_prob(rating_a, rating_b, edge=0.0):
    """Chance A beats B if the margin is normal around (rating gap + home edge)."""
    expected = rating_a - rating_b + edge
    return 0.5 * (1 + erf(expected / (MARGIN_SD * sqrt(2))))


def prob_tables(ratings):
    """Win chance for every pair of teams: (row team at home, row team away)."""
    home = np.array([[game_prob(a, b, HOME_EDGE) for b in ratings] for a in ratings])
    away = np.array([[game_prob(a, b, -HOME_EDGE) for b in ratings] for a in ratings])
    return home, away


def play_series(high, low, tables, rng):
    """Play one best-of-7 in every simulation.

    high and low are arrays of team numbers; high has home court.
    Returns (winner array, number of games array).
    """
    home, away = tables
    probs = np.column_stack(
        [(home if at_home else away)[high, low] for at_home in HOME_PATTERN]
    )
    high_wins = (rng.random(probs.shape) < probs).cumsum(axis=1)
    low_wins = np.arange(1, 8) - high_wins
    games = np.argmax((high_wins == 4) | (low_wins == 4), axis=1) + 1
    high_won = high_wins[np.arange(len(high)), games - 1] == 4
    return np.where(high_won, high, low), games


def simulate_series(rating_high, rating_low, n=10_000, seed=None):
    """One matchup, many times. Team 0 has home court."""
    rng = np.random.default_rng(seed)
    tables = prob_tables([rating_high, rating_low])
    winners, games = play_series(np.zeros(n, int), np.ones(n, int), tables, rng)
    return pd.DataFrame({"winner": winners, "games": games})


def play_game(home_team, away_team, tables, rng):
    """One play-in game in every simulation. Returns (winners, losers)."""
    home_won = rng.random(len(home_team)) < tables[0][home_team, away_team]
    return (np.where(home_won, home_team, away_team),
            np.where(home_won, away_team, home_team))


def simulate_playoffs(teams, n=10_000, seed=None):
    """Simulate the play-in and playoffs, seeded from the current standings."""
    rng = np.random.default_rng(seed)
    teams = add_ratings(teams).reset_index(drop=True)
    tables = prob_tables(teams["rating"])
    # seeding order: win percentage, then rating as a simple tiebreaker
    order = teams.sort_values(["win_pct", "rating"], ascending=False).index
    rank = np.empty(len(teams), int)
    rank[order] = np.arange(len(teams))  # 0 = best record in the league

    def series(a, b):
        better = rank[a] < rank[b]
        return play_series(np.where(better, a, b), np.where(better, b, a), tables, rng)[0]

    made_playoffs = np.zeros(len(teams))
    conf_champ = np.zeros(len(teams))
    champions = []
    for conference in ["Eastern", "Western"]:
        ids = [i for i in order if teams.loc[i, "conference"] == conference]
        seeds = [np.full(n, i) for i in ids[:10]]
        # play-in: 7 v 8 winner is the 7 seed; loser then hosts the 9 v 10 winner
        seven, loser = play_game(seeds[6], seeds[7], tables, rng)
        survivor, _ = play_game(seeds[8], seeds[9], tables, rng)
        eight, _ = play_game(loser, survivor, tables, rng)
        field = seeds[:6] + [seven, eight]
        for team in field:
            made_playoffs += np.bincount(team, minlength=len(teams))
        a = series(field[0], field[7])
        b = series(field[3], field[4])
        c = series(field[2], field[5])
        d = series(field[1], field[6])
        champ = series(series(a, b), series(c, d))
        conf_champ += np.bincount(champ, minlength=len(teams))
        champions.append(champ)
    title = np.bincount(series(*champions), minlength=len(teams))

    teams["playoffs"] = made_playoffs / n
    teams["conf_finals_win"] = conf_champ / n
    teams["title"] = title / n
    return teams.sort_values("title", ascending=False).reset_index(drop=True)
