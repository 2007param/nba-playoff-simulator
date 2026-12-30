"""Put the team stats into SQLite, run queries.sql, and start the simulations."""
import sqlite3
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


def connect(teams, edge=HOME_EDGE):
    """Make a new database with the teams, ratings, standings and win chances."""
    conn = sqlite3.connect(":memory:")
    conn.create_function("norm_cdf", 1, simulation.normal_cdf)
    conn.execute(SQL["schema"])
    teams.to_sql("teams", conn, if_exists="append", index=False)
    conn.execute(SQL["ratings"])
    conn.execute(SQL["standings"])
    conn.execute(SQL["win_prob"], {"edge": edge})
    return conn


def query(teams, name, edge=HOME_EDGE, **values):
    """Run one SELECT from queries.sql and give back a table."""
    return pd.read_sql_query(SQL[name], connect(teams, edge), params=values)


def single_game(teams, home, away, edge=HOME_EDGE):
    """Chance the home team wins."""
    return query(teams, "single_game", edge, a=home, b=away)["p_home"][0]


def simulate_series(teams, a, b, n=10_000, edge=HOME_EDGE, seed=1):
    """Play a best-of-7 between a and b, n times."""
    np.random.seed(seed)
    return simulation.simulate_series(query(teams, "team_table"), a, b, n, edge)


def simulate_playoffs(teams, n=5_000, edge=HOME_EDGE, seed=1):
    """Play the play-in and all four playoff rounds, n times."""
    np.random.seed(seed)
    return simulation.simulate_playoffs(query(teams, "team_table"), n, edge)
