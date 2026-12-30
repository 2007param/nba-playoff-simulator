-- All of the SQL for the app is in this file.
-- db.py runs each block by the name after "-- name:".
--
-- PART 1: practice queries, one per lesson (lesson1 to lesson9).
--         Their results show on the app's "SQL Queries" page.
-- PART 2: the queries that run the app ("schema" down).
--         teams + games -> ratings -> team_ratings -> win_prob
--         Then simulation.py plays the games.

-- name: lesson1_conferences
-- LESSON 1: SELECT, FROM, DISTINCT
-- there are 32 rows but only 2 different conferences
SELECT DISTINCT conference
FROM teams;

-- name: lesson2_wild_card_teams
-- LESSON 2: WHERE, AND, IN, BETWEEN
-- seeds 2 to 7 play in the wild card round (seed 1 rests)
SELECT team, conference, seed
FROM teams
WHERE seed BETWEEN 2 AND 7
  AND conference IN ('American', 'National')
ORDER BY conference, seed;

-- name: lesson3_top_ten
-- LESSON 3: ORDER BY, LIMIT
SELECT team, ROUND(rating, 2) AS rating
FROM team_ratings
ORDER BY rating DESC
LIMIT 10;

-- name: lesson4_league_totals
-- LESSON 4: COUNT, SUM, AVG, MIN, MAX
-- one row that describes the whole league
SELECT COUNT(*) AS teams,
       SUM(wins) AS total_wins,
       ROUND(AVG(points_for), 1) AS avg_points,
       MIN(wins) AS fewest_wins,
       MAX(wins) AS most_wins
FROM teams;

-- name: lesson5_winning_teams
-- LESSON 5: GROUP BY, HAVING
-- WHERE filters teams before grouping, HAVING filters the groups after
SELECT conference, COUNT(*) AS winning_teams
FROM teams
WHERE wins > losses
GROUP BY conference
HAVING COUNT(*) >= 5;

-- name: lesson6_left_join
-- LESSON 6: LEFT JOIN
-- keep every team, even the ones with no match (their playoff_seed is NULL)
SELECT t.team, s.seed AS playoff_seed
FROM teams AS t
LEFT JOIN (SELECT * FROM teams WHERE seed <= 7) AS s
    ON s.team_id = t.team_id
ORDER BY t.team;

-- name: lesson7_cte
-- LESSON 7: CTE (WITH)
-- first make a small table called best, then join back to get the team name
WITH best AS (
    SELECT conference, MAX(rating) AS best_rating
    FROM team_ratings
    GROUP BY conference
)
SELECT r.conference, r.team, ROUND(r.rating, 2) AS rating
FROM team_ratings AS r
JOIN best AS b
    ON b.conference = r.conference AND b.best_rating = r.rating;

-- name: lesson8_case
-- LESSON 8: CASE WHEN
SELECT team, conference, seed,
       CASE
           WHEN seed = 1 THEN 'First-round bye'
           WHEN seed <= 7 THEN 'Wild card'
           ELSE 'Out'
       END AS status
FROM teams
ORDER BY conference, seed;

-- name: lesson9_rank
-- LESSON 9: window functions
-- RANK() numbers the teams inside each conference without squashing the rows
SELECT conference, team, ROUND(rating, 2) AS rating,
       RANK() OVER (PARTITION BY conference ORDER BY rating DESC) AS rating_rank
FROM team_ratings;

-- name: schema
-- LESSON 10: the real project. SQL gets the data ready, simulation.py plays the games.
CREATE TABLE teams (
    team_id        INTEGER PRIMARY KEY,
    team           TEXT,
    conference     TEXT,
    seed           INTEGER,
    wins           INTEGER,
    losses         INTEGER,
    ties           INTEGER,
    points_for     REAL,
    points_against REAL
);

-- name: games_schema
-- one row per team per finished game. home: 1 = home, -1 = away, 0 = neutral
CREATE TABLE games (
    week           INTEGER,
    team           TEXT,
    opponent       TEXT,
    points_for     INTEGER,
    points_against INTEGER,
    home           INTEGER
);

-- name: ratings_start
-- STRENGTH OF SCHEDULE: a team's rating depends on how good its opponents were,
-- and their ratings depend on their opponents. So start everyone at 0 ...
CREATE TABLE ratings AS
SELECT team, 0.0 AS rating
FROM teams;

-- name: ratings_step
-- ... and improve the ratings over and over (db.py runs this 50 times).
-- One game is worth: point margin, minus the home edge, plus the opponent's rating.
-- Dividing by (games + 5) pulls every team toward 0, because a season is short.
CREATE TABLE new_ratings AS
SELECT t.team,
       COALESCE(SUM(g.points_for - g.points_against - g.home * :edge + r.rating), 0)
           / (COUNT(g.opponent) + 5.0) AS rating
FROM teams AS t
LEFT JOIN games AS g ON g.team = t.team
LEFT JOIN ratings AS r ON r.team = g.opponent
GROUP BY t.team;

-- name: injury
-- what-if for an injured quarterback: take points off one team's rating.
-- Runs after the 50 passes, so it does not change anyone else's rating.
UPDATE ratings
SET rating = rating - :points
WHERE team = :team;

-- name: team_ratings
-- schedule = average rating of the opponents played (higher = harder)
-- a tie counts as half a win
CREATE TABLE team_ratings AS
SELECT t.*,
       r.rating,
       (SELECT AVG(o.rating)
        FROM games AS g
        JOIN ratings AS o ON o.team = g.opponent
        WHERE g.team = t.team) AS schedule,
       (t.wins + 0.5 * t.ties) / MAX(t.wins + t.losses + t.ties, 1) AS win_pct
FROM teams AS t
JOIN ratings AS r ON r.team = t.team;

-- name: win_prob
-- :keep is 1 normally. Bad weather (your own guess) shrinks the rating gap.
-- LESSON 6: joining a table with itself gives every pair
-- chance team a beats team b, at home and on the road, for every pair of teams
CREATE TABLE win_prob AS
SELECT a.team_id AS a, b.team_id AS b,
       norm_cdf(((a.rating - b.rating) * :keep + :edge) / 13.5) AS p_home
FROM team_ratings AS a, team_ratings AS b;

-- name: team_table
-- every team in seed order (used by the app and by simulation.py)
-- seeds come from ESPN, which already handles division winners and tiebreakers
SELECT team, conference, seed, wins, losses, ties, points_for, points_against, win_pct, schedule, rating
FROM team_ratings
ORDER BY conference, seed;

-- name: single_game
-- LESSONS 2 and 6
SELECT p.p_home
FROM win_prob AS p
JOIN teams AS x ON x.team_id = p.a
JOIN teams AS y ON y.team_id = p.b
WHERE x.team = :a AND y.team = :b;
