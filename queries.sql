-- All of the SQL for the app is in this file.
-- db.py runs each block by the name after "-- name:".
--
-- These run the app: teams + games -> ratings -> team_ratings -> win_prob
-- Then simulation.py plays the games.
-- (The "SQL Queries" page shows bracket.sql, a separate mini project.)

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
