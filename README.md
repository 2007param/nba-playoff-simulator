# NBA Playoff Simulator

A Streamlit app that simulates the NBA play-in and playoffs thousands of times (Monte Carlo) to estimate title odds, series odds and single-game odds. **The analysis runs in SQL on SQLite.**

Live app: https://param-nba-sim.streamlit.app

## The SQL
All of it is in [`queries.sql`](queries.sql):

| Step | What the query uses |
|---|---|
| Team ratings and seeds | views, `ROW_NUMBER() OVER (PARTITION BY conference ...)` |
| Win chance for every pair of teams | `CROSS JOIN` |
| Play a best-of-7 in every simulation | CTEs, `JOIN`, running `SUM() OVER`, `CASE WHEN` |
| Play-in and bracket | `CASE WHEN` aggregation, `UNION ALL`, `GROUP BY` |
| Title odds | CTEs, `LEFT JOIN`, `COALESCE` |

`db.py` loads the data and runs the queries. Two small Python functions are registered on the connection: `rnd()` (seeded random draw) and `norm_cdf()`.

## App pages
Title odds, series matchup, single game, team stats, a data workspace (upload a CSV or run your own read-only SQL), the queries themselves, interactive charts, a rule-based help bot, downloads, 8 interface languages and accessibility settings.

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
No injuries, trades or schedule strength, and seeds are frozen at today's standings. The home edge and margin spread are assumed round numbers, not fitted. Accounts and form entries are a local demo and may reset.
