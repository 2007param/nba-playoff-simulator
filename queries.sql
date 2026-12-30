-- All of the SQL for the app is in this file.
-- db.py runs each block by the name after "-- name:".
--
-- PART 1: practice queries, one per lesson (lesson1 to lesson9).
--         Their results show on the app's "SQL Queries" page.
-- PART 2: the queries that run the app ("schema" down).
--         teams -> team_ratings -> standings -> win_prob
--         Then simulation.py plays the games.

-- name: lesson1_conferences
-- LESSON 1: SELECT, FROM, DISTINCT
-- there are 30 rows but only 2 different conferences
SELECT DISTINCT conference
FROM teams;

-- name: lesson2_playin_teams
-- LESSON 2: WHERE, AND, IN, BETWEEN
-- seeds 7 to 10 have to play in the play-in
SELECT team, conference, seed
FROM standings
WHERE seed BETWEEN 7 AND 10
  AND conference IN ('Eastern', 'Western')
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
-- keep every team, even the ones with no match (their top_seed is NULL)
SELECT t.team, s.seed AS top_seed
FROM teams AS t
LEFT JOIN (SELECT * FROM standings WHERE seed <= 6) AS s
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
           WHEN seed <= 6 THEN 'Playoffs'
           WHEN seed <= 10 THEN 'Play-in'
           ELSE 'Out'
       END AS status
FROM standings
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
    wins           INTEGER,
    losses         INTEGER,
    points_for     REAL,
    points_against REAL
);

-- name: ratings
-- rating = average point margin, shrunk toward 0 when a team has played few games
CREATE TABLE team_ratings AS
SELECT *,
       (points_for - points_against) * (wins + losses) / (wins + losses + 15.0) AS rating,
       wins * 1.0 / MAX(wins + losses, 1) AS win_pct
FROM teams;

-- name: standings
-- LESSON 9: ROW_NUMBER() numbers the teams from best to worst
-- (better = higher win_pct, then higher rating, then team_id to break ties)
-- seed restarts at 1 in each conference, league_rank counts across the league
CREATE TABLE standings AS
SELECT *,
       ROW_NUMBER() OVER (PARTITION BY conference
                          ORDER BY win_pct DESC, rating DESC, team_id) AS seed,
       ROW_NUMBER() OVER (ORDER BY win_pct DESC, rating DESC, team_id) AS league_rank
FROM team_ratings
ORDER BY team_id;

-- name: win_prob
-- LESSON 6: joining a table with itself gives every pair
-- chance team a beats team b, at home and on the road, for every pair of teams
CREATE TABLE win_prob AS
SELECT a.team_id AS a, b.team_id AS b,
       norm_cdf((a.rating - b.rating + :edge) / 13.0) AS p_home,
       norm_cdf((a.rating - b.rating - :edge) / 13.0) AS p_away
FROM team_ratings AS a, team_ratings AS b;

-- name: team_table
-- every team, best record first (used by the app and by simulation.py)
SELECT team, conference, seed, wins, losses, points_for, points_against, win_pct, rating
FROM standings
ORDER BY league_rank;

-- name: single_game
-- LESSONS 2 and 6
SELECT p.p_home, p.p_away
FROM win_prob AS p
JOIN teams AS x ON x.team_id = p.a
JOIN teams AS y ON y.team_id = p.b
WHERE x.team = :a AND y.team = :b;
