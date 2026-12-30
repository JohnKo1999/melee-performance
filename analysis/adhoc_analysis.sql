-- Ad-hoc analysis queries (PostgreSQL 13+). Run after refresh.py has loaded the database.
-- Run:  psql -d melee -v min_games=10 -f analysis/adhoc_analysis.sql
-- Uses the shared views and functions from sql/02_views.sql (my_games, wilson_low/high).
-- min_games hides groups too small to trust (default 10).

\if :{?min_games}
\else
  \set min_games 10
\endif



\echo '== 1. Data quality: how many replays survived cleaning, and why others did not'
SELECT COALESCE(invalid_reason, 'valid') AS status, COUNT(*) AS games
FROM games GROUP BY 1 ORDER BY games DESC;

SELECT rule, COUNT(*) AS games_affected FROM validation_log GROUP BY rule ORDER BY 2 DESC;


\echo '== 2. Win rate by matchup (with 95% Wilson interval)'
SELECT my_char, opp_char,
       COUNT(*)                                    AS games,
       SUM(won::int)                               AS wins,
       ROUND(AVG(won::int), 3)                     AS win_rate,
       wilson_low(SUM(won::int), COUNT(*))         AS ci_low,
       wilson_high(SUM(won::int), COUNT(*))        AS ci_high
FROM my_games
GROUP BY my_char, opp_char
HAVING COUNT(*) >= :min_games
ORDER BY games DESC;


\echo '== 3. Matchup x stage'
SELECT my_char, opp_char, stage,
       COUNT(*)                AS games,
       ROUND(AVG(won::int), 3) AS win_rate,
       wilson_low(SUM(won::int), COUNT(*)) AS ci_low
FROM my_games
GROUP BY my_char, opp_char, stage
HAVING COUNT(*) >= :min_games
ORDER BY my_char, opp_char, win_rate DESC;


\echo '== 4. Session fatigue: win rate by game number within a session (break over 30 min = new session)'
SELECT CASE WHEN game_in_session >= 10 THEN '10+' ELSE game_in_session::text END AS game_in_session,
       COUNT(*)                AS games,
       ROUND(AVG(won::int), 3) AS win_rate
FROM my_games
GROUP BY 1, LEAST(game_in_session, 10)
ORDER BY LEAST(game_in_session, 10);


\echo '== 5. First stock: win rate when I take it vs. when I lose it'
SELECT took_first_stock,
       COUNT(*)                AS games,
       ROUND(AVG(won::int), 3) AS win_rate
FROM my_games
WHERE took_first_stock IS NOT NULL
GROUP BY took_first_stock;


\echo '== 6. Controllable habits: my averages in wins vs. losses, within each matchup'
SELECT opp_char,
       CASE WHEN won THEN 'win' ELSE 'loss' END        AS result,
       COUNT(*)                                        AS games,
       ROUND(AVG(l_cancel_rate), 3)                    AS l_cancel_rate,
       ROUND(AVG(button_presses_per_min), 1)           AS presses_per_min,
       ROUND(AVG(rolls), 1)                            AS rolls,
       ROUND(AVG(spotdodges), 1)                       AS spotdodges,
       ROUND(AVG(missed_techs), 1)                     AS missed_techs,
       ROUND(AVG(grabs_landed::numeric / NULLIF(grab_attempts, 0)), 3) AS grab_success,
       -- outcome-style stats, shown for context: describe HOW games went, not WHY
       ROUND(AVG(neutral_win_ratio), 3)                AS neutral_win_ratio,
       ROUND(AVG(damage_per_opening), 1)               AS dmg_per_opening
FROM my_games
GROUP BY opp_char, won
HAVING COUNT(*) >= LEAST(:min_games, 3)
ORDER BY opp_char, result DESC;


\echo '== 7. L-cancel rate split into thirds within each matchup -> win rate'
WITH ranked AS (
  SELECT opp_char, won, l_cancel_rate,
         NTILE(3) OVER (PARTITION BY opp_char ORDER BY l_cancel_rate) AS third,
         COUNT(*) OVER (PARTITION BY opp_char)                       AS matchup_games
  FROM my_games
  WHERE l_cancel_rate IS NOT NULL
)
SELECT opp_char,
       CASE third WHEN 1 THEN 'low' WHEN 2 THEN 'mid' ELSE 'high' END AS l_cancel_third,
       ROUND(MIN(l_cancel_rate), 3) || '–' || ROUND(MAX(l_cancel_rate), 3) AS range,
       COUNT(*)                AS games,
       ROUND(AVG(won::int), 3) AS win_rate
FROM ranked
WHERE matchup_games >= :min_games
GROUP BY opp_char, third
ORDER BY opp_char, third;


\echo '== 8. How I die: kill moves used on me, by matchup'
SELECT m.opp_char, s.kill_move,
       COUNT(*)                         AS times,
       ROUND(AVG(s.percent_at_death), 1) AS avg_percent
FROM stocks s
JOIN my_games m USING (game_id)
WHERE s.victim_is_me
GROUP BY m.opp_char, s.kill_move
ORDER BY m.opp_char, times DESC;


\echo '== 9. How I kill: my kill moves and the percent they land at'
SELECT m.opp_char, s.kill_move,
       COUNT(*)                         AS times,
       ROUND(AVG(s.percent_at_death), 1) AS avg_percent
FROM stocks s
JOIN my_games m USING (game_id)
WHERE NOT s.victim_is_me AND s.killed_by = 'opponent'
GROUP BY m.opp_char, s.kill_move
ORDER BY m.opp_char, times DESC;


\echo '== 10. Repeat opponents: record against people I have played several times'
SELECT opponent_id, opp_char,
       COUNT(*)                AS games,
       ROUND(AVG(won::int), 3) AS win_rate,
       MIN(start_at)::date     AS first_played,
       MAX(start_at)::date     AS last_played
FROM my_games
GROUP BY opponent_id, opp_char
HAVING COUNT(*) >= LEAST(:min_games, 3)
ORDER BY games DESC;
