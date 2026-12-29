# NBA Playoff Simulator

A Streamlit app that simulates the NBA play-in and playoffs thousands of times (Monte Carlo) to estimate title odds, series odds and single-game odds. **SQL on SQLite prepares and analyzes the data, and numpy runs the simulation** ([`simulation.py`](simulation.py)).

Live app: https://param-nba-sim.streamlit.app

## The SQL
All of it is in [`queries.sql`](queries.sql), organized by topic. The lesson queries show their results on the app's SQL Queries page.

| Topic | Where |
|---|---|
| 1. `SELECT`, `FROM`, `DISTINCT` | `lesson1_conferences` |
| 2. `WHERE`, `AND`, `OR`, `IN`, `BETWEEN` | `lesson2_*` |
| 3. `ORDER BY`, `LIMIT` | `lesson3_top_ten` |
| 4. `COUNT`, `SUM`, `AVG`, `MIN`, `MAX` | `lesson4_league_totals` |
| 5. `GROUP BY`, `HAVING` | `lesson5_winning_teams` |
| 6. `INNER`, `LEFT`, `RIGHT`, `FULL JOIN` | `lesson6_*` |
| 7. Subqueries and CTEs | `lesson7_*` |
| 8. `CASE WHEN` and `NULL` | `lesson8_*` |
| 9. Window functions | `lesson9_*`, `standings` |
| 10. Real-world project | the app: `schema` onward, plus `simulation.py` |

`db.py` loads the data and runs the queries. `simulation.py` takes the standings table from SQL and plays the play-in and playoffs with `np.random`, loops and pandas tables.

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
