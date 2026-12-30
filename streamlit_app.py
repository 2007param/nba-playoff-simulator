"""NBA Playoff Simulator: SQL (queries.sql) for the data, numpy (simulation.py) for the games."""
import streamlit as st

import db
from data import load_teams

COLORS = {"Title Odds": "#FFC0CB", "Series Matchup": "#E0FFFF", "Single Game": "#FFE4AD",
          "Team Stats": "#E9E9E9", "SQL Queries": "#FAD7A0"}


@st.cache_data(ttl=3600)
def current_teams():
    return load_teams()


@st.cache_data
def playoffs(teams, edge):
    return db.simulate_playoffs(teams, edge=edge)


@st.cache_data
def series(teams, a, b, edge):
    return db.simulate_series(teams, a, b, edge=edge)


def pick_two(teams, first, second):
    """Two dropdowns side by side. The second one leaves out the first pick."""
    names = sorted(teams["team"])
    left, right = st.columns(2)
    a = left.selectbox(first, names, index=names.index("Boston Celtics"))
    others = [name for name in names if name != a]
    b = right.selectbox(second, others, index=others.index("Oklahoma City Thunder") if a != "Oklahoma City Thunder" else 0)
    return left, right, a, b


def title_odds_page(teams, edge):
    st.write("Seeds come from today's standings. Includes the play-in. 5,000 simulations.")
    result = playoffs(teams, edge)
    st.bar_chart(result.head(10), x="team", y="title", horizontal=True, sort="-title",
                 x_label="", y_label="Chance of winning the title", color="#176A54")
    percent = {name: st.column_config.NumberColumn(format="percent")
               for name in ("playoffs", "win_conference", "title")}
    st.dataframe(result, hide_index=True, column_config=percent)


def series_page(teams, edge):
    st.write("Best of 7. The team with the better record hosts Game 1. 10,000 simulations.")
    left, right, a, b = pick_two(teams, "Team", "Opponent")
    result = series(teams, a, b, edge)
    share = result.loc[result["winner"] == a, "chance"].sum()
    left.metric(f"{a} wins the series", f"{share:.1%}")
    right.metric(f"{b} wins the series", f"{1 - share:.1%}")
    st.bar_chart(result, x="games", y="chance", color="winner", stack=False,
                 x_label="Series length (games)", y_label="Chance")


def single_game_page(teams, edge):
    left, right, home, away = pick_two(teams, "Home team", "Away team")
    chance = db.single_game(teams, home, away, edge)
    left.metric(f"{home} chance to win", f"{chance:.1%}")
    right.metric(f"{away} chance to win", f"{1 - chance:.1%}")


def team_stats_page(teams, edge):
    st.dataframe(db.query(teams, "team_table"), hide_index=True,
                 column_config={"win_pct": st.column_config.NumberColumn(format="%.3f"),
                                "rating": st.column_config.NumberColumn(format="%.2f")})
    st.caption("Source: ESPN standings.")


def queries_page(teams, edge):
    st.write("Read straight from queries.sql. The lesson queries also show their results.")
    for name, sql in db.SQL.items():
        with st.expander(name):
            st.code(sql, language="sql")
            if name.startswith("lesson"):
                st.dataframe(db.query(teams, name), hide_index=True)


PAGES = {"Title Odds": title_odds_page, "Series Matchup": series_page, "Single Game": single_game_page,
         "Team Stats": team_stats_page, "SQL Queries": queries_page}

st.set_page_config(page_title="NBA Playoff Simulator", page_icon="🏀", layout="wide")
st.sidebar.title("NBA Playoff Simulator 🏀")
page = st.sidebar.radio("Page", list(PAGES))
edge = st.sidebar.slider("Home-court edge (points)", 0.0, 6.0, db.HOME_EDGE, 0.5)
st.markdown(f"<style>.stApp, [data-testid='stHeader'] {{ background-color: {COLORS[page]}; }}</style>",
            unsafe_allow_html=True)

teams, live = current_teams()
if not live:
    st.warning("Live stats could not be loaded, so this uses a saved snapshot.")
st.title(page)
PAGES[page](teams, edge)
st.caption("A student project by Param Patel. Simulated odds are not betting advice.")
