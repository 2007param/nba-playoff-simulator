import sqlite3

import pytest

import db
from data import BACKUP, parse_csv

TEAMS = parse_csv(BACKUP.read_text(encoding="utf-8"))


def test_game_probability_is_symmetric():
    home, away = db.single_game(TEAMS, "Boston Celtics", "Miami Heat", edge=0)
    assert home == away > 0.5


def test_series_lengths_and_favorite():
    result = db.simulate_series(TEAMS, "San Antonio Spurs", "Sacramento Kings", n=2000)
    assert {r["games"] for r in result} <= {4, 5, 6, 7}
    assert abs(sum(r["chance"] for r in result) - 1) < 1e-9
    assert sum(r["chance"] for r in result if r["winner"] == "San Antonio Spurs") > 0.9


def test_playoff_odds_add_up():
    result = db.simulate_playoffs(TEAMS, n=2000)
    assert abs(sum(r["title"] for r in result) - 1) < 1e-9
    assert abs(sum(r["playoffs"] for r in result) - 16) < 1e-9
    assert all(r["title"] <= r["win_conference"] <= r["playoffs"] for r in result)


def test_same_seed_same_answer():
    assert db.simulate_playoffs(TEAMS, n=500) == db.simulate_playoffs(TEAMS, n=500)


@pytest.mark.parametrize("sql", ["DELETE FROM teams", "DROP TABLE teams",
                                 "PRAGMA table_info(teams)", "ATTACH 'x.db' AS x"])
def test_workspace_is_read_only(sql):
    with pytest.raises(sqlite3.Error):
        db.run_user_query(TEAMS, sql)


def test_workspace_select_works():
    names, rows = db.run_user_query(TEAMS, "SELECT COUNT(*) AS n FROM teams")
    assert names == ["n"] and rows == [[30]]


@pytest.mark.parametrize("name", [n for n in db.SQL if n.startswith("lesson")])
def test_lesson_queries_return_rows(name):
    assert db.lesson_result(TEAMS, name)
