-- 01_schema.sql: tables + load from data/*.csv
-- Run from the project root (refresh.py does this for you).

DROP SCHEMA IF EXISTS pbi CASCADE;
DROP VIEW  IF EXISTS v_weekly, my_games CASCADE;
DROP TABLE IF EXISTS dq_results, stocks, player_games, validation_log, games,
                     practice_log, rating_history, input_issues CASCADE;

-- ---------------------------------------------------------------- replay data
CREATE TABLE games (
    game_id            text PRIMARY KEY,         -- first 12 hex chars of the file's SHA-1
    file_name          text NOT NULL,
    start_at           timestamptz,
    stage              text,
    duration_s         numeric(6,1),
    match_mode         text,                     -- ranked / unranked / direct
    game_number        int,                      -- game within the Slippi match (set)
    replay_version     text,
    rollback_frames    int,                      -- duplicate netplay frames removed
    end_method         text,                     -- game / time / no_contest
    ended_by_quit      boolean,
    quitter            text,                     -- 'me' / 'opp' when someone pressed LRAS
    quitter_stock_lead int,                      -- quitter's stocks minus opponent's at the quit
    is_valid           boolean NOT NULL,
    invalid_reason     text
);

CREATE TABLE player_games (
    game_id                text REFERENCES games,
    is_me                  boolean NOT NULL,
    player_id              text NOT NULL,        -- 'me' or anonymised opp_xxxxxxxx
    opponent_id            text NOT NULL,
    character              text,
    opp_character          text,
    won                    boolean,
    stocks_remaining       int,
    stocks_taken           int,
    kills                  int,                  -- opponent deaths within 4 s of my hit
    opp_self_destructs     int,
    took_first_stock       boolean,
    damage_dealt           numeric(7,1),
    openings               int,                  -- conversions started
    neutral_wins           int,
    counter_hits           int,
    trades                 int,
    neutral_win_ratio      numeric(4,3),
    damage_per_opening     numeric(6,1),
    openings_per_kill      numeric(6,2),
    l_cancel_success       int,
    l_cancel_fail          int,
    l_cancel_rate          numeric(4,3),
    button_presses_per_min numeric(6,1),
    wavedashes             int,
    wavelands              int,
    airdodges              int,
    rolls                  int,
    spotdodges             int,
    ledge_grabs            int,
    techs_in_place         int,
    tech_rolls             int,
    wall_techs             int,
    missed_techs           int,
    grab_attempts          int,
    grabs_landed           int,
    PRIMARY KEY (game_id, player_id)
);

CREATE TABLE stocks (
    game_id           text REFERENCES games,
    victim_is_me      boolean,
    stock_number      int,                       -- stock that was lost (4 = first stock)
    death_frame       int,
    percent_at_death  numeric(6,1),
    stock_duration_s  numeric(6,1),
    killed_by         text,                      -- opponent / self_destruct
    kill_move         text,
    PRIMARY KEY (game_id, death_frame, victim_is_me)
);

CREATE TABLE validation_log (
    game_id   text,
    file_name text,
    rule      text,
    detail    text
);

-- ---------------------------------------------------------------- hand-entered data
CREATE TABLE practice_log (
    entry_date date NOT NULL,
    minutes    int,
    focus      text,
    notes      text
);

CREATE TABLE rating_history (
    snapshot_date date NOT NULL,
    rating        numeric(6,1),
    rank_tier     text,
    notes         text
);

CREATE TABLE input_issues (                    -- rows of practice_log.xlsx that could not be read
    source_sheet text,
    excel_row    int,
    problem      text,
    raw_values   text
);

\copy games          FROM 'data/games.csv'          WITH (FORMAT csv, HEADER true)
\copy player_games   FROM 'data/player_games.csv'   WITH (FORMAT csv, HEADER true)
\copy stocks         FROM 'data/stocks.csv'         WITH (FORMAT csv, HEADER true)
\copy validation_log FROM 'data/validation_log.csv' WITH (FORMAT csv, HEADER true)
\copy practice_log   FROM 'data/practice_log.csv'   WITH (FORMAT csv, HEADER true)
\copy rating_history FROM 'data/rating_history.csv' WITH (FORMAT csv, HEADER true)
\copy input_issues   FROM 'data/input_issues.csv'   WITH (FORMAT csv, HEADER true)
