# NBA Playoff Simulator

A Streamlit app that simulates the NBA play-in and playoffs thousands of times (Monte Carlo) to estimate title odds, series odds and single-game odds. **SQL on SQLite prepares and analyzes the data, and numpy runs the simulation** ([`simulation.py`](simulation.py)).

Live app: https://param-nba-sim.streamlit.app

## The SQL
All of it is in [`queries.sql`](queries.sql). Part 1 is one practice query per lesson (`lesson1` to `lesson9`: SELECT, WHERE, ORDER BY, aggregates, GROUP BY, joins, CTEs, CASE WHEN, window functions). Part 2 runs the app: `ratings`, `standings`, `team_table`. Every query is a `SELECT`.

`db.py` loads the data and runs the queries. `simulation.py` takes the standings from SQL and plays the play-in and playoffs.

## Where to start
- **Python (`simulation.py`):** `play_game` uses `np.random.choice` to pick one winner. `series_games` draws the 4 home games and 3 road games of a series. `simulate_playoffs` repeats the postseason in a `for` loop, saves winners with `np.append`, counts them with `np.count_nonzero`, and puts the fractions into a BabyPandas table.
- **SQL (`queries.sql`):** read the lesson queries in order, then `ratings`, `standings` and `team_table`.

The Streamlit pages, ESPN download, SQLite hookup and exact normal win formula are outside the introductory material. Regular pandas is still used where the app talks to SQLite or displays results.

## App pages
Title odds, series matchup, single game, team stats and the SQL queries.

## Model
1. **Rating:** `margin * games / (games + 15)`, where margin is average points scored minus allowed.
2. **One game:** the margin is normal with mean `rating_A - rating_B ± home edge (2.5)` and standard deviation 13.
3. **Series:** up to 7 draws in the 2-2-1-1-1 home pattern; first to 4 wins. The better record hosts.
4. **Playoffs:** seed by win percentage, play the play-in and bracket, repeat.

Stats come from ESPN's standings feed, with a saved snapshot (`team_stats.csv`) as backup.

## Run locally
```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```
Tests: `pip install pytest && pytest`

## Limitations
No injuries, trades or schedule strength, and seeds are frozen at today's standings. The home edge and margin spread are assumed round numbers, not fitted.
