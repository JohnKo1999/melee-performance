-- 02_views.sql: reusable metric views (the "reporting asset library")
-- Requires psql variable tz (IANA time zone), e.g.  psql -v tz=America/Los_Angeles
-- Every dashboard, report and ad-hoc query reads from these views, so a metric is
-- defined once. Definitions are documented in docs/metrics_dictionary.md.

\if :{?tz}
\else
  \set tz 'America/Los_Angeles'
\endif

-- Wilson score interval for a win rate (95%)
CREATE OR REPLACE FUNCTION wilson_low(wins bigint, n bigint) RETURNS numeric AS $$
  SELECT CASE WHEN n = 0 THEN NULL ELSE ROUND((
    (wins::numeric / n + 1.9208 / n
     - 1.96 * sqrt((wins::numeric / n) * (1 - wins::numeric / n) / n + 0.9604 / (n * n)))
    / (1 + 3.8416 / n))::numeric, 3) END
$$ LANGUAGE sql IMMUTABLE;

CREATE OR REPLACE FUNCTION wilson_high(wins bigint, n bigint) RETURNS numeric AS $$
  SELECT CASE WHEN n = 0 THEN NULL ELSE ROUND((
    (wins::numeric / n + 1.9208 / n
     + 1.96 * sqrt((wins::numeric / n) * (1 - wins::numeric / n) / n + 0.9604 / (n * n)))
    / (1 + 3.8416 / n))::numeric, 3) END
$$ LANGUAGE sql IMMUTABLE;


-- ---------------------------------------------------------------- my_games
-- One row per valid (unranked) game from my point of view, with the opponent's stats alongside
-- and session fields (a new session starts after a break of more than 30 minutes between one
-- game ending and the next starting). opponent_game_number counts my games against that person.
CREATE VIEW my_games AS
WITH base AS (
  SELECT g.game_id,
         g.start_at,
         (g.start_at AT TIME ZONE :'tz')       AS local_start,
         g.stage, g.duration_s, g.match_mode, g.ended_by_quit, g.quitter,
         me.character                          AS my_char,
         me.opp_character                      AS opp_char,
         me.opponent_id,
         me.won,
         me.stocks_remaining,
         me.took_first_stock,
         me.kills,
         op.kills                              AS deaths_to_opponent,
         op.opp_self_destructs                 AS my_self_destructs,
         me.damage_dealt,
         op.damage_dealt                       AS damage_taken,
         me.openings,         op.openings      AS opp_openings,
         me.neutral_wins,     op.neutral_wins  AS opp_neutral_wins,
         me.counter_hits,     me.trades,
         me.neutral_win_ratio, me.damage_per_opening, me.openings_per_kill,
         op.damage_per_opening                 AS opp_damage_per_opening,
         op.openings_per_kill                  AS opp_openings_per_kill,
         me.l_cancel_success, me.l_cancel_fail, me.l_cancel_rate,
         op.l_cancel_rate                      AS opp_l_cancel_rate,
         me.button_presses_per_min,
         me.wavedashes, me.wavelands, me.airdodges, me.rolls, me.spotdodges,
         me.ledge_grabs, me.techs_in_place, me.tech_rolls, me.wall_techs, me.missed_techs,
         me.grab_attempts, me.grabs_landed
  FROM games g
  JOIN player_games me ON me.game_id = g.game_id AND me.is_me
  JOIN player_games op ON op.game_id = g.game_id AND NOT op.is_me
  WHERE g.is_valid AND me.won IS NOT NULL
),
flagged AS (
  SELECT *,
         CASE WHEN start_at - LAG(start_at + duration_s * INTERVAL '1 second')
                              OVER (ORDER BY start_at) <= INTERVAL '30 minutes'
              THEN 0 ELSE 1 END AS new_session
  FROM base
),
sessions AS (
  SELECT *, SUM(new_session) OVER (ORDER BY start_at) AS session_id
  FROM flagged
)
SELECT *, ROW_NUMBER() OVER (PARTITION BY session_id ORDER BY start_at)  AS game_in_session,
       ROW_NUMBER() OVER (PARTITION BY opponent_id ORDER BY start_at) AS opponent_game_number
FROM sessions;


-- ---------------------------------------------------------------- v_unranked_sessions
-- Unranked practice time, worked out from replay timestamps, using the sessions in my_games.
-- Length runs from the first game's start to the last game's end, so time spent queueing
-- counts. A session that passes midnight belongs to the day it started.
CREATE VIEW v_unranked_sessions AS
WITH games_timed AS (
  SELECT *, start_at + duration_s * INTERVAL '1 second' AS end_at FROM my_games
)
SELECT session_id,
       MIN(local_start)::date                                         AS practice_date,
       MIN(local_start)                                               AS session_start,
       MIN(local_start) + (MAX(end_at) - MIN(start_at))               AS session_end,
       EXTRACT(epoch FROM MAX(end_at) - MIN(start_at))::numeric / 60  AS session_minutes,
       SUM(duration_s) / 60                                           AS game_minutes,
       COUNT(*)                                                       AS games,
       SUM(won::int)                                                  AS wins
FROM games_timed
GROUP BY session_id;


-- ---------------------------------------------------------------- v_weekly
-- One row per week (Monday start) with games: results, execution, unranked practice time.
CREATE VIEW v_weekly AS
WITH game_weeks AS (
  SELECT date_trunc('week', local_start)::date AS week_start,
         COUNT(*)                              AS games,
         SUM(won::int)                         AS wins,
         SUM(l_cancel_success)                 AS l_cancel_success,
         SUM(l_cancel_fail)                    AS l_cancel_fail,
         SUM(neutral_wins)                     AS neutral_wins,
         SUM(opp_neutral_wins)                 AS opp_neutral_wins,
         COUNT(DISTINCT session_id)            AS sessions
  FROM my_games GROUP BY 1
),
practice_weeks AS (
  SELECT date_trunc('week', practice_date)::date AS week_start,
         ROUND(SUM(session_minutes), 1)          AS unranked_minutes
  FROM v_unranked_sessions GROUP BY 1
),
weeks AS (
  SELECT week_start FROM game_weeks
  UNION SELECT week_start FROM practice_weeks
)
SELECT w.week_start,
       COALESCE(g.games, 0)                                   AS games,
       COALESCE(g.wins, 0)                                    AS wins,
       ROUND(g.wins::numeric / NULLIF(g.games, 0), 3)          AS win_rate,
       wilson_low(g.wins, g.games)                             AS win_rate_ci_low,
       wilson_high(g.wins, g.games)                            AS win_rate_ci_high,
       COALESCE(g.sessions, 0)                                 AS sessions,
       ROUND(g.l_cancel_success::numeric
             / NULLIF(g.l_cancel_success + g.l_cancel_fail, 0), 3) AS l_cancel_rate,
       ROUND(g.neutral_wins::numeric
             / NULLIF(g.neutral_wins + g.opp_neutral_wins, 0), 3)  AS neutral_win_ratio,
       COALESCE(p.unranked_minutes, 0)                         AS unranked_minutes
FROM weeks w
LEFT JOIN game_weeks     g USING (week_start)
LEFT JOIN practice_weeks p USING (week_start)
ORDER BY w.week_start;


-- ---------------------------------------------------------------- Power BI model (schema pbi)
-- Star schema: facts keyed to dim_date (and dim_opponent). Flags are 0/1 integers so they
-- import cleanly and can be summed in DAX.
CREATE SCHEMA pbi;

CREATE VIEW pbi.fact_game AS
SELECT game_id,
       local_start::date                       AS game_date,
       local_start                             AS game_datetime,
       EXTRACT(hour FROM local_start)::int     AS hour_of_day,
       stage, my_char, opp_char,
       my_char || ' vs ' || opp_char           AS matchup,
       opponent_id, duration_s,
       session_id::int                         AS session_id,
       game_in_session::int                    AS game_in_session,
       opponent_game_number::int               AS opponent_game_number,
       CASE WHEN game_in_session <= 3  THEN '1. Games 1-3'
            WHEN game_in_session <= 9  THEN '2. Games 4-9'
            WHEN game_in_session <= 19 THEN '3. Games 10-19'
            ELSE '4. Games 20+' END            AS session_part,
       CASE WHEN opponent_game_number = 1  THEN '1. First game'
            WHEN opponent_game_number = 2  THEN '2. Second'
            WHEN opponent_game_number <= 5 THEN '3. Third to fifth'
            ELSE '4. Sixth or later' END       AS opponent_familiarity,
       CASE WHEN grab_attempts = 0 THEN '5. No grabs tried'
            WHEN grabs_landed < 0.4 * grab_attempts THEN '1. Under 40%'
            WHEN grabs_landed < 0.6 * grab_attempts THEN '2. 40-59%'
            WHEN grabs_landed < 0.8 * grab_attempts THEN '3. 60-79%'
            ELSE '4. 80%+' END                 AS grab_success_band,
       CASE WHEN wavedashes < 8  * duration_s / 60 THEN '1. Under 8'
            WHEN wavedashes < 11 * duration_s / 60 THEN '2. 8 to 11'
            WHEN wavedashes < 14 * duration_s / 60 THEN '3. 11 to 14'
            ELSE '4. 14 or more' END           AS wavedash_band,
       won::int                                AS won_flag,
       CASE WHEN won THEN 'Win' ELSE 'Loss' END AS result,
       l_cancel_rate                           AS l_cancel_rate_game,
       neutral_win_ratio                       AS neutral_win_ratio_game,
       took_first_stock::int                   AS took_first_stock_flag,
       ended_by_quit::int                      AS ended_by_quit_flag,
       (quitter = 'opp')::int                  AS opp_quit_flag,
       stocks_remaining, kills, deaths_to_opponent, my_self_destructs,
       damage_dealt, damage_taken, openings, opp_openings,
       neutral_wins, opp_neutral_wins, counter_hits, trades,
       l_cancel_success, l_cancel_fail, button_presses_per_min,
       wavedashes, wavelands, airdodges, rolls, spotdodges, ledge_grabs,
       techs_in_place, tech_rolls, wall_techs, missed_techs,
       grab_attempts, grabs_landed
FROM my_games;

CREATE VIEW pbi.fact_stock AS
SELECT s.game_id,
       CASE WHEN s.victim_is_me THEN 'Me' ELSE 'Opponent' END   AS victim,
       s.stock_number, s.percent_at_death, s.stock_duration_s,
       s.killed_by,
       CASE WHEN s.kill_move IS NULL THEN 'Self-destruct'
            WHEN s.kill_move LIKE 'move\_%' OR s.kill_move IN ('Misc', 'Unknown')
              THEN 'Other / unknown'      -- the replay gives no usable move name
            ELSE s.kill_move END                               AS kill_move
FROM stocks s
JOIN games g ON g.game_id = s.game_id AND g.is_valid;

-- one row per day with unranked games
CREATE VIEW pbi.fact_practice AS
SELECT practice_date,
       COUNT(*)::int                     AS sessions,
       SUM(games)::int                   AS games,
       SUM(wins)::int                    AS wins,
       ROUND(SUM(session_minutes), 1)    AS session_minutes,
       ROUND(SUM(game_minutes), 1)       AS game_minutes,
       MIN(session_start)::timestamp(0)  AS first_start,
       MAX(session_end)::timestamp(0)    AS last_end,
       CASE WHEN SUM(session_minutes) < 30  THEN '1. Under 30 min'
            WHEN SUM(session_minutes) < 60  THEN '2. 30-60 min'
            WHEN SUM(session_minutes) < 120 THEN '3. 1-2 hours'
            ELSE '4. 2+ hours' END       AS day_length
FROM v_unranked_sessions
GROUP BY practice_date;

-- every replay, including excluded ones, for the Data Quality page
CREATE VIEW pbi.fact_replay AS
SELECT game_id, file_name,
       (start_at AT TIME ZONE :'tz')::date      AS replay_date,
       is_valid::int                            AS is_valid_flag,
       COALESCE(invalid_reason, 'valid')        AS status,
       rollback_frames,
       COALESCE(ended_by_quit, false)::int      AS ended_by_quit_flag
FROM games;

CREATE VIEW pbi.dim_date AS
WITH bounds AS (
  SELECT LEAST(MIN(d), current_date) AS lo, GREATEST(MAX(d), current_date) AS hi
  FROM (
    SELECT (start_at AT TIME ZONE :'tz')::date AS d FROM games
  ) all_dates
)
SELECT d::date                                  AS date,
       EXTRACT(year FROM d)::int                AS year,
       EXTRACT(month FROM d)::int               AS month_num,
       to_char(d, 'Mon YYYY')                   AS month_name,
       date_trunc('month', d)::date             AS month_start,
       date_trunc('week', d)::date              AS week_start,
       EXTRACT(isodow FROM d)::int              AS weekday_num,
       to_char(d, 'Dy')                         AS weekday_name
FROM bounds, generate_series(bounds.lo, bounds.hi, INTERVAL '1 day') AS d;

CREATE VIEW pbi.dim_opponent AS
SELECT opponent_id,
       mode() WITHIN GROUP (ORDER BY opp_char) AS main_character,
       COUNT(*)                                 AS games_played,
       SUM(won::int)                            AS my_wins,
       MIN(local_start)::date                   AS first_played,
       MAX(local_start)::date                   AS last_played
FROM my_games
GROUP BY opponent_id;
