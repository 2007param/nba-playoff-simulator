"""The Monte Carlo simulation, written with numpy and tables like in DSC 10."""
import babypandas as bpd
import numpy as np
from scipy.stats import norm


def normal_cdf(z):
    """Area under the standard normal curve to the left of z."""
    return norm.cdf(z)


def win_chance(rating_a, rating_b, edge):
    """Chance team a wins one game. Use a negative edge if team a is on the road."""
    return normal_cdf((rating_a - rating_b + edge) / 13)


def all_chances(ratings, edge):
    """Two tables of odds for every matchup, so we only work them out once.

    at_home[a, b] is the chance team a beats team b at a's arena,
    on_road[a, b] is the chance team a beats team b at b's arena.
    """
    gaps = ratings.reshape(-1, 1) - ratings
    return win_chance(gaps, 0, edge), win_chance(gaps, 0, -edge)


def series_games(high_at_home, high_on_road):
    """Simulate 7 games. True means the better team (high) won that game."""
    home = np.random.choice([True, False], 4, p=[high_at_home, 1 - high_at_home])
    road = np.random.choice([True, False], 3, p=[high_on_road, 1 - high_on_road])
    # In a best of 7 the better team is home in games 1, 2, 5 and 7 (2-2-1-1-1)
    return np.array([home[0], home[1], road[0], road[1], home[2], road[2], home[3]])


# Teams are numbered by their row in the standings table (0 = best record),
# so the smaller number always gets home court.

def play_series(at_home, on_road, team_a, team_b):
    """Winner of one best of 7. Playing all 7 gives the same winner as stopping at 4."""
    high = min(team_a, team_b)
    low = max(team_a, team_b)
    games = series_games(at_home[high, low], on_road[high, low])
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
    at_home, on_road = all_chances(ratings, edge)

    winners = np.array([])
    lengths = np.array([])
    for i in np.arange(n):
        games = series_games(at_home[high, low], on_road[high, low])
        if np.count_nonzero(games) >= 4:
            winners = np.append(winners, names[high])
        else:
            winners = np.append(winners, names[low])
        lengths = np.append(lengths, series_length(games))

    results = bpd.DataFrame().assign(winner=winners, games=lengths.astype(int),
                                     chance=np.ones(n))
    counts = results.groupby(["games", "winner"]).count().reset_index()
    counts = counts.assign(chance=counts.get("chance") / n)
    # Streamlit works with regular pandas tables, so convert at the end.
    return counts.get(["winner", "games", "chance"]).to_df()


def play_game(home, away, chance):
    """Draw one winner. The two probabilities add to 1."""
    return np.random.choice([home, away], p=[chance, 1 - chance])


def play_in(at_home, home, away):
    """One play-in game. Gives back (winner, loser)."""
    winner = play_game(home, away, at_home[home, away])
    if winner == home:
        return home, away
    return away, home


def play_conference(at_home, on_road, seeds):
    """Play-in plus three rounds for one conference. seeds[0] is the 1 seed.

    Gives back (the 8 playoff teams, the conference champion).
    """
    seventh, loser = play_in(at_home, seeds[6], seeds[7])
    ninth_tenth_winner, _ = play_in(at_home, seeds[8], seeds[9])
    eighth, _ = play_in(at_home, loser, ninth_tenth_winner)
    field = [seeds[0], seeds[1], seeds[2], seeds[3], seeds[4], seeds[5], seventh, eighth]

    # first round: 1 vs 8, 4 vs 5, 3 vs 6, 2 vs 7
    one_eight = play_series(at_home, on_road, field[0], field[7])
    four_five = play_series(at_home, on_road, field[3], field[4])
    three_six = play_series(at_home, on_road, field[2], field[5])
    two_seven = play_series(at_home, on_road, field[1], field[6])

    # second round and conference finals
    top_half = play_series(at_home, on_road, one_eight, four_five)
    bottom_half = play_series(at_home, on_road, three_six, two_seven)
    champion = play_series(at_home, on_road, top_half, bottom_half)
    return field, champion


def simulate_playoffs(standings, n, edge):
    """Play the whole postseason n times and count how often each team gets there."""
    if not isinstance(standings, bpd.DataFrame):
        standings = bpd.DataFrame(data=standings)
    ratings = np.array(standings.get("rating"))
    conference = np.array(standings.get("conference"))
    east = np.where(conference == "Eastern")[0]
    west = np.where(conference == "Western")[0]
    at_home, on_road = all_chances(ratings, edge)

    playoff_teams = np.array([], dtype=int)
    conference_champions = np.array([], dtype=int)
    champions = np.array([], dtype=int)
    for i in np.arange(n):
        east_field, east_champion = play_conference(at_home, on_road, east)
        west_field, west_champion = play_conference(at_home, on_road, west)
        champion = play_series(at_home, on_road, east_champion, west_champion)

        playoff_teams = np.append(playoff_teams, east_field + west_field)
        conference_champions = np.append(conference_champions, [east_champion, west_champion])
        champions = np.append(champions, champion)

    playoff_odds = np.array([])
    conference_odds = np.array([])
    title_odds = np.array([])
    for team in np.arange(len(ratings)):
        playoff_odds = np.append(playoff_odds, np.count_nonzero(playoff_teams == team) / n)
        conference_odds = np.append(conference_odds,
                                    np.count_nonzero(conference_champions == team) / n)
        title_odds = np.append(title_odds, np.count_nonzero(champions == team) / n)

    table = standings.assign(rating=np.round(ratings, 2), playoffs=playoff_odds,
                             win_conference=conference_odds, title=title_odds)
    table = table.sort_values(by=["title", "win_conference", "rating"], ascending=False)
    columns = ["team", "conference", "seed", "wins", "losses", "rating",
               "playoffs", "win_conference", "title"]
    # Streamlit works with regular pandas tables, so convert at the end.
    return table.get(columns).to_df()
