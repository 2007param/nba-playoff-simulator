"""The Monte Carlo simulation, written with numpy and tables like in DSC 10."""
from math import erf, sqrt

import numpy as np
import pandas as pd

# In a best of 7 the better team is home in games 1, 2, 5 and 7 (2-2-1-1-1)
HIGH_AT_HOME = np.array([True, True, False, False, True, False, True])


def normal_cdf(z):
    """Area under the standard normal curve to the left of z."""
    return 0.5 * (1 + erf(z / sqrt(2)))


def win_chance(rating_a, rating_b, edge):
    """Chance team a wins one game. Use a negative edge if team a is on the road."""
    return normal_cdf((rating_a - rating_b + edge) / 13)


def series_games(ratings, high, low, edge):
    """Simulate 7 games. True means the better team (high) won that game."""
    p_home = win_chance(ratings[high], ratings[low], edge)
    p_away = win_chance(ratings[high], ratings[low], -edge)
    chances = np.where(HIGH_AT_HOME, p_home, p_away)
    return np.random.random(7) < chances


# Teams are numbered by their row in the standings table (0 = best record),
# so the smaller number always gets home court.

def play_series(ratings, team_a, team_b, edge):
    """Winner of one best of 7. Playing all 7 gives the same winner as stopping at 4."""
    high = min(team_a, team_b)
    low = max(team_a, team_b)
    games = series_games(ratings, high, low, edge)
    if np.count_nonzero(games) >= 4:
        return high
    return low


def series_length(games):
    """How many games it took for one team to get 4 wins."""
    high_wins = 0
    low_wins = 0
    for i in np.arange(7):
        if games[i]:
            high_wins = high_wins + 1
        else:
            low_wins = low_wins + 1
        if high_wins == 4 or low_wins == 4:
            return i + 1


def simulate_series(standings, team_a, team_b, n, edge):
    """Play team_a against team_b n times. Gives the chance of each (winner, length)."""
    ratings = np.array(standings.get("rating"))
    names = np.array(standings.get("team"))
    high = min(np.where(names == team_a)[0][0], np.where(names == team_b)[0][0])
    low = max(np.where(names == team_a)[0][0], np.where(names == team_b)[0][0])

    winners = np.array([])
    lengths = np.array([])
    for i in np.arange(n):
        games = series_games(ratings, high, low, edge)
        if np.count_nonzero(games) >= 4:
            winners = np.append(winners, names[high])
        else:
            winners = np.append(winners, names[low])
        lengths = np.append(lengths, series_length(games))

    results = pd.DataFrame().assign(winner=winners, games=lengths.astype(int), chance=1)
    counts = results.groupby(["games", "winner"]).count().reset_index()
    return counts.assign(chance=counts.get("chance") / n).get(["winner", "games", "chance"])


def play_game(ratings, home, away, edge):
    """One play-in game. Gives back (winner, loser)."""
    if np.random.random() < win_chance(ratings[home], ratings[away], edge):
        return home, away
    return away, home


def play_conference(ratings, seeds, edge):
    """Play-in plus three rounds for one conference. seeds[0] is the 1 seed.

    Gives back (the 8 playoff teams, the conference champion).
    """
    seventh, loser = play_game(ratings, seeds[6], seeds[7], edge)
    ninth_tenth_winner, _ = play_game(ratings, seeds[8], seeds[9], edge)
    eighth, _ = play_game(ratings, loser, ninth_tenth_winner, edge)
    field = [seeds[0], seeds[1], seeds[2], seeds[3], seeds[4], seeds[5], seventh, eighth]

    # first round: 1 vs 8, 4 vs 5, 3 vs 6, 2 vs 7
    one_eight = play_series(ratings, field[0], field[7], edge)
    four_five = play_series(ratings, field[3], field[4], edge)
    three_six = play_series(ratings, field[2], field[5], edge)
    two_seven = play_series(ratings, field[1], field[6], edge)

    # second round and conference finals
    top_half = play_series(ratings, one_eight, four_five, edge)
    bottom_half = play_series(ratings, three_six, two_seven, edge)
    champion = play_series(ratings, top_half, bottom_half, edge)
    return field, champion


def simulate_playoffs(standings, n, edge):
    """Play the whole postseason n times and count how often each team gets there."""
    ratings = np.array(standings.get("rating"))
    conference = np.array(standings.get("conference"))
    east = np.where(conference == "Eastern")[0]
    west = np.where(conference == "Western")[0]

    teams = len(ratings)
    playoffs = np.zeros(teams)
    conference_wins = np.zeros(teams)
    titles = np.zeros(teams)

    for i in np.arange(n):
        east_field, east_champion = play_conference(ratings, east, edge)
        west_field, west_champion = play_conference(ratings, west, edge)
        champion = play_series(ratings, east_champion, west_champion, edge)

        for team in east_field + west_field:
            playoffs[team] = playoffs[team] + 1
        conference_wins[east_champion] = conference_wins[east_champion] + 1
        conference_wins[west_champion] = conference_wins[west_champion] + 1
        titles[champion] = titles[champion] + 1

    table = standings.assign(
        rating=np.round(ratings, 2),
        playoffs=playoffs / n,
        win_conference=conference_wins / n,
        title=titles / n,
    )
    table = table.sort_values(by=["title", "win_conference", "rating"], ascending=False)
    return table.get(["team", "conference", "seed", "wins", "losses", "rating",
                      "playoffs", "win_conference", "title"])
