-- 03_qa_checks.sql: automated data-quality checks
-- Each check writes one row to dq_results with the number of failing rows and up to five
-- example keys. Severity:
--   error   -> the refresh stops before publishing exports (override with --force)
--   warning -> published, but shown on the Data Quality page and in the weekly report

DROP TABLE IF EXISTS dq_results CASCADE;
CREATE TABLE dq_results (
    check_id     text PRIMARY KEY,
    check_name   text NOT NULL,
    severity     text NOT NULL CHECK (severity IN ('error', 'warning')),
    table_name   text NOT NULL,
    failing_rows int  NOT NULL,
    examples     text,
    status       text,
    run_at       timestamptz DEFAULT now()
);

-- helper: first five keys, comma-separated
CREATE OR REPLACE FUNCTION first_five(keys text[]) RETURNS text AS $$
  SELECT array_to_string(keys[1:5], ', ')
$$ LANGUAGE sql IMMUTABLE;


-- ================================================================ replay data
INSERT INTO dq_results (check_id, check_name, severity, table_name, failing_rows, examples)
SELECT 'G01', 'Each valid game has exactly 2 player rows (1 me, 1 opponent)', 'error', 'player_games',
       COUNT(*), first_five(array_agg(game_id ORDER BY game_id))
FROM (
  SELECT g.game_id
  FROM games g LEFT JOIN player_games p USING (game_id)
  WHERE g.is_valid
  GROUP BY g.game_id
  HAVING COUNT(p.game_id) <> 2 OR COALESCE(SUM(p.is_me::int), 0) <> 1
) x;

INSERT INTO dq_results (check_id, check_name, severity, table_name, failing_rows, examples)
SELECT 'G02', 'Each valid game has exactly one winner', 'error', 'player_games',
       COUNT(*), first_five(array_agg(game_id ORDER BY game_id))
FROM (
  SELECT game_id FROM player_games p JOIN games g USING (game_id)
  WHERE g.is_valid
  GROUP BY game_id
  HAVING COALESCE(SUM(won::int), 0) <> 1
) x;

INSERT INTO dq_results (check_id, check_name, severity, table_name, failing_rows, examples)
SELECT 'G03', 'Stocks remaining is between 0 and 4', 'error', 'player_games',
       COUNT(*), first_five(array_agg(game_id || '/' || player_id ORDER BY game_id))
FROM player_games WHERE stocks_remaining IS NULL OR stocks_remaining NOT BETWEEN 0 AND 4;

INSERT INTO dq_results (check_id, check_name, severity, table_name, failing_rows, examples)
SELECT 'G04', 'L-cancel rate is between 0 and 1 and equals success / attempts', 'error', 'player_games',
       COUNT(*), first_five(array_agg(game_id || '/' || player_id ORDER BY game_id))
FROM player_games
WHERE l_cancel_rate NOT BETWEEN 0 AND 1
   OR ABS(l_cancel_rate - l_cancel_success::numeric / NULLIF(l_cancel_success + l_cancel_fail, 0)) > 0.001
   OR (l_cancel_rate IS NULL) <> (l_cancel_success + l_cancel_fail = 0);

INSERT INTO dq_results (check_id, check_name, severity, table_name, failing_rows, examples)
SELECT 'G05', 'Deaths in the stocks table match the opponent''s stocks taken (cross-table reconciliation)',
       'error', 'stocks',
       COUNT(*), first_five(array_agg(game_id ORDER BY game_id))
FROM (
  SELECT p.game_id
  FROM player_games p
  JOIN games g ON g.game_id = p.game_id AND g.is_valid
  LEFT JOIN stocks s ON s.game_id = p.game_id AND s.victim_is_me = p.is_me
  GROUP BY p.game_id, p.player_id, p.is_me
  HAVING COUNT(s.game_id) <> (SELECT o.stocks_taken FROM player_games o
                              WHERE o.game_id = p.game_id AND o.is_me <> p.is_me)
) x;

INSERT INTO dq_results (check_id, check_name, severity, table_name, failing_rows, examples)
SELECT 'G06', 'A player loses at most 4 stocks per game', 'error', 'stocks',
       COUNT(*), first_five(array_agg(game_id ORDER BY game_id))
FROM (SELECT game_id FROM stocks GROUP BY game_id, victim_is_me HAVING COUNT(*) > 4) x;

INSERT INTO dq_results (check_id, check_name, severity, table_name, failing_rows, examples)
SELECT 'G07', 'Winner has stocks left unless the game ended by quit-out or timeout', 'error', 'player_games',
       COUNT(*), first_five(array_agg(p.game_id ORDER BY p.game_id))
FROM player_games p JOIN games g USING (game_id)
WHERE g.is_valid AND p.won AND p.stocks_remaining = 0
  AND NOT g.ended_by_quit AND g.end_method <> 'time';

INSERT INTO dq_results (check_id, check_name, severity, table_name, failing_rows, examples)
SELECT 'G08', 'No duplicate games (same start time and opponent) among valid games', 'error', 'games',
       COUNT(*), first_five(array_agg(game_id ORDER BY game_id))
FROM (
  SELECT g.game_id,
         COUNT(*) OVER (PARTITION BY g.start_at, p.opponent_id) AS n
  FROM games g JOIN player_games p ON p.game_id = g.game_id AND p.is_me
  WHERE g.is_valid
) x WHERE n > 1;

INSERT INTO dq_results (check_id, check_name, severity, table_name, failing_rows, examples)
SELECT 'G09', 'Percent at death is between 0 and 999', 'warning', 'stocks',
       COUNT(*), first_five(array_agg(game_id ORDER BY game_id))
FROM stocks WHERE percent_at_death IS NULL OR percent_at_death NOT BETWEEN 0 AND 999;

INSERT INTO dq_results (check_id, check_name, severity, table_name, failing_rows, examples)
SELECT 'G10', 'Valid games last 30 s to 8 min (longer means a timeout or a timer setting)', 'warning', 'games',
       COUNT(*), first_five(array_agg(game_id ORDER BY game_id))
FROM games WHERE is_valid AND (duration_s IS NULL OR duration_s NOT BETWEEN 30 AND 480);

INSERT INTO dq_results (check_id, check_name, severity, table_name, failing_rows, examples)
SELECT 'G11', 'Damage dealt per minute is plausible (under 250%)', 'warning', 'player_games',
       COUNT(*), first_five(array_agg(p.game_id || '/' || p.player_id ORDER BY p.game_id))
FROM player_games p JOIN games g USING (game_id)
WHERE g.is_valid AND p.damage_dealt / NULLIF(g.duration_s / 60, 0) > 250;

INSERT INTO dq_results (check_id, check_name, severity, table_name, failing_rows, examples)
SELECT 'G12', 'Under 20% of in-scope replays excluded by cleaning rules', 'warning', 'games',
       CASE WHEN AVG((NOT is_valid)::int) > 0.2 THEN SUM((NOT is_valid)::int) ELSE 0 END,
       string_agg(DISTINCT invalid_reason, ', ')
FROM games       -- out of scope by design: doubles, other people's games, my other characters,
                 -- direct games
WHERE invalid_reason IS NULL
   OR invalid_reason NOT IN ('not_1v1_humans', 'me_not_in_game', 'other_character', 'not_unranked');

INSERT INTO dq_results (check_id, check_name, severity, table_name, failing_rows, examples)
SELECT 'G13', 'Data is fresh: latest valid game is under 14 days old', 'warning', 'games',
       CASE WHEN MAX(start_at) < now() - INTERVAL '14 days' OR MAX(start_at) IS NULL THEN 1 ELSE 0 END,
       'latest game: ' || COALESCE(MAX(start_at)::date::text, 'none')
FROM games WHERE is_valid;

INSERT INTO dq_results (check_id, check_name, severity, table_name, failing_rows, examples)
SELECT 'G14', 'Only unranked games are counted', 'error', 'games',
       COUNT(*), first_five(array_agg(game_id ORDER BY game_id))
FROM games WHERE is_valid AND match_mode IS DISTINCT FROM 'unranked';


-- ================================================================ unranked practice time
INSERT INTO dq_results (check_id, check_name, severity, table_name, failing_rows, examples)
SELECT 'P01', 'Unranked time per day is above 0 and at most 24 hours', 'error', 'fact_practice',
       COUNT(*), first_five(array_agg(practice_date::text ORDER BY practice_date))
FROM pbi.fact_practice
WHERE session_minutes IS NULL OR session_minutes <= 0 OR session_minutes > 1440;

INSERT INTO dq_results (check_id, check_name, severity, table_name, failing_rows, examples)
SELECT 'P02', 'Time in games never exceeds session time', 'error', 'fact_practice',
       COUNT(*), first_five(array_agg(practice_date::text ORDER BY practice_date))
FROM pbi.fact_practice WHERE game_minutes > session_minutes + 0.1;

INSERT INTO dq_results (check_id, check_name, severity, table_name, failing_rows, examples)
SELECT 'P03', 'Daily unranked games add up to the unranked games in the game table', 'error', 'fact_practice',
       ABS(daily.n - total.n)::int, daily.n || ' daily vs ' || total.n || ' in game table'
FROM (SELECT COALESCE(SUM(games), 0) AS n FROM pbi.fact_practice) daily,
     (SELECT COUNT(*) AS n FROM games WHERE is_valid) total;


-- ================================================================ status + summary
UPDATE dq_results
SET status = CASE WHEN failing_rows = 0 THEN 'pass'
                  WHEN severity = 'error' THEN 'fail'
                  ELSE 'warn' END;

CREATE VIEW pbi.dq_results AS
SELECT check_id, check_name, severity, table_name, failing_rows, examples, status,
       (status = 'pass')::int AS passed_flag,
       CASE status WHEN 'pass' THEN 0 WHEN 'warn' THEN 1 ELSE 2 END AS status_rank,
       date_trunc('second', run_at AT TIME ZONE :'tz') AS run_at
FROM dq_results;

SELECT check_id, status, failing_rows, check_name
FROM dq_results
ORDER BY CASE status WHEN 'fail' THEN 0 WHEN 'warn' THEN 1 ELSE 2 END, check_id;
