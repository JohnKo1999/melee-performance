-- 04_export.sql: publish the Power BI model tables to exports/*.csv
-- Runs only after 03_qa_checks.sql passes (refresh.py enforces this).

\copy (SELECT * FROM pbi.fact_game     ORDER BY game_datetime)     TO 'exports/fact_game.csv'     WITH (FORMAT csv, HEADER true)
\copy (SELECT * FROM pbi.fact_stock    ORDER BY game_id)           TO 'exports/fact_stock.csv'    WITH (FORMAT csv, HEADER true)
\copy (SELECT * FROM pbi.fact_practice ORDER BY entry_date)        TO 'exports/fact_practice.csv' WITH (FORMAT csv, HEADER true)
\copy (SELECT * FROM pbi.fact_rating   ORDER BY snapshot_date)     TO 'exports/fact_rating.csv'   WITH (FORMAT csv, HEADER true)
\copy (SELECT * FROM pbi.fact_replay   ORDER BY replay_date)       TO 'exports/fact_replay.csv'   WITH (FORMAT csv, HEADER true)
\copy (SELECT * FROM pbi.dim_date      ORDER BY date)              TO 'exports/dim_date.csv'      WITH (FORMAT csv, HEADER true)
\copy (SELECT * FROM pbi.dim_opponent  ORDER BY opponent_id)       TO 'exports/dim_opponent.csv'  WITH (FORMAT csv, HEADER true)
\copy (SELECT * FROM pbi.dq_results    ORDER BY check_id)          TO 'exports/dq_results.csv'    WITH (FORMAT csv, HEADER true)
\copy (SELECT * FROM v_weekly          ORDER BY week_start)        TO 'exports/weekly_summary.csv' WITH (FORMAT csv, HEADER true)
