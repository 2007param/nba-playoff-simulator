"""Put the team stats into a SQLite database and run the queries in queries.sql."""
import random
import sqlite3
import time
from math import erf, sqrt
from pathlib import Path

HOME_EDGE = 2.5  # points the home team gets
COLUMNS = ["team", "conference", "wins", "losses", "points_for", "points_against"]


def load_queries():
    """Make a dictionary of {name: SQL} from queries.sql."""
    text = Path(__file__).with_name("queries.sql").read_text(encoding="utf-8")
    queries = {}
    name = None
    for line in text.splitlines():
        if line.startswith("-- name: "):
            name = line.replace("-- name: ", "").strip()
            queries[name] = ""
        elif name is not None:
            queries[name] = queries[name] + line + "\n"
    return queries


SQL = load_queries()


def norm_cdf(z):
    return 0.5 * (1 + erf(z / sqrt(2)))


def run(conn, name, **values):
    """Run every statement in one block of queries.sql."""
    code = ""
    for line in SQL[name].splitlines():
        if not line.strip().startswith("--"):
            code = code + line + "\n"
    for statement in code.split(";"):
        if statement.strip() != "":
            conn.execute(statement, values)


def query(conn, name, **values):
    """Run one SELECT and give back a list of rows (as dictionaries)."""
    rows = []
    for row in conn.execute(SQL[name], values):
        rows.append(dict(row))
    return rows


def connect(teams, edge=HOME_EDGE, seed=None):
    """Make a new database with the teams, standings and win chances."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.create_function("rnd", 0, random.Random(seed).random)
    conn.create_function("norm_cdf", 1, norm_cdf)
    run(conn, "schema")
    for team in teams:
        values = [team[column] for column in COLUMNS]
        conn.execute("INSERT INTO teams (team, conference, wins, losses, points_for, points_against) "
                     "VALUES (?, ?, ?, ?, ?, ?)", values)
    run(conn, "ratings")
    run(conn, "standings")
    run(conn, "win_prob", edge=edge)
    return conn


def add_sims(conn, n):
    run(conn, "setup")
    for i in range(n):
        conn.execute("INSERT INTO sims VALUES (?)", [i])


def team_id(conn, name):
    return conn.execute("SELECT team_id FROM teams WHERE team = ?", [name]).fetchone()[0]


def team_table(teams):
    return query(connect(teams), "team_table")


def conference_summary(teams):
    return query(connect(teams), "conference_summary")


def single_game(teams, a, b, edge=HOME_EDGE):
    """(chance a wins at home, chance a wins on the road)."""
    row = query(connect(teams, edge), "single_game", a=a, b=b)[0]
    return row["p_home"], row["p_away"]


def simulate_series(teams, a, b, n=10_000, edge=HOME_EDGE, seed=1):
    """Play a best-of-7 between a and b, n times."""
    conn = connect(teams, edge, seed)
    add_sims(conn, n)
    run(conn, "series_setup", a=team_id(conn, a), b=team_id(conn, b))
    run(conn, "play_round", round=1)
    run(conn, "series_length")
    return query(conn, "series_summary", n=n)


def simulate_playoffs(teams, n=5_000, edge=HOME_EDGE, seed=1):
    """Play the play-in and all four playoff rounds, n times."""
    conn = connect(teams, edge, seed)
    add_sims(conn, n)
    run(conn, "playin_7v8")
    run(conn, "playin_9v10")
    run(conn, "playin_8th_seed")
    run(conn, "playoff_field")
    run(conn, "first_round")
    for round_number in [1, 2, 3, 4]:
        if round_number > 1:
            run(conn, "next_round", previous=round_number - 1)
        run(conn, "play_round", round=round_number)
        run(conn, "drop_games")
    run(conn, "count_results")
    return query(conn, "title_odds", n=n)


# The SQL box lets visitors type anything, so it is only allowed to read.
READ_ONLY = [sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, 33]  # 33 = recursive


def only_reading(action, *details):
    if action in READ_ONLY:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def run_user_query(teams, sql, limit=200, seconds=2.0):
    """Run one read-only query typed by a visitor. Gives back (column names, rows)."""
    conn = connect(teams)
    stop_time = time.monotonic() + seconds

    def too_slow():
        return time.monotonic() > stop_time

    conn.set_authorizer(only_reading)
    conn.set_progress_handler(too_slow, 1000)
    if hasattr(conn, "setlimit"):
        conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 100_000)
    cursor = conn.execute(sql)
    if cursor.description is None:
        raise sqlite3.Error("Only SELECT queries are allowed.")
    names = [column[0] for column in cursor.description]
    rows = [list(row) for row in cursor.fetchmany(limit)]
    return names, rows
