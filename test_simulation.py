import pandas as pd

from simulation import game_prob, simulate_playoffs, simulate_series


def test_even_teams_are_a_coin_flip():
    assert game_prob(3, 3) == 0.5


def test_series_lengths_and_favorite():
    result = simulate_series(8, -8, n=2000, seed=0)
    assert result["games"].between(4, 7).all()
    assert (result["winner"] == 0).mean() > 0.9


def test_playoff_odds_add_up():
    result = simulate_playoffs(pd.read_csv("team_stats.csv"), n=2000, seed=0)
    assert abs(result["title"].sum() - 1) < 1e-9
    assert abs(result["playoffs"].sum() - 16) < 1e-9
    assert (result["title"] <= result["conf_finals_win"]).all()
    assert (result["conf_finals_win"] <= result["playoffs"]).all()
