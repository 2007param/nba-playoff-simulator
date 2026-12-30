"""NFL Playoff Simulator: SQL (queries.sql) for the data, numpy (simulation.py) for the games."""
import sqlite3
from pathlib import Path

from contextlib import closing

import pandas as pd
import streamlit as st

import db
from data import load_data
from history import weekly_odds
from simulation import win_chance
from vegas import futures, game_lines

COLORS = {"Super Bowl Odds": "#FFC0CB", "Bracket Paths": "#E0FFFF", "Odds by Week": "#E3F6D8",
          "What-If Picks": "#EADCF8", "Vs Vegas": "#FFF6C2", "Single Game": "#FFE4AD",
          "Team Stats": "#E9E9E9", "SQL Queries": "#FAD7A0"}


@st.cache_data(ttl=3600)
def current_data():
    return load_data()


@st.cache_data
def playoffs(teams, games, edge, injured, points):
    return db.simulate_playoffs(teams, games, edge=edge, injured=injured, points=points)


@st.cache_data
def paths(teams, games, edge, injured, points):
    return db.playoff_paths(teams, games, edge=edge, injured=injured, points=points)


@st.cache_data
def history(teams, games, edge):
    return weekly_odds(teams, games, edge=edge)


def pick_two(teams, first, second):
    """Two dropdowns side by side. The second one leaves out the first pick."""
    names = sorted(teams["team"])
    left, right = st.columns(2)
    a = left.selectbox(first, names, index=names.index("Buffalo Bills"))
    others = [name for name in names if name != a]
    b = right.selectbox(second, others, index=others.index("San Francisco 49ers") if "San Francisco 49ers" in others else 0)
    return left, right, a, b


def super_bowl_page(teams, games, edge, injured, points):
    st.write("Seeds come from today's standings. 5,000 simulations using the DSC 10 approach: sample winners, then count them.")
    result = playoffs(teams, games, edge, injured, points)
    st.bar_chart(result.head(10), x="team", y="super_bowl", horizontal=True, sort="-super_bowl",
                 x_label="", y_label="Chance of winning the Super Bowl", color="#176A54")
    percent = {name: st.column_config.NumberColumn(format="percent")
               for name in ("win_conference", "super_bowl")}
    st.dataframe(result, hide_index=True, column_config=percent)


def single_game_page(teams, games, edge, injured, points):
    left, right, home, away = pick_two(teams, "Home team", "Away team")
    neutral = st.checkbox("Neutral field (like the Super Bowl)")
    weather = st.slider("Bad weather what-if: cut the rating gap by (%)", 0, 50, 0, 5)
    st.caption("A manual setting, not weather data. The size of the effect is my assumption: "
               "wind or snow is treated as pushing the game toward a coin flip. It only changes this page.")
    chance = db.single_game(teams, games, home, away, edge, neutral, injured, points, weather / 100)
    left.metric(f"{home} chance to win", f"{chance:.1%}")
    right.metric(f"{away} chance to win", f"{1 - chance:.1%}")


def bracket_page(teams, games, edge, injured, points):
    st.write("Pick a playoff team to follow its path. 5,000 simulations.")
    result = playoffs(teams, games, edge, injured, points)
    log = paths(teams, games, edge, injured, points)
    team = st.selectbox("Team", list(result["team"]))
    mine = log[log["team"] == team]
    row = result[result["team"] == team].iloc[0]

    boxes = []
    for round_name in ["Wild card", "Divisional", "Conference title", "Super Bowl"]:
        played = mine[mine["round"] == round_name]
        if round_name == "Wild card" and row["seed"] == 1:
            text = "Wild card\\nfirst-round bye"
        elif len(played) == 0:
            text = f"{round_name}\\nnever got here"
        else:
            likely = played["opponent"].value_counts()
            text = (f"{round_name}\\ngets here {len(played) / 5000:.0%}"
                    f"\\nmost likely vs {likely.index[0]}"
                    f"\\n({likely.iloc[0] / len(played):.0%} of those times)")
        boxes.append(text)
    boxes.append(f"Champion\\n{row['super_bowl']:.1%}")

    arrows = " -> ".join(f'"{box}"' for box in boxes)
    st.graphviz_chart(f'digraph {{ rankdir=TB; node [shape=box, style=filled, fillcolor=white]; {arrows} }}')


def week_page(teams, games, edge, injured, points):
    st.write("Super Bowl odds after each week, using only the games played by then. "
             "Seeds for past weeks are estimated from the records, so the last point "
             "can differ a little from the Super Bowl Odds page. The injury what-if is not applied here.")
    table = history(teams, games, edge)
    latest = table.iloc[-1].sort_values(ascending=False)
    chosen = st.multiselect("Teams", sorted(table.columns), default=list(latest.head(4).index))
    if chosen:
        st.line_chart(table[chosen], x_label="After week", y_label="Chance of winning the Super Bowl")


def pick(table, edge, high, low, neutral=False):
    """One radio button for one game. high is at home unless the field is neutral.

    Gives back (the picked team, the model's chance of that pick).
    """
    rating = dict(zip(table["team"], table["rating"]))
    p = win_chance(rating[high], rating[low], 0 if neutral else edge)
    chance = {high: p, low: 1 - p}
    winner = st.radio(f"{low} at {high}" if not neutral else f"{high} vs {low}", [high, low],
                      index=0 if p >= 0.5 else 1,  # start on the model's favorite
                      format_func=lambda team: f"{team} ({chance[team]:.0%})", horizontal=True)
    return winner, chance[winner]


def picks_page(teams, games, edge, injured, points):
    st.write("Pick every playoff winner. The percent is the model's chance for that team.")
    table = db.query(teams, games, "team_table", edge, injured=injured, points=points)
    champions = []
    total = 1.0
    for conference in ["American", "National"]:
        st.subheader(conference)
        seeds = list(table[table["conference"] == conference]["team"])[:7]
        st.caption(f"{seeds[0]} has the first-round bye.")

        def game(high, low):
            """high and low are places in the seeding (0 = the 1 seed)."""
            nonlocal total
            winner, chance = pick(table, edge, seeds[high], seeds[low])
            total = total * chance
            return seeds.index(winner)

        st.markdown("**Wild card**")
        left = sorted([game(1, 6), game(2, 5), game(3, 4)])
        st.markdown("**Divisional**")
        first = game(0, left[2])
        second = game(left[0], left[1])
        st.markdown("**Conference title**")
        champions.append(seeds[game(min(first, second), max(first, second))])

    st.subheader("Super Bowl")
    champion, chance = pick(table, edge, champions[0], champions[1], neutral=True)
    total = total * chance
    st.success(f"Your champion: {champion}")
    st.write(f"Chance that all 13 of your picks happen: {total:.3%} (about 1 in {1 / total:,.0f}).")


def vegas_page(teams, games, edge, injured, points):
    st.write("DraftKings lines saved Dec 29, 2026. Lines move, and they know about injuries and "
             "weather that this model does not. On the 2025 test, Vegas did better than the model.")
    st.subheader("Week 17 point spreads")
    table = db.query(teams, games, "team_table", edge, injured=injured, points=points)
    st.dataframe(game_lines(table, edge), hide_index=True,
                 column_config={"model_home_win": st.column_config.NumberColumn(format="percent")})
    st.caption("Positive means the home team is favored by that many points. Source: ESPN scoreboard feed.")
    st.subheader("Super Bowl chance")
    result = playoffs(teams, games, edge, injured, points)
    percent = {name: st.column_config.NumberColumn(format="percent") for name in ("model", "vegas")}
    st.dataframe(futures(result), hide_index=True, column_config=percent)
    st.caption("Source: DraftKings odds as listed by CBS Sports, Dec 29, 2026.")


def team_stats_page(teams, games, edge, injured, points):
    st.dataframe(db.query(teams, games, "team_table", edge, injured=injured, points=points), hide_index=True,
                 column_config={"win_pct": st.column_config.NumberColumn(format="%.3f"),
                                "schedule": st.column_config.NumberColumn(format="%.2f"),
                                "rating": st.column_config.NumberColumn(format="%.2f")})
    st.caption("Source: ESPN standings and scores. schedule = average opponent rating, higher is harder.")


@st.cache_data
def mini_bracket():
    """Run data.sql, then bracket.sql one statement at a time. Keep each result table."""
    folder = Path(__file__).parent
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.executescript((folder / "data.sql").read_text(encoding="utf-8"))
        steps, shown, statement = [], "", ""
        for line in (folder / "bracket.sql").read_text(encoding="utf-8").splitlines(keepends=True):
            statement += line
            if sqlite3.complete_statement(statement):
                cursor = conn.execute(statement)
                shown += statement
                statement = ""
                if cursor.description:  # only SELECTs give back rows
                    names = [column[0] for column in cursor.description]
                    steps.append((shown.strip(), pd.DataFrame(cursor.fetchall(), columns=names)))
                    shown = ""
    return steps


def queries_page(teams, games, edge, injured, points):
    st.write("A mini Monte Carlo written in SQL: Bills vs Broncos, 49ers vs Bears, and the winners meet. "
             "It uses results saved through week 16, so the sidebar settings do not change it. "
             "It is a simpler model than the Super Bowl Odds page, so its numbers are different.")
    for sql, table in mini_bracket():
        st.code(sql, language="sql")
        st.dataframe(table, hide_index=True)


PAGES = {"Super Bowl Odds": super_bowl_page, "Bracket Paths": bracket_page, "Odds by Week": week_page, "Single Game": single_game_page,
         "What-If Picks": picks_page, "Vs Vegas": vegas_page,
         "Team Stats": team_stats_page, "SQL Queries": queries_page}

st.set_page_config(page_title="NFL Playoff Simulator", page_icon="🏈", layout="wide")
st.sidebar.title("NFL Playoff Simulator 🏈")
page = st.sidebar.radio("Page", list(PAGES))
edge = st.sidebar.slider("Home-field edge (points)", 0.0, 6.0, db.HOME_EDGE, 0.5)
st.markdown(f"<style>.stApp, [data-testid='stHeader'] {{ background-color: {COLORS[page]}; }}</style>",
            unsafe_allow_html=True)

teams, games, live = current_data()
if not live:
    st.warning("Live stats could not be loaded, so this uses a snapshot saved on Dec 29, 2026.")
injured = st.sidebar.selectbox("Injured QB (what-if)", ["Nobody"] + sorted(teams["team"]))
points = 0.0
if injured == "Nobody":
    injured = None
else:
    points = st.sidebar.slider("Points to take off", 0.0, 10.0, 4.0, 0.5)
    st.sidebar.caption("Your guess, not a measured value.")
st.title(page)
PAGES[page](teams, games, edge, injured, points)
st.caption("A student project by Param Patel. Simulated odds are not betting advice.")
