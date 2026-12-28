import plotly.express as px
import streamlit as st

from data import load_teams
from simulation import HOME_EDGE, add_ratings, game_prob, simulate_playoffs, simulate_series

st.set_page_config(page_title="NBA Playoff Simulator", page_icon="🏀", layout="wide")
st.title("🏀 NBA Playoff Simulator")
st.caption("Monte Carlo simulation: play the playoffs thousands of times and count who wins.")


@st.cache_data(ttl=3600)
def get_teams():
    return load_teams()


raw, live = get_teams()
teams = add_ratings(raw)
if not live:
    st.warning("Live stats could not be loaded, so this uses a saved snapshot.")

n = st.sidebar.select_slider("Simulations", [1000, 5000, 10000, 50000], value=10000)
odds_tab, series_tab, data_tab = st.tabs(["Title odds", "Series matchup", "Team stats"])

with odds_tab:
    st.write("Seeds come from the current standings. Includes the play-in.")
    result = simulate_playoffs(raw, n=n, seed=1)
    top = result.head(10)
    fig = px.bar(top, x="title", y="team", orientation="h",
                 labels={"title": "Chance of winning the title", "team": ""})
    fig.update_layout(yaxis={"autorange": "reversed"}, xaxis_tickformat=".0%")
    st.plotly_chart(fig)
    table = result[["team", "conference", "wins", "losses", "rating"]].copy()
    table["Win conference %"] = (result["conf_finals_win"] * 100).round(1)
    table["Win title %"] = (result["title"] * 100).round(1)
    st.dataframe(table.round({"rating": 1}), hide_index=True)

with series_tab:
    names = sorted(teams["team"])
    left, right = st.columns(2)
    a = left.selectbox("Team with home court", names, index=names.index("Boston Celtics"))
    b = right.selectbox("Opponent", [t for t in names if t != a])
    rating = teams.set_index("team")["rating"]
    series = simulate_series(rating[a], rating[b], n=n, seed=1)
    series["winner"] = series["winner"].map({0: a, 1: b})
    share = (series["winner"] == a).mean()
    left.metric(f"{a} win the series", f"{share:.1%}")
    right.metric(f"{b} win the series", f"{1 - share:.1%}")
    st.write(f"Single game at {a}: {game_prob(rating[a], rating[b], HOME_EDGE):.1%} for {a}")
    counts = series.groupby(["games", "winner"]).size().div(n).reset_index(name="chance")
    fig = px.bar(counts, x="games", y="chance", color="winner", barmode="group",
                 labels={"games": "Series length (games)", "chance": "Chance"})
    fig.update_layout(yaxis_tickformat=".0%")
    st.plotly_chart(fig)

with data_tab:
    st.dataframe(teams.round({"rating": 2, "win_pct": 3}), hide_index=True)
    st.write("Source: ESPN standings.")
