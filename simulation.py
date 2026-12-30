"""The Monte Carlo simulation, written with numpy and tables like in DSC 10."""
from math import erf, sqrt

import numpy as np


def normal_cdf(z):
    """Area under the standard normal curve to the left of z."""
    return 0.5 * (1 + erf(z / sqrt(2)))


def win_chance(rating_a, rating_b, edge):
    """Chance team a wins one game. edge is team a's home-field points (0 if neutral)."""
    return normal_cdf((rating_a - rating_b + edge) / 13.5)


def play_game(ratings, home, away, edge):
    """Play one game and give back the winner."""
    if np.random.random() < win_chance(ratings[home], ratings[away], edge):
        return home
    return away


def play_conference(ratings, seeds, edge, log):
    """Three rounds for one conference. seeds[0] is the 1 seed.

    Numbers 0 to 6 below are places in the seeding, so a smaller number
    is a better seed and plays at home. Every game is written down in log.
    """
    def game(round_name, high, low):
        log.append((round_name, seeds[high], seeds[low]))
        winner = play_game(ratings, seeds[high], seeds[low], edge)
        if winner == seeds[high]:
            return high
        return low

    # wild card round: the 1 seed rests, 2 vs 7, 3 vs 6, 4 vs 5
    left = sorted([game("Wild card", 1, 6), game("Wild card", 2, 5), game("Wild card", 3, 4)])

    # divisional round: the 1 seed plays the worst seed left
    first = game("Divisional", 0, left[2])
    second = game("Divisional", left[0], left[1])

    # conference championship
    champion = game("Conference title", min(first, second), max(first, second))
    return seeds[champion]


def simulate_playoffs(standings, n, edge, log=None):
    """Play the whole postseason n times and count how often each team wins.

    Give log an empty list to get back every simulated game (for the bracket page).
    """
    if log is None:
        log = []
    ratings = np.array(standings.get("rating"))
    conference = np.array(standings.get("conference"))
    seed = np.array(standings.get("seed"))
    # the table is sorted by seed, so these are the 7 playoff teams in order
    afc = np.where((conference == "American") & (seed <= 7))[0]
    nfc = np.where((conference == "National") & (seed <= 7))[0]

    conference_wins = np.zeros(len(ratings))
    titles = np.zeros(len(ratings))

    for i in np.arange(n):
        afc_champion = play_conference(ratings, afc, edge, log)
        nfc_champion = play_conference(ratings, nfc, edge, log)
        # the Super Bowl is on a neutral field, so no home edge
        log.append(("Super Bowl", afc_champion, nfc_champion))
        champion = play_game(ratings, afc_champion, nfc_champion, 0)

        conference_wins[afc_champion] = conference_wins[afc_champion] + 1
        conference_wins[nfc_champion] = conference_wins[nfc_champion] + 1
        titles[champion] = titles[champion] + 1

    table = standings.assign(
        rating=np.round(ratings, 2),
        win_conference=conference_wins / n,
        super_bowl=titles / n,
    )
    table = table[table.get("seed") <= 7]
    table = table.sort_values(by=["super_bowl", "win_conference", "rating"], ascending=False)
    return table.get(["team", "conference", "seed", "wins", "losses", "ties", "rating",
                      "win_conference", "super_bowl"])
