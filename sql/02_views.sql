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
-- One row per valid game from my point of view, with the opponent's stats alongside
-- and session fields (a new session starts after a gap of more than 30 minutes).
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
         CASE WHEN start_at - LAG(start_at) OVER (ORDER BY start_at) <= INTERVAL '30 minutes'
              THEN 0 ELSE 1 END AS new_session
  FROM base
),
sessions AS (
  SELECT *, SUM(new_session) OVER (ORDER BY start_at) AS session_id
  FROM flagged
)
SELECT *, ROW_NUMBER() OVER (PARTITION BY session_id ORDER BY start_at) AS game_in_session
FROM sessions;


-- ---------------------------------------------------------------- v_weekly
-- One row per week (Monday start): games, results, execution, practice, rating.
-- Weeks with practice but no games (or the reverse) still appear.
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
  SELECT date_trunc('week', entry_date)::date AS week_start, SUM(minutes) AS practice_minutes
  FROM practice_log GROUP BY 1
),
rating_weeks AS (
  SELECT DISTINCT ON (date_trunc('week', snapshot_date))
         date_trunc('week', snapshot_date)::date AS week_start,
         rating AS end_of_week_rating
  FROM rating_history
  ORDER BY date_trunc('week', snapshot_date), snapshot_date DESC
),
weeks AS (
  SELECT week_start FROM game_weeks
  UNION SELECT week_start FROM practice_weeks
  UNION SELECT week_start FROM rating_weeks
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
       COALESCE(p.practice_minutes, 0)                         AS practice_minutes,
       r.end_of_week_rating
FROM weeks w
LEFT JOIN game_weeks     g USING (week_start)
LEFT JOIN practice_weeks p USING (week_start)
LEFT JOIN rating_weeks   r USING (week_start)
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
       opponent_id, match_mode, duration_s,
       session_id::int                         AS session_id,
       game_in_session::int                    AS game_in_session,
       CASE WHEN game_in_session >= 10 THEN '10+'
            ELSE LPAD(game_in_session::text, 2, '0') END AS game_in_session_bucket,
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
       COALESCE(s.kill_move, 'Self-destruct')                  AS kill_move
FROM stocks s
JOIN games g ON g.game_id = s.game_id AND g.is_valid;

CREATE VIEW pbi.fact_practice AS
SELECT entry_date, minutes, focus, notes FROM practice_log;

CREATE VIEW pbi.fact_rating AS
SELECT snapshot_date, rating, rank_tier FROM rating_history;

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
    UNION ALL SELECT entry_date FROM practice_log
    UNION ALL SELECT snapshot_date FROM rating_history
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
