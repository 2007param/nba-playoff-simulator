"""Put the team stats into SQLite, run queries.sql, and start the simulations."""
import sqlite3
from contextlib import closing
from pathlib import Path

import numpy as np
import pandas as pd

import simulation

HOME_EDGE = 2.5  # points the home team gets


def load_queries():
    """Make a dictionary of {name: SQL} from queries.sql."""
    text = Path(__file__).with_name("queries.sql").read_text(encoding="utf-8")
    queries = {}
    for block in text.split("\n-- name: ")[1:]:  # [0] is the comment at the top
        name, sql = block.split("\n", 1)
        queries[name] = sql
    return queries


SQL = load_queries()


def connect(teams):
    """Make a new database with the teams, ratings and standings tables."""
    conn = sqlite3.connect(":memory:")
    numbered = teams.assign(team_id=np.arange(1, len(teams) + 1))
    numbered.to_sql("teams", conn, index=False)
    ratings = pd.read_sql_query(SQL["ratings"], conn)
    ratings.to_sql("team_ratings", conn, index=False)
    standings = pd.read_sql_query(SQL["standings"], conn)
    standings.to_sql("standings", conn, index=False)
    return conn


def query(teams, name):
    """Run one SELECT from queries.sql and give back a table."""
    with closing(connect(teams)) as conn:
        return pd.read_sql_query(SQL[name], conn)


def single_game(teams, home, away, edge=HOME_EDGE):
    """Chance the home team wins."""
    ratings = query(teams, "team_table").set_index("team").get("rating")
    return simulation.win_chance(ratings.loc[home], ratings.loc[away], edge)


def simulate_series(teams, a, b, n=10_000, edge=HOME_EDGE, seed=1):
    """Play a best-of-7 between a and b, n times."""
    table = query(teams, "team_table")
    np.random.seed(seed)
    return simulation.simulate_series(table, a, b, n, edge)


def simulate_playoffs(teams, n=5_000, edge=HOME_EDGE, seed=1):
    """Play the play-in and all four playoff rounds, n times."""
    table = query(teams, "team_table")
    np.random.seed(seed)
    return simulation.simulate_playoffs(table, n, edge)
