# Requirements: Melee Performance Reporting Suite

*Version 1.5 · Owner: me · Status: built (see changelog.md)*

## Purpose

Turn two years of replay files into a trustworthy view of how much unranked I played each day,
the results, and the habits behind them. Replace ad-hoc checking of Slippi Launcher
game by game.

## Users and their questions

| User | Questions | Where answered |
|---|---|---|
| **Player** (primary) | How long did I play unranked on each day? Do longer days go worse? | Power BI: Unranked Practice · Excel report, *Unranked by day* sheet |
| **Player** | Am I improving? Which matchups and stages are weakest? Do I get worse late in a session? What kills me? | Power BI: Overview, Matchups & Stages · Weekly Excel report |
| **Player, as coach of themself** | Which controllable habits (L-cancelling, rolling, tech choices) differ between wins and losses? | Power BI: Habits & Execution · `analysis/model.py` |
| **Analyst** (me, maintaining it) | Is the data complete and correct before anyone reads it? | Power BI: Data Quality · QA gate in `refresh.py` |

## Data sources

| Source | Owner | Refresh | Notes |
|---|---|---|---|
| Slippi replay files (`.slp`) | written automatically by Slippi | every game | Netplay rollback, quit-outs, crashes and duplicates must be handled |

## Metrics (v1)

Results: games, record, win rate with 95% interval, rolling 90-day win rate and change ·
Sessions: games per session, win rate by game number in session and by game against the same person · Game flow: first-stock
rate and win rate after it · Neutral and punish (context): neutral win ratio, damage per
opening, openings per kill · Execution and defense (controllable): L-cancel rate, button
presses per minute, wavedashes / rolls / spot dodges per minute, missed-tech rate, grab
success · Stocks: kill moves for and against, percent at death · Unranked time per day.
Full definitions: `metrics_dictionary.md`.

## Deliverables

1. Power BI report, 5 pages: Overview, Unranked Practice, Matchups & Stages, Habits & Execution, Data Quality
2. Weekly Excel report (`reports/weekly_report.xlsx`), selectable week
3. Ad-hoc analysis memos (`reports/memos/`), including at least one anomaly investigation

## Non-functional requirements

- **One command refresh**, under a minute when only new replays need parsing.
- **QA gate:** a failed error-level check blocks publication of exports.
- **Single source of truth:** every metric is defined once (SQL view or DAX measure) and
  documented in the metrics dictionary.
- **Privacy:** opponents' names and connect codes never leave the parser; raw replays are
  not committed to the repository.
- **Honest small samples:** win rates are shown with game counts and confidence intervals;
  monthly, matchup and matchup × stage win rates are hidden under 20 games.

## Out of scope (v1)

Hand-logged practice, ranked rating and reviews by other players ·
Direct games · games where I played a character other than Marth · games without my connect codes ·
Doubles · tournament bracket data (start.gg) · frame-level visualisations (hit locations,
positions) · real-time updates during play.

## Acceptance checks

- [x] Refresh runs end to end on the full replay history
- [x] All error-level QA checks pass; warnings explained in the README
- [x] Daily unranked time covers the full history without manual entry
- [x] Stats reconciled against Slippi's own library (`reconciliation.md`), with differences explained
- [x] Power BI values match the expected table in `powerbi/README.md`
