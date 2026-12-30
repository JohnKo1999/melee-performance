# Melee Performance Reporting Suite

A weekly reporting system for competitive Super Smash Bros. Melee, built the way a BI team
would build one: **multiple data sources → PostgreSQL → automated quality checks →
a documented metric library → a Power BI dashboard and a weekly Excel report.**

The data is my own netplay games (Slippi replay files) plus a hand-kept practice log and
ranked-rating history. The question behind it: *am I improving, where am I losing, and
which habits I control actually differ between wins and losses?*

```
 Slippi replays (.slp) ─┐
                        ├─► pipeline/ ──► PostgreSQL ──► QA gate ──► exports/*.csv ──► Power BI (4 pages)
 practice_log.xlsx ─────┘   parse +       tables +       20 checks;                 └─► weekly_report.xlsx
 (practice + rating)        clean         metric views   errors block publishing
```

## Findings so far

4,302 Marth games, January 2025 to December 2026 (95% intervals in brackets).

- **Who I play matters most.** I win 90% of unranked games (2,933; 89–91%) and 56% of direct
  games (1,369; 54–59%). The overall 79% mostly reflects that mix, so read each mode separately.
- **Weakest common matchups in direct games:** Captain Falcon 49% (221 games; 42–55%) and Fox
  54% (526; 50–58%). I win 64% against Falco (372; 59–69%).
- **Long sessions cost less than they appear to.** Unranked win rate goes from 93% in games 1–3
  to 89% from game 10 on. In direct games it is 63% and 56%, but those intervals overlap.
- **Grab success goes with winning more than any other habit measured**, followed by wavedashing,
  after accounting for match mode, matchup and stage. L-cancel rate has only a weak link. These
  are associations, not proof of cause.

The full reasoning on match mode is in
[this memo](reports/memos/2026-12-29_direct_vs_unranked.md).

![Overview page](powerbi/screenshots/1_overview.png)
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

One command runs all 7 steps: parse replays → read the practice log → load PostgreSQL →
QA checks → publish exports → regenerate Power Query scripts → build the Excel report.
`config.json` (git-ignored) holds your replay folders, one or more connect codes, and the
character to count; games on other characters are logged but left out of every metric. Only new
or changed replays are parsed, so weekly runs are fast. Database connection
comes from `--db` or the standard `PGHOST` / `PGUSER` / `PGPASSWORD` variables.

Then open `powerbi/melee_reporting.pbip` in Power BI Desktop and click **Refresh**. See
[`powerbi/README.md`](powerbi/README.md).

## What's in the repo

| Path | Contents |
|---|---|
| `refresh.py` | The weekly refresh, including the QA gate |
| `pipeline/slp.py` | `.slp` replay parser (standard library only) |
| `pipeline/build_dataset.py` | Stats per game, player and stock; cleaning rules; opponent anonymisation |
| `pipeline/inputs.py` | Reads and validates the hand-entered practice log |
| `inputs/practice_log.xlsx` | Practice and rating input workbook (dropdowns, validation) |
| `sql/01_schema.sql` | Tables and load |
| `sql/02_views.sql` | Reusable metric views: `my_games`, `v_weekly`, and the `pbi` star schema |
| `sql/03_qa_checks.sql` | 20 automated data-quality checks → `dq_results` |
| `sql/04_export.sql` | Publishes the Power BI tables |
| `powerbi/` | Generated Power BI project (model + 4 pages), its Power Query scripts, 59 DAX measures, theme and wireframes |
| `reports/weekly_report.xlsx` | Weekly report: pick a week, everything recalculates |
| `reports/memos/` | Ad-hoc analyses (template included) |
| `analysis/` | Ad-hoc SQL and a logistic-regression model of habits vs. winning |
| `reconciliation/` | Script that compares my stats with Slippi's own library, and its results |
| `docs/` | Requirements, metrics dictionary, reconciliation results, changelog |

## How the data is kept trustworthy

**Cleaning rules (in the parser):** netplay rollback frames de-duplicated (last copy wins) ·
Ice Climbers' Nana excluded · non-1v1, CPU, under-30-second, crashed and duplicate replays
excluded · quit-outs kept but flagged with the quitter's stock lead. Every rule that fires is
written to `validation_log`.

**QA checks (in the database), after every load.** Examples:

| Check | Severity |
|---|---|
| Each valid game has exactly one winner and two player rows | error |
| Deaths in the stocks table equal the opponent's stocks taken (cross-table reconciliation) | error |
| L-cancel rate is consistent with its own success and attempt counts | error |
| Practice minutes 1–960; one rating per date | error |
| Data freshness under 14 days; under 20% of replays excluded; plausible damage per minute | warning |

An error stops the refresh before anything is published. Warnings are published and shown on
the Data Quality page and in the Excel report.

**Reconciliation:** compared with Slippi's official stats library on 400 random games. Every
stat matches exactly or within 1.5% in total. The first comparison found four errors in my rules,
including 77% of wavedashes being missed; all are fixed and explained in
[`docs/reconciliation.md`](docs/reconciliation.md).

**One definition per metric:** [`docs/metrics_dictionary.md`](docs/metrics_dictionary.md).
Rates are ratios of sums, win rates come with Wilson 95% intervals, and small groups are
hidden rather than shown as misleading 100%s.

## Reading the results honestly

- **Outcome stats vs. habits.** Neutral win ratio and damage per opening describe *how* a
  game was won; they nearly define winning. The Habits page and `analysis/model.py` focus on
  things I control: L-cancelling, rolling, tech choices, grab success.
- **Confounding.** A strong opponent can worsen my execution *and* beat me. Compare
  within a matchup, and treat differences as associations, not proof.
- **Sample size.** Weekly win rates on a few games swing wildly. Read the interval, not the point.

## Privacy

Opponents' names and connect codes never leave the parser: they become stable anonymous IDs,
hashed with a secret key (`.anon_salt`, git-ignored) so they can't be matched to guessed codes. Raw replays are git-ignored. The CSVs in `data/` and `exports/` are safe to
publish.

## Status

v1.2: full replay history loaded; all error-level checks pass, with one warning (128 player rows
above 250% damage per minute, nearly all short, one-sided games). All 59 dashboard
measures and every chart query were run in Power BI Desktop, and the totals match the exports.
Next: a practice log and feedback from a second player. See
[`docs/changelog.md`](docs/changelog.md).
