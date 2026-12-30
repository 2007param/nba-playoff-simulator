"""Put the team stats into SQLite, run queries.sql, and start the simulations."""
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

import simulation

HOME_EDGE = 2.0  # points the home team gets
ROUNDS = 50  # passes over the ratings. 1 pass = ignore strength of schedule


def load_queries():
    """Make a dictionary of {name: SQL} from queries.sql."""
    text = Path(__file__).with_name("queries.sql").read_text(encoding="utf-8")
    queries = {}
    for block in text.split("\n-- name: ")[1:]:  # [0] is the comment at the top
        name, sql = block.split("\n", 1)
        queries[name] = sql
    return queries


SQL = load_queries()


def connect(teams, games, edge=HOME_EDGE, rounds=ROUNDS, injured=None, points=0.0):
    """Make a new database with the teams, games, ratings and win chances."""
    conn = sqlite3.connect(":memory:")
    conn.create_function("norm_cdf", 1, simulation.normal_cdf)
    conn.execute(SQL["schema"])
    teams.to_sql("teams", conn, if_exists="append", index=False)
    conn.execute(SQL["games_schema"])
    games.to_sql("games", conn, if_exists="append", index=False)
    conn.execute(SQL["ratings_start"])
    for i in range(rounds):
        conn.execute(SQL["ratings_step"], {"edge": edge})
        conn.execute("DROP TABLE ratings")
        conn.execute("ALTER TABLE new_ratings RENAME TO ratings")
    conn.execute(SQL["injury"], {"team": injured, "points": points})
    conn.execute(SQL["team_ratings"])
    conn.execute(SQL["win_prob"], {"edge": edge, "keep": 1.0})
    return conn


def query(teams, games, name, edge=HOME_EDGE, rounds=ROUNDS, injured=None, points=0.0, **values):
    """Run one SELECT from queries.sql and give back a table."""
    conn = connect(teams, games, edge, rounds, injured, points)
    return pd.read_sql_query(SQL[name], conn, params=values)


def single_game(teams, games, home, away, edge=HOME_EDGE, neutral=False, injured=None, points=0.0,
                weather=0.0):
    """Chance the home team wins. weather: 0 = normal, 0.5 = rating gap cut in half."""
    conn = connect(teams, games, edge, injured=injured, points=points)
    if neutral:  # same ratings, but nobody gets the home boost
        edge = 0
    conn.execute("DROP TABLE win_prob")
    conn.execute(SQL["win_prob"], {"edge": edge, "keep": 1 - weather})
    return pd.read_sql_query(SQL["single_game"], conn, params={"a": home, "b": away})["p_home"][0]


def simulate_playoffs(teams, games, n=5_000, edge=HOME_EDGE, seed=1, injured=None, points=0.0):
    """Play all four playoff rounds, n times."""
    table = query(teams, games, "team_table", edge, injured=injured, points=points)
    np.random.seed(seed)
    return simulation.simulate_playoffs(table, n, edge)


def playoff_paths(teams, games, n=5_000, edge=HOME_EDGE, seed=1, injured=None, points=0.0):
    """Same simulations as above, but give back every game each team played."""
    table = query(teams, games, "team_table", edge, injured=injured, points=points)
    np.random.seed(seed)
    log = []
    simulation.simulate_playoffs(table, n, edge, log)
    log = pd.DataFrame(log, columns=["round", "team", "opponent"])
    # each game counts for both teams
    both = pd.concat([log, log.rename(columns={"team": "opponent", "opponent": "team"})])
    names = dict(enumerate(table["team"]))
    return both.assign(team=both["team"].map(names), opponent=both["opponent"].map(names))
