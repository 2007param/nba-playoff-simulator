# NBA Playoff Simulator

A Streamlit app that simulates the NBA play-in and playoffs thousands of times (Monte Carlo) to estimate each team's title odds, plus the odds for any best-of-7 matchup.

## How it works
1. **Stats:** current records and average points scored and allowed, from ESPN's standings feed (with a saved snapshot as backup).
2. **Rating:** average point margin, pulled toward 0 early in the season: `margin * games / (games + 15)`.
3. **One game:** the final margin is modeled as normal with mean `rating_A - rating_B + home edge (2.5)` and standard deviation 13. The chance A wins is the chance that margin is above 0.
4. **Series:** draw up to 7 random games in the 2-2-1-1-1 home pattern; first to 4 wins.
5. **Playoffs:** seed by current win percentage, play the play-in and bracket, and repeat. A team's title odds are the share of simulations it wins.

## Run locally
```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```
Refresh the backup stats: `python data.py`. Tests: `pip install pytest && pytest`

## Limitations
No injuries, trades or schedule strength, and seeds are frozen at today's standings instead of simulating the rest of the regular season. Ties in record are broken by rating, not the NBA's rules. The home edge and margin spread are assumed round numbers, not fitted.
