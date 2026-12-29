-- Every analysis in this app is one of the queries below, run on SQLite.
-- db.py loads them by the "-- name:" line. rnd() and norm_cdf() are two small
-- Python functions registered on the connection (seeded random draw, normal CDF).

-- name: schema
CREATE TABLE teams (
    team_id        INTEGER PRIMARY KEY,
    team           TEXT UNIQUE NOT NULL,
    conference     TEXT NOT NULL CHECK (conference IN ('Eastern', 'Western')),
    wins           INTEGER NOT NULL,
    losses         INTEGER NOT NULL,
    points_for     REAL NOT NULL,
    points_against REAL NOT NULL
);

-- name: views
-- Rating = average point margin, pulled toward 0 when few games are played.
CREATE VIEW team_ratings AS
SELECT *,
       (points_for - points_against) * (wins + losses) / (wins + losses + 15.0) AS rating,
       wins * 1.0 / MAX(wins + losses, 1) AS win_pct
FROM teams;

-- Seeds (per conference) and league rank, using window functions.
CREATE VIEW standings AS
SELECT *,
       ROW_NUMBER() OVER (PARTITION BY conference
                          ORDER BY win_pct DESC, rating DESC, team_id) AS seed,
       ROW_NUMBER() OVER (ORDER BY win_pct DESC, rating DESC, team_id) AS league_rank
FROM team_ratings;

-- name: win_prob
-- Chance team a beats team b, at home and away, for every pair of teams.
CREATE TABLE win_prob AS
SELECT a.team_id AS a, b.team_id AS b,
       norm_cdf((a.rating - b.rating + :edge) / 13.0) AS p_home,
       norm_cdf((a.rating - b.rating - :edge) / 13.0) AS p_away
FROM team_ratings AS a
CROSS JOIN team_ratings AS b;
CREATE UNIQUE INDEX win_prob_pair ON win_prob (a, b);

-- name: setup
CREATE TABLE sims (sim INTEGER PRIMARY KEY);
WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < :n)
INSERT INTO sims SELECT i FROM n;

-- 2-2-1-1-1: is the higher seed at home in each game?
CREATE TABLE home_pattern (game_no INTEGER PRIMARY KEY, high_at_home INTEGER);
INSERT INTO home_pattern VALUES (1,1),(2,1),(3,0),(4,0),(5,1),(6,0),(7,1);

CREATE TABLE matchups (sim INTEGER, slot INTEGER, team_a INTEGER, team_b INTEGER);
CREATE TABLE results (round INTEGER, sim INTEGER, slot INTEGER, winner INTEGER, games INTEGER);

-- name: play_round
-- Play every best-of-7 currently in "matchups". The better record hosts.
CREATE TABLE draws AS
SELECT m.sim, m.slot,
       CASE WHEN x.league_rank < y.league_rank THEN m.team_a ELSE m.team_b END AS high,
       CASE WHEN x.league_rank < y.league_rank THEN m.team_b ELSE m.team_a END AS low,
       h.game_no, h.high_at_home, rnd() AS draw
FROM matchups AS m
JOIN standings_t AS x ON x.team_id = m.team_a
JOIN standings_t AS y ON y.team_id = m.team_b
CROSS JOIN home_pattern AS h;

WITH games AS (
    SELECT d.sim, d.slot, d.high, d.low, d.game_no,
           CASE WHEN d.draw < CASE WHEN d.high_at_home THEN p.p_home ELSE p.p_away END
                THEN 1 ELSE 0 END AS high_won
    FROM draws AS d
    JOIN win_prob AS p ON p.a = d.high AND p.b = d.low
),
running AS (
    SELECT *,
           SUM(high_won)     OVER series AS high_wins,
           SUM(1 - high_won) OVER series AS low_wins
    FROM games
    WINDOW series AS (PARTITION BY sim, slot ORDER BY game_no)
)
INSERT INTO results (round, sim, slot, winner, games)
SELECT :round, sim, slot, CASE WHEN high_won THEN high ELSE low END, game_no
FROM running
WHERE (high_won = 1 AND high_wins = 4) OR (high_won = 0 AND low_wins = 4);

DROP TABLE draws;

-- name: series_setup
INSERT INTO matchups SELECT sim, 0, :a, :b FROM sims;

-- name: playin
CREATE TABLE standings_t AS SELECT * FROM standings;

CREATE TABLE seeds AS
SELECT s.sim, t.conference, t.seed, t.team_id
FROM sims AS s CROSS JOIN standings_t AS t
WHERE t.seed <= 10;

-- One row per simulation and conference, with a random draw for each play-in game.
CREATE TABLE playin AS
SELECT sim, conference,
       MAX(CASE WHEN seed = 7  THEN team_id END) AS t7,
       MAX(CASE WHEN seed = 8  THEN team_id END) AS t8,
       MAX(CASE WHEN seed = 9  THEN team_id END) AS t9,
       MAX(CASE WHEN seed = 10 THEN team_id END) AS t10,
       rnd() AS r1, rnd() AS r2, rnd() AS r3
FROM seeds
GROUP BY sim, conference;

-- 7 v 8 winner is the 7 seed. The loser hosts the 9 v 10 winner for the 8 seed.
CREATE TABLE playin_result AS
WITH first_games AS (
    SELECT p.sim, p.conference, p.r3,
           CASE WHEN p.r1 < a.p_home THEN p.t7 ELSE p.t8 END AS seven,
           CASE WHEN p.r1 < a.p_home THEN p.t8 ELSE p.t7 END AS loser_78,
           CASE WHEN p.r2 < b.p_home THEN p.t9 ELSE p.t10 END AS winner_910
    FROM playin AS p
    JOIN win_prob AS a ON a.a = p.t7 AND a.b = p.t8
    JOIN win_prob AS b ON b.a = p.t9 AND b.b = p.t10
)
SELECT f.sim, f.conference, f.seven,
       CASE WHEN f.r3 < g.p_home THEN f.loser_78 ELSE f.winner_910 END AS eight
FROM first_games AS f
JOIN win_prob AS g ON g.a = f.loser_78 AND g.b = f.winner_910;

CREATE TABLE field AS
SELECT sim, conference, seed, team_id FROM seeds WHERE seed <= 6
UNION ALL SELECT sim, conference, 7, seven FROM playin_result
UNION ALL SELECT sim, conference, 8, eight FROM playin_result;

-- Round 1: 1v8, 4v5, 3v6, 2v7. Slots 0-3 are East, 4-7 are West.
CREATE TABLE bracket (slot INTEGER, high_seed INTEGER, low_seed INTEGER);
INSERT INTO bracket VALUES (0,1,8),(1,4,5),(2,3,6),(3,2,7);

INSERT INTO matchups
SELECT h.sim, b.slot + CASE WHEN h.conference = 'Western' THEN 4 ELSE 0 END,
       h.team_id, l.team_id
FROM bracket AS b
JOIN field AS h ON h.seed = b.high_seed
JOIN field AS l ON l.seed = b.low_seed AND l.sim = h.sim AND l.conference = h.conference;

-- name: next_round
-- Winners of slots 0 and 1 meet in slot 0, winners of 2 and 3 in slot 1, and so on.
DELETE FROM matchups;
INSERT INTO matchups
SELECT sim, slot / 2,
       MAX(CASE WHEN slot % 2 = 0 THEN winner END),
       MAX(CASE WHEN slot % 2 = 1 THEN winner END)
FROM results
WHERE round = :previous
GROUP BY sim, slot / 2;

-- name: title_odds
WITH made AS (
    SELECT team_id, COUNT(*) AS n FROM field GROUP BY team_id
),
conf AS (
    SELECT winner AS team_id, COUNT(*) AS n FROM results WHERE round = 3 GROUP BY winner
),
champs AS (
    SELECT winner AS team_id, COUNT(*) AS n FROM results WHERE round = 4 GROUP BY winner
)
SELECT t.team, t.conference, t.seed, t.wins, t.losses, ROUND(t.rating, 2) AS rating,
       COALESCE(made.n, 0)   * 1.0 / :n AS playoffs,
       COALESCE(conf.n, 0)   * 1.0 / :n AS win_conference,
       COALESCE(champs.n, 0) * 1.0 / :n AS title
FROM standings_t AS t
LEFT JOIN made   ON made.team_id = t.team_id
LEFT JOIN conf   ON conf.team_id = t.team_id
LEFT JOIN champs ON champs.team_id = t.team_id
ORDER BY title DESC, win_conference DESC, rating DESC;

-- name: series_summary
SELECT t.team AS winner, r.games, COUNT(*) * 1.0 / :n AS chance
FROM results AS r
JOIN teams AS t ON t.team_id = r.winner
GROUP BY t.team, r.games
ORDER BY r.games, t.team;

-- name: single_game
SELECT p.p_home, p.p_away
FROM win_prob AS p
JOIN teams AS x ON x.team_id = p.a
JOIN teams AS y ON y.team_id = p.b
WHERE x.team = :a AND y.team = :b;

-- name: team_table
SELECT team, conference, seed, wins, losses, points_for, points_against,
       ROUND(win_pct, 3) AS win_pct, ROUND(rating, 2) AS rating
FROM standings
ORDER BY league_rank;

-- name: conference_summary
SELECT conference,
       COUNT(*) AS teams,
       ROUND(AVG(rating), 2) AS avg_rating,
       ROUND(MAX(rating), 2) AS best_rating,
       SUM(CASE WHEN rating > 0 THEN 1 ELSE 0 END) AS positive_teams
FROM team_ratings
GROUP BY conference
ORDER BY avg_rating DESC;
