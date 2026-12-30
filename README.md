# Melee Performance Reporting Suite

A reporting system for competitive Super Smash Bros. Melee, built the way a BI team would build
one: **9,000+ raw replay files → PostgreSQL → automated quality checks → a documented metric
library → a Power BI dashboard and an Excel report.**

The data is two years of my own **unranked** netplay games (Slippi replay files); direct games and
other characters are left out. Nothing is entered by hand:
even practice time is reconstructed from replay timestamps. The questions behind it: *how much
unranked did I play each day, where am I losing, and which habits I control actually differ
between wins and losses?*

```
 Slippi replays (.slp) ──► pipeline/ ──► PostgreSQL ──► QA gate ──► exports/*.csv ──► Power BI (5 pages)
                           parse +       tables +       17 checks;                └─► weekly_report.xlsx
                           clean         metric views   errors block publishing
```

## Findings so far

2,933 unranked Marth games, January 2025 to December 2026: 2,648 wins, 285 losses, a 90.3% win rate
(95% intervals in brackets).

- **142 hours of unranked over 146 days**, in 189 sessions. A typical day is 48 minutes; the
  longest was 5 hours 39 minutes. About 82% of that time was spent in games, the rest between them.
- **Rematches are where I lose.** I win 93% of first games against someone (91–94%), but 84% from
  the sixth game on (81–86%). Partly the people I keep playing are stronger, but my win rate also
  falls against those same people, from 91% in the first two games to 84%.
- **Long sessions look tiring, but rematches explain much of it.** Win rate slips from 93% in games
  1–3 to 88% from game 20 on. Once rematches are accounted for, the link is no longer clear.
- **Sheik is my steadiest weak matchup:** 84% over 229 games against 76 people (79–88%). Donkey Kong
  is lower at 74% (87 games; 63–82%), but nearly half those losses are to one person. Falco is my
  best common matchup at 95% (600; 93–97%).
- **Stage makes no clear difference.** All six legal stages fall between 89% and 92%.
- **Two habits stand out in wins: landing grabs and wavedashing.** I win 97% of games where 80%+ of
  my grabs connect and 70% where under 40% do. L-cancel rate shows no clear link, and against Fox alone neither does wavedashing. These are
  associations, not proof of cause: stronger opponents make both harder.
- **My win rate dipped in the first half of 2026, and the reason is unclear:** 87% against 91% the
  rest of the time. Matchups, stages and rematches don't explain it. It could be variance or stronger
  opponents, but replays hold no opponent ratings: see
  [this memo](reports/memos/2026-12-29_early_2026_dip.md).

![Overview page](powerbi/screenshots/1_overview.png)
![Unranked practice page](powerbi/screenshots/5_practice.png)
![Matchups and stages page](powerbi/screenshots/2_matchups.png)

More pages: [Habits & Execution](powerbi/screenshots/3_habits.png) ·
[Data Quality](powerbi/screenshots/4_data_quality.png)

## Run it

```bash
pip install -r requirements.txt          # pandas, numpy, openpyxl, statsmodels, matplotlib
createdb melee                           # PostgreSQL 13+
python powerbi/build_pbip.py --path-only # once per computer: tells Power BI where exports/ is
copy config.example.json config.json      # then edit: replay folders, connect codes, character
python refresh.py
```

One command runs all 6 steps: parse replays → load PostgreSQL →
QA checks → publish exports → regenerate Power Query scripts → build the Excel report.
`config.json` (git-ignored) holds your replay folders, one or more connect codes, and the
character to count. Direct games and games on other characters are logged but left out of every metric. Only new
or changed replays are parsed, so later runs take seconds. Set `tz` to your own time zone: it
decides which day a game belongs to. `db` is a database name or a `postgresql://` URL; the standard
`PGHOST` / `PGUSER` / `PGPASSWORD` variables also work.

Then open `powerbi/melee_reporting.pbip` in Power BI Desktop and click **Refresh**. See
[`powerbi/README.md`](powerbi/README.md).

## What's in the repo

| Path | Contents |
|---|---|
| `refresh.py` | The refresh, including the QA gate |
| `pipeline/slp.py` | `.slp` replay parser (standard library only) |
| `pipeline/build_dataset.py` | Stats per game, player and stock; cleaning rules; opponent anonymisation |
| `sql/01_schema.sql` | Tables and load |
| `sql/02_views.sql` | Reusable metric views: `my_games`, `v_unranked_sessions`, `v_weekly`, and the `pbi` star schema |
| `sql/03_qa_checks.sql` | 17 automated data-quality checks → `dq_results` |
| `sql/04_export.sql` | Publishes the Power BI tables |
| `powerbi/` | Generated Power BI project (model + 5 pages), its Power Query scripts, 75 DAX measures, theme and wireframes |
| `reports/weekly_report.xlsx` | Pick a week and everything recalculates; also lists unranked time for every day |
| `reports/memos/` | Ad-hoc analyses (template included) |
| `analysis/` | Ad-hoc SQL and a logistic-regression model of habits vs. winning |
| `reconciliation/` | Script that compares my stats with Slippi's own library, and its results |
| `docs/` | Requirements, metrics dictionary, reconciliation results, changelog |

## How the data is kept trustworthy

**Cleaning rules (in the parser):** netplay rollback frames de-duplicated (last copy wins) ·
Ice Climbers' Nana excluded · non-1v1, CPU, under-30-second, crashed and duplicate replays
excluded · direct games excluded · quit-outs kept but flagged with the quitter's stock lead. Every rule that fires is
written to `validation_log`.

**QA checks (in the database), after every load.** Examples:

| Check | Severity |
|---|---|
| Each valid game has exactly one winner and two player rows | error |
| Deaths in the stocks table equal the opponent's stocks taken (cross-table reconciliation) | error |
| L-cancel rate is consistent with its own success and attempt counts | error |
| Unranked time per day is plausible, and daily games add up to the game table | error |
| Data freshness under 14 days; under 20% of in-scope replays excluded; plausible damage per minute | warning |

An error stops the refresh before anything is published. Warnings are published and shown on
the Data Quality page and in the Excel report.

**Reconciliation:** compared with Slippi's official stats library on 400 random Marth games of any mode. Every
stat matches exactly or within 1.5% in total. The first comparison found four errors in my rules,
including 77% of wavedashes being missed; all are fixed and explained in
[`docs/reconciliation.md`](docs/reconciliation.md).

**One definition per metric:** [`docs/metrics_dictionary.md`](docs/metrics_dictionary.md).
Rates are ratios of sums, win rates come with Wilson 95% intervals, and small groups are
hidden rather than shown as misleading 100%s.

## Reading the results honestly

- **Outcome stats vs. habits.** Neutral win ratio and damage per opening describe *how* a
  game was won; they nearly define winning. The Habits page and `analysis/model.py` focus on
  things I control: L-cancelling, wavedashing, rolling, tech choices, grab success.
- **Confounding.** A strong opponent can worsen my execution *and* beat me. Compare
  within a matchup, and treat differences as associations, not proof.
- **Sample size.** Weekly win rates on a few games swing wildly. Read the interval, not the point.

## Privacy

Opponents' names and connect codes never leave the parser: they become stable anonymous IDs,
hashed with a secret key (`.anon_salt`, git-ignored) so they can't be matched to guessed codes.
Raw replays are git-ignored. The CSVs in `data/` and `exports/` are safe to publish.

## Status

v1.5: full replay history loaded; all error-level checks pass, with one warning (113 player rows
above 250% damage per minute, nearly all short, one-sided games). All 75 dashboard measures and
every chart query were run in Power BI Desktop, and the totals match the exports. See
[`docs/changelog.md`](docs/changelog.md).
