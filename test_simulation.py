import pandas as pd
import pytest

import db
from data import BACKUP

TEAMS = pd.read_csv(BACKUP)


def test_game_probability_is_symmetric():
    home = db.single_game(TEAMS, "Boston Celtics", "Miami Heat", edge=0)
    away = 1 - db.single_game(TEAMS, "Miami Heat", "Boston Celtics", edge=0)
    assert home == pytest.approx(away)
    assert home > 0.5


def test_series_lengths_and_favorite():
    result = db.simulate_series(TEAMS, "San Antonio Spurs", "Sacramento Kings", n=2000)
    assert set(result["games"]) <= {4, 5, 6, 7}
    assert result["chance"].sum() == pytest.approx(1)
    assert result.loc[result["winner"] == "San Antonio Spurs", "chance"].sum() > 0.9


def test_playoff_odds_add_up():
    result = db.simulate_playoffs(TEAMS, n=2000)
    assert result["title"].sum() == pytest.approx(1)
    assert result["playoffs"].sum() == pytest.approx(16)
    assert (result["title"] <= result["playoffs"]).all()


def test_same_seed_same_answer():
    assert db.simulate_playoffs(TEAMS, n=500).equals(db.simulate_playoffs(TEAMS, n=500))


@pytest.mark.parametrize("name", [n for n in db.SQL if n.startswith("lesson")])
def test_lesson_queries_return_rows(name):
    assert len(db.query(TEAMS, name)) > 0
