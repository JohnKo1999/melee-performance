# Changelog

Record every change to metric definitions, cleaning rules, QA checks, or report layout.
Newest first.

## v1.5: 2026-12-29
Changed:   Only unranked games count. Direct games are excluded once, when the database loads, and
           new check G14 guards it. Dashboard rebuilt around findings that hold on unranked games:
           added win rate by game against the same person, by grab success and by wavedashing, and
           a weakest-matchups table with intervals; removed the match mode filter and charts, and
           the monthly L-cancel trend. Recent form uses 90 days, and groups under 20 games are
           hidden. The habits model allows for repeat opponents. Memo on direct games replaced.
Why:       The project is about unranked. Several findings came from direct games, and at a 90% win
           rate small groups and 30-day changes are mostly noise.
Impact:    Games 4,302 → 2,933; win rate 79.5% → 90.3%; sessions 254 → 189. Unranked time per day
           did not change. Win rate after losing the first stock no longer counts games where no
           stock was lost.
Verified:  24 deliberate data breaks, including a direct game slipped in: all caught.

## v1.4: 2026-12-29
Changed:   Sessions are now measured from one game's end to the next one's start everywhere;
           `my_games` used start to start. Kill moves with no usable name are grouped as
           *Other / unknown*. Checks G03, G09 and P01 also catch missing values. `tz` can be set in
           `config.json`. Corrected documentation, including the Sheik result missing from the README.
Why:       A full review found two session definitions, raw codes such as `move_60` among the kill
           moves, and a check that let a missing stock count through.
Impact:    Sessions in all modes 256 → 254; 30 games get a new number within their session. 56 of
           23,893 stocks relabelled. Games, results and unranked time did not change.
Verified:  Data broken on purpose in 23 ways, at least once per check: every one was caught. An
           error stopped `refresh.py` and left the published files untouched.

## v1.3: 2026-12-29
Changed:   Unranked practice time per day is worked out from replay timestamps. Added
           `v_unranked_sessions`, an Unranked Practice dashboard page, an *Unranked by day* Excel
           sheet and checks P01–P03. Removed the hand-kept practice and rating log, its seven
           checks, and the plan for reviews by other players.
Why:       The goal is to look back over the whole history, which a log started now can't do.
Impact:    146 practice days, 189 sessions, 142.1 hours. No other metric changed. 16 checks in total.
Verified:  A separate pandas calculation gives the same days, sessions and hours.

## v1.2: 2026-12-29
Changed:   Openings, neutral wins, kills, missed L-cancels, wavedashes and wavelands now follow
           the rules in Slippi's own stats library. Added `reconciliation/compare.py`.
Why:       The first comparison with that library found four errors (see reconciliation.md).
Impact:    Wavedashes per minute 1.8 → 11.0; openings per kill 6.7 → 4.5; damage per opening
           17.4 → 25.4; neutral win ratio 53.9% → 51.2%; L-cancel rate 85.7% → 87.7%. Games, wins
           and losses did not change. Wavedashing now ranks second among habits linked to winning.
Verified:  400 fresh random games match Slippi's library exactly or within 1.5% in total.

## v1.1: 2026-12-29
Changed:   Two connect codes are read as one player; only Marth games count; replays parse in
           parallel and only when new; opponent IDs use a secret key; check G12 ignores
           out-of-scope replays; Power BI project generated in full by `build_pbip.py`.
           Habits model now controls for match mode and groups rare opponents and stages.
Why:       One code missed a second account, other characters mixed different skill levels,
           and unkeyed opponent IDs could be matched to guessed connect codes.
Impact:    Every number: the 5-game sample is replaced by the full history (see README).
           All opponent IDs changed.
Verified:  The original 5 sample games give identical stats before and after. All error-level
           checks pass on 9,380 replays (4,302 valid). All 59 measures and
           44 chart queries run in Power BI Desktop; totals match the exports. That test found and
           fixed two rating measures whose variable names clashed with DAX functions.

## v1.0: initial build

**Pipeline**
- Standard-library `.slp` parser (`pipeline/slp.py`); per-game, per-player and per-stock tables
- Cleaning rules: rollback frames removed (last copy kept), Ice Climbers' Nana dropped,
  non-1v1 / CPU / under-30-second / no-game-end / duplicate replays excluded, quit-outs flagged
- Practice log and ranked rating read from `inputs/practice_log.xlsx`; unreadable rows logged
- Opponent identities anonymised in the parser

**Data model and QA**
- PostgreSQL schema, reusable views (`my_games`, `v_weekly`) and a `pbi` star schema
- 20 automated QA checks (`sql/03_qa_checks.sql`), including a cross-table reconciliation
  of deaths vs. stocks taken; error-level failures block export
- Tested the gate with a deliberately broken practice log: minutes over 960 and a duplicate
  rating date both failed and blocked publishing; a future date, an unknown focus and an
  unreadable date raised warnings

**Reporting**
- Power BI kit: 8 typed Power Query scripts, 52 DAX measures, theme, 4 page wireframes
- Weekly Excel report driven by a week selector (INDEX/MATCH, COUNTIFS, SUMIFS)

**Validation**
- DAX smoke-test values computed independently in pandas; they match the SQL Wilson intervals
- Excel report recalculated with zero formula errors; tested on a two-week dataset

## Template for future entries

```
## v1.x: YYYY-MM-DD
Changed:   what changed (metric / rule / check / page)
Why:       the problem or the request (link the reconciliation row if there is one)
Impact:    which numbers move and by roughly how much
Verified:  how you checked it (smoke test, QA run, reconciliation)
```
