# Requirements: Melee Performance Reporting Suite

*Version 1.0 · Owner: me · Status: built (see changelog.md)*

## Purpose

Give a competitive Melee player a weekly, trustworthy view of results and the habits behind
them, so practice time goes where it matters. Replace ad-hoc checking of Slippi Launcher
game by game.

## Users and their questions

| User | Questions | Where answered |
|---|---|---|
| **Player** (primary) | Am I improving? Which matchups and stages are weakest? Do I get worse late in a session? What kills me? | Power BI: Overview, Matchups & Stages · Weekly Excel report |
| **Player, as coach of themself** | Which controllable habits (L-cancelling, rolling, tech choices) differ between wins and losses? | Power BI: Habits & Execution · `analysis/model.py` |
| **Practice partner / second user** *(add when onboarded)* | Same questions for their replays; a shareable one-page weekly summary | Weekly Excel report |
| **Analyst** (me, maintaining it) | Is this week's data complete and correct before anyone reads it? | Power BI: Data Quality · QA gate in `refresh.py` |

## Data sources

| Source | Owner | Refresh | Notes |
|---|---|---|---|
| Slippi replay files (`.slp`) | written automatically by Slippi | every game | Netplay rollback, quit-outs, crashes and duplicates must be handled |
| Practice log (`inputs/practice_log.xlsx`, Practice sheet) | player, by hand | after each session | Validated on entry and again by QA checks |
| Ranked rating (`inputs/practice_log.xlsx`, Rating sheet) | player, by hand | at least weekly | One row per date |

## Metrics (v1)

Results: games, record, win rate with 95% interval, rolling 30-day win rate and change ·
Sessions: games per session, win rate by game number in session · Game flow: first-stock
rate and win rate after it · Neutral and punish (context): neutral win ratio, damage per
opening, openings per kill · Execution and defense (controllable): L-cancel rate, button
presses per minute, wavedashes / rolls / spot dodges per minute, missed-tech rate, grab
success · Stocks: kill moves for and against, percent at death · Practice hours, rating.
Full definitions: `metrics_dictionary.md`.

## Deliverables

1. Power BI report, 4 pages: Overview, Matchups & Stages, Habits & Execution, Data Quality
2. Weekly Excel report (`reports/weekly_report.xlsx`), selectable week
3. Ad-hoc analysis memos (`reports/memos/`), including at least one anomaly investigation

## Non-functional requirements

- **One command refresh**, under a minute for a typical week's replays.
- **QA gate:** a failed error-level check blocks publication of exports.
- **Single source of truth:** every metric is defined once (SQL view or DAX measure) and
  documented in the metrics dictionary.
- **Privacy:** opponents' names and connect codes never leave the parser; raw replays are
  not committed to the repository.
- **Honest small samples:** win rates are shown with game counts and confidence intervals;
  the matchup × stage matrix hides cells under 10 games.

## Out of scope (v1)

Games where I played a character other than Marth · games without my connect codes ·
Doubles · tournament bracket data (start.gg) · frame-level visualisations (hit locations,
positions) · real-time updates during play.

## Acceptance checks

- [x] Refresh runs end to end on the full replay history
- [x] All error-level QA checks pass; warnings explained in the weekly notes
- [x] Stats reconciled against Slippi's own library (`reconciliation.md`), with differences explained
- [x] Power BI values match the expected table in `powerbi/README.md`
- [ ] A second user has reviewed the report and their feedback is logged in `changelog.md`
