-- All of the analysis for the app is in this file.
-- db.py runs each block by the name after "-- name:".
-- rnd() gives a random number from 0 to 1.
-- norm_cdf(z) is the area under the normal curve to the left of z.

-- name: schema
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
-- a team's rank is 1 + the number of teams that are better than it
-- (better = higher win_pct, then higher rating, then team_id to break ties)
CREATE TABLE league_ranks AS
SELECT a.team_id, COUNT(b.team_id) + 1 AS league_rank
FROM team_ratings AS a
LEFT JOIN team_ratings AS b
    ON b.win_pct > a.win_pct
    OR (b.win_pct = a.win_pct AND b.rating > a.rating)
    OR (b.win_pct = a.win_pct AND b.rating = a.rating AND b.team_id < a.team_id)
GROUP BY a.team_id;

-- seed is the same idea, but only counting teams in the same conference
CREATE TABLE seeds AS
SELECT a.team_id, COUNT(b.team_id) + 1 AS seed
FROM team_ratings AS a
JOIN league_ranks AS x ON x.team_id = a.team_id
LEFT JOIN (
    SELECT t.team_id, t.conference, r.league_rank
    FROM team_ratings AS t
    JOIN league_ranks AS r ON r.team_id = t.team_id
) AS b
    ON b.conference = a.conference AND b.league_rank < x.league_rank
GROUP BY a.team_id;

CREATE TABLE standings AS
SELECT t.*, s.seed, r.league_rank
FROM team_ratings AS t
JOIN seeds AS s ON s.team_id = t.team_id
JOIN league_ranks AS r ON r.team_id = t.team_id;

-- name: win_prob
-- chance team a beats team b, at home and on the road, for every pair of teams
CREATE TABLE win_prob AS
SELECT a.team_id AS a, b.team_id AS b,
       norm_cdf((a.rating - b.rating + :edge) / 13.0) AS p_home,
       norm_cdf((a.rating - b.rating - :edge) / 13.0) AS p_away
FROM team_ratings AS a, team_ratings AS b;

CREATE INDEX win_prob_index ON win_prob (a, b);

-- name: setup
-- one row per simulation (filled in from Python)
CREATE TABLE sims (sim INTEGER);

-- 2-2-1-1-1 format: is the higher seed at home in each game?
CREATE TABLE home_pattern (game_no INTEGER, high_at_home INTEGER);
INSERT INTO home_pattern VALUES (1,1), (2,1), (3,0), (4,0), (5,1), (6,0), (7,1);

-- matchups = series about to be played, results = series winners
CREATE TABLE matchups (sim INTEGER, slot INTEGER, team_a INTEGER, team_b INTEGER);
CREATE TABLE results (round INTEGER, sim INTEGER, slot INTEGER, winner INTEGER);

-- name: play_round
-- Step 1: draw a random number for all 7 games of every series.
-- "high" is the team with the better record.
CREATE TABLE draws AS
SELECT m.sim, m.slot,
       CASE WHEN x.league_rank < y.league_rank THEN m.team_a ELSE m.team_b END AS high,
       CASE WHEN x.league_rank < y.league_rank THEN m.team_b ELSE m.team_a END AS low,
       h.game_no, h.high_at_home, rnd() AS draw
FROM matchups AS m
JOIN standings AS x ON x.team_id = m.team_a
JOIN standings AS y ON y.team_id = m.team_b
JOIN home_pattern AS h;

-- Step 2: did the higher seed win each game?
CREATE TABLE games AS
SELECT d.sim, d.slot, d.high, d.low, d.game_no,
       CASE
           WHEN d.high_at_home = 1 AND d.draw < p.p_home THEN 1
           WHEN d.high_at_home = 0 AND d.draw < p.p_away THEN 1
           ELSE 0
       END AS high_won
FROM draws AS d
JOIN win_prob AS p ON p.a = d.high AND p.b = d.low;

-- Step 3: whoever wins at least 4 of the 7 games wins the series.
-- (Playing all 7 gives the same winner as stopping at 4.)
INSERT INTO results
SELECT :round, sim, slot,
       CASE WHEN SUM(high_won) >= 4 THEN high ELSE low END
FROM games
GROUP BY sim, slot, high, low;

DROP TABLE draws;

-- name: drop_games
DROP TABLE games;

-- name: series_setup
INSERT INTO matchups
SELECT sim, 0, :a, :b FROM sims;

-- name: series_length
-- For one series: count each team's wins after every game,
-- then find the first game where somebody gets to 4.
CREATE INDEX games_index ON games (sim, game_no);

CREATE TABLE wins_so_far AS
SELECT now.sim, now.game_no,
       SUM(earlier.high_won) AS high_wins,
       SUM(1 - earlier.high_won) AS low_wins
FROM games AS now
JOIN games AS earlier
    ON earlier.sim = now.sim AND earlier.game_no <= now.game_no
GROUP BY now.sim, now.game_no;

CREATE TABLE lengths AS
SELECT sim, MIN(game_no) AS games
FROM wins_so_far
WHERE high_wins = 4 OR low_wins = 4
GROUP BY sim;

CREATE INDEX lengths_index ON lengths (sim);

-- name: series_summary
SELECT t.team AS winner, l.games, COUNT(*) * 1.0 / :n AS chance
FROM results AS r
JOIN lengths AS l ON l.sim = r.sim
JOIN teams AS t ON t.team_id = r.winner
GROUP BY t.team, l.games
ORDER BY l.games, t.team;

-- name: playin_7v8
-- Play-in game 1: seed 7 hosts seed 8.
CREATE TABLE draw_7v8 AS
SELECT s.sim, x.conference, x.team_id AS home, y.team_id AS away, rnd() AS draw
FROM sims AS s
JOIN standings AS x ON x.seed = 7
JOIN standings AS y ON y.seed = 8 AND y.conference = x.conference;

CREATE TABLE game_7v8 AS
SELECT d.sim, d.conference,
       CASE WHEN d.draw < p.p_home THEN d.home ELSE d.away END AS winner,
       CASE WHEN d.draw < p.p_home THEN d.away ELSE d.home END AS loser
FROM draw_7v8 AS d
JOIN win_prob AS p ON p.a = d.home AND p.b = d.away;

-- name: playin_9v10
-- Play-in game 2: seed 9 hosts seed 10.
CREATE TABLE draw_9v10 AS
SELECT s.sim, x.conference, x.team_id AS home, y.team_id AS away, rnd() AS draw
FROM sims AS s
JOIN standings AS x ON x.seed = 9
JOIN standings AS y ON y.seed = 10 AND y.conference = x.conference;

CREATE TABLE game_9v10 AS
SELECT d.sim, d.conference,
       CASE WHEN d.draw < p.p_home THEN d.home ELSE d.away END AS winner
FROM draw_9v10 AS d
JOIN win_prob AS p ON p.a = d.home AND p.b = d.away;

-- name: playin_8th_seed
-- Play-in game 3: loser of 7v8 hosts winner of 9v10 for the 8th seed.
CREATE INDEX game_9v10_index ON game_9v10 (sim, conference);

CREATE TABLE draw_8th AS
SELECT a.sim, a.conference, a.loser AS home, b.winner AS away, rnd() AS draw
FROM game_7v8 AS a
JOIN game_9v10 AS b ON b.sim = a.sim AND b.conference = a.conference;

CREATE TABLE game_8th AS
SELECT d.sim, d.conference,
       CASE WHEN d.draw < p.p_home THEN d.home ELSE d.away END AS winner
FROM draw_8th AS d
JOIN win_prob AS p ON p.a = d.home AND p.b = d.away;

-- name: playoff_field
-- the 16 playoff teams in every simulation: seeds 1-6, then 7 and 8 from the play-in
CREATE TABLE field (sim INTEGER, conference TEXT, seed INTEGER, team_id INTEGER);

INSERT INTO field
SELECT s.sim, t.conference, t.seed, t.team_id
FROM sims AS s
JOIN standings AS t ON t.seed <= 6;

INSERT INTO field
SELECT sim, conference, 7, winner FROM game_7v8;

INSERT INTO field
SELECT sim, conference, 8, winner FROM game_8th;

CREATE INDEX field_index ON field (sim, conference, seed);

-- name: first_round
-- 1v8, 4v5, 3v6, 2v7. Slots 0-3 are the East and 4-7 are the West.
CREATE TABLE bracket (slot INTEGER, high_seed INTEGER, low_seed INTEGER);
INSERT INTO bracket VALUES (0,1,8), (1,4,5), (2,3,6), (3,2,7);

INSERT INTO matchups
SELECT h.sim,
       CASE WHEN h.conference = 'Western' THEN b.slot + 4 ELSE b.slot END,
       h.team_id, l.team_id
FROM bracket AS b
JOIN field AS h ON h.seed = b.high_seed
JOIN field AS l ON l.sim = h.sim AND l.conference = h.conference AND l.seed = b.low_seed;

-- name: next_round
-- winners of slots 0 and 1 play each other, then 2 and 3, and so on
DELETE FROM matchups;

CREATE TABLE last_round AS
SELECT sim, slot, winner FROM results WHERE round = :previous;

CREATE INDEX last_round_index ON last_round (sim, slot);

INSERT INTO matchups
SELECT a.sim, a.slot / 2, a.winner, b.winner
FROM last_round AS a
JOIN last_round AS b ON b.sim = a.sim AND b.slot = a.slot + 1
WHERE a.slot % 2 = 0;

DROP TABLE last_round;

-- name: count_results
-- how many simulations each team made the playoffs, won its conference, won it all
CREATE TABLE made_playoffs AS
SELECT team_id, COUNT(*) AS times FROM field GROUP BY team_id;

CREATE TABLE won_conference AS
SELECT winner AS team_id, COUNT(*) AS times FROM results WHERE round = 3 GROUP BY winner;

CREATE TABLE won_title AS
SELECT winner AS team_id, COUNT(*) AS times FROM results WHERE round = 4 GROUP BY winner;

-- name: title_odds
-- LEFT JOIN keeps teams that never made it, COALESCE turns their blank into 0
SELECT t.team, t.conference, t.seed, t.wins, t.losses, ROUND(t.rating, 2) AS rating,
       COALESCE(p.times, 0) * 1.0 / :n AS playoffs,
       COALESCE(c.times, 0) * 1.0 / :n AS win_conference,
       COALESCE(w.times, 0) * 1.0 / :n AS title
FROM standings AS t
LEFT JOIN made_playoffs AS p ON p.team_id = t.team_id
LEFT JOIN won_conference AS c ON c.team_id = t.team_id
LEFT JOIN won_title AS w ON w.team_id = t.team_id
ORDER BY title DESC, win_conference DESC, rating DESC;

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
