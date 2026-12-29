"""SQLite layer: load team stats into a database and run the queries in queries.sql."""
import random
import re
import sqlite3
import time
from math import erf, sqrt
from pathlib import Path

HOME_EDGE = 2.5  # points the home team gets
COLUMNS = ["team", "conference", "wins", "losses", "points_for", "points_against"]


def load_queries():
    text = Path(__file__).with_name("queries.sql").read_text(encoding="utf-8")
    parts = re.split(r"^-- name: (\w+)\n", text, flags=re.M)
    return dict(zip(parts[1::2], (p.strip() for p in parts[2::2])))


SQL = load_queries()


def statements(name):
    """Split a named block into single statements."""
    buffer = ""
    for line in SQL[name].splitlines(keepends=True):
        buffer += line
        if sqlite3.complete_statement(buffer):
            yield buffer.strip()
            buffer = ""
    if any(l.strip() and not l.lstrip().startswith("--") for l in buffer.splitlines()):
        yield buffer.strip()


def run(conn, name, **params):
    for statement in statements(name):
        conn.execute(statement, params)


def query(conn, name, **params):
    """Run a single SELECT and return a list of dicts."""
    return [dict(row) for row in conn.execute(SQL[name], params)]


def connect(rows, edge=HOME_EDGE, seed=None):
    """New in-memory database holding the teams table, views and win probabilities."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    rng = random.Random(seed)
    conn.create_function("rnd", 0, rng.random)
    conn.create_function("norm_cdf", 1, lambda z: 0.5 * (1 + erf(z / sqrt(2))),
                         deterministic=True)
    run(conn, "schema")
    conn.executemany(
        f"INSERT INTO teams ({', '.join(COLUMNS)}) VALUES ({', '.join('?' * len(COLUMNS))})",
        [[row[c] for c in COLUMNS] for row in rows],
    )
    run(conn, "views")
    run(conn, "win_prob", edge=edge)
    return conn


def team_table(rows):
    conn = connect(rows)
    try:
        return query(conn, "team_table")
    finally:
        conn.close()


def conference_summary(rows):
    conn = connect(rows)
    try:
        return query(conn, "conference_summary")
    finally:
        conn.close()


def single_game(rows, a, b, edge=HOME_EDGE):
    """(chance a wins at home, chance a wins away)."""
    conn = connect(rows, edge)
    try:
        row = query(conn, "single_game", a=a, b=b)[0]
        return row["p_home"], row["p_away"]
    finally:
        conn.close()


def simulate_series(rows, a, b, n=10_000, edge=HOME_EDGE, seed=1):
    """Best-of-7 between a and b, n times. The better record gets home court."""
    conn = connect(rows, edge, seed)
    try:
        run(conn, "setup", n=n)
        conn.execute("CREATE TABLE standings_t AS SELECT * FROM standings")
        ids = dict(conn.execute("SELECT team, team_id FROM teams"))
        run(conn, "series_setup", a=ids[a], b=ids[b])
        run(conn, "play_round", round=1)
        return query(conn, "series_summary", n=n)
    finally:
        conn.close()


def simulate_playoffs(rows, n=5_000, edge=HOME_EDGE, seed=1):
    """Play-in plus four rounds, n times."""
    conn = connect(rows, edge, seed)
    try:
        run(conn, "setup", n=n)
        run(conn, "playin")
        for round_number in (1, 2, 3, 4):
            if round_number > 1:
                run(conn, "next_round", previous=round_number - 1)
            run(conn, "play_round", round=round_number)
        return query(conn, "title_odds", n=n)
    finally:
        conn.close()


def run_user_query(rows, sql, limit=200, seconds=2.0):
    """Run one read-only query typed by a visitor. Writes and PRAGMAs are refused."""
    conn = connect(rows)
    allowed = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION,
               getattr(sqlite3, "SQLITE_RECURSIVE", 33)}
    deadline = time.monotonic() + seconds
    try:
        conn.set_authorizer(lambda action, *_: sqlite3.SQLITE_OK if action in allowed
                            else sqlite3.SQLITE_DENY)
        conn.set_progress_handler(lambda: time.monotonic() > deadline, 1000)
        if hasattr(conn, "setlimit"):
            conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 100_000)
        cursor = conn.execute(sql)
        if cursor.description is None:
            raise sqlite3.Error("Only SELECT queries are allowed.")
        names = [d[0] for d in cursor.description]
        return names, [list(row) for row in cursor.fetchmany(limit)]
    finally:
        conn.close()
