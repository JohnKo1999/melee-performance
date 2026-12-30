# Metrics dictionary

One definition per metric. Every report (Power BI, Excel, SQL) uses these. When a
definition changes, update this file **and** `changelog.md` in the same commit.

**Conventions**
- **Ratio of sums, not average of ratios.** A rate across games is total numerator ÷ total
  denominator, so a game with 2 L-cancel attempts doesn't count as much as one with 40.
- **"Me" vs. "opponent":** stats are per player per game; `opp_` columns are the opponent's
  value in the same game.
- **Valid games only:** every metric except the Data Quality group uses games that passed
  the cleaning rules (`games.is_valid`). With `character` set in `config.json` (currently
  Marth), games where I played anyone else are out of scope (`other_character`).
- **Kind:** *Result* = outcome; *Context* = describes how a game was won and is close to the
  outcome itself, so don't treat it as a cause; *Controllable* = a habit you can change;
  *Quality* = about the data, not the play.

## Results

| Metric | Definition | Formula | Source | Kind |
|---|---|---|---|---|
| Games | Valid 1v1 **unranked** games on Marth. Direct games are marked `not_unranked` when the database loads and reach no metric | `COUNTROWS(fact_game)` | `my_games` | Result |
| Win rate | Share of games won | wins ÷ games | `my_games.won` | Result |
| Win rate 95% CI | Wilson score interval for the win rate | see `wilson_low/high` in `sql/02_views.sql` | | Result |
| Win rate (min games) | Win rate, blank under 20 games: at my average, 20 games hold only 2 losses | `IF(games >= 20, win rate)` | | Result |
| Win rate last 90 days | Win rate in the 90 days ending on the **latest game** (not today) | `DATESINPERIOD` | | Result |
| Win rate change | Last 90 days minus the 90 days before | | | Result |
| Record | "wins–losses" | | | Result |
| Opponent quit-outs | Games the opponent ended with L+R+A+Start; counted as my win | `SUM(opp_quit_flag)` | `games.quitter` | Result |

**Winner rule:** the game's own placement data; for a quit-out, the player who did not quit;
for a timeout or an older replay, most stocks remaining, then lower percent.

## Sessions and game flow

| Metric | Definition | Formula | Kind |
|---|---|---|---|
| Session | Consecutive unranked games with no break over 30 minutes between one ending and the next starting | `LAG` + running `SUM` in `my_games` | Context |
| Game in session | 1 for the first game of a session, 2 for the next… (grouped 1–3, 4–9, 10–19, 20+) | `ROW_NUMBER() OVER (PARTITION BY session_id)` | Context |
| Game against the same person | 1 for my first unranked game against an opponent, 2 for the next… (grouped first, second, 3–5, 6+) | `ROW_NUMBER() OVER (PARTITION BY opponent_id)` | Context |
| Games per session | games ÷ distinct sessions | | Context |
| First stock rate | Share of games where the opponent lost the first stock | `took_first_stock` | Context |
| Win rate when taking / losing first stock | Win rate split by who lost the first stock | | Context |

## Neutral and punish (context, not causes)

These follow the rules in Slippi's own stats library (`slippi-js`).

A **conversion (opening)** starts when a player is put into hitstun or grabbed and no punish is
already running on them. It ends when they lose a stock, or 45 frames (0.75 s) after they are
back in control **on the ground** without being hit again. Drifting in the air after hitstun
does not end it.

| Metric | Definition | Formula |
|---|---|---|
| Openings | Conversions I started | count |
| Opening type | *Neutral win*: neither player was being punished. *Counter hit*: I was being punished and reversed it. *Trade*: both conversions started on the same frame | |
| Neutral win ratio | My neutral wins ÷ (mine + opponent's) | ratio of sums |
| Damage per opening | Damage I dealt in conversions ÷ my openings | ratio of sums |
| Openings per kill | My openings ÷ my kills | ratio of sums |
| Opp damage per opening, opp openings per kill | The same, for the opponent | ratio of sums |

## Execution and defense (controllable)

| Metric | Definition | Formula |
|---|---|---|
| L-cancel rate | Successful L-cancels ÷ attempts, using the game's own L-cancel flag (one per aerial landing). Landings that slide off an edge skip the lag and are not counted as misses | ratio of sums |
| Button presses per min | New presses of A, B, X, Y, Z, L, R per minute of play (D-pad and Start excluded; stick movement not counted) | duration-weighted |
| Wavedashes per min | Special landing with a jumpsquat in the previous 15 frames, unless the player spent 5+ frames rising to a platform. Frame-perfect wavedashes show no airdodge frame, so none is required | count ÷ minutes |
| Wavelands | Special landing out of an airdodge or jump with no jumpsquat in the previous 15 frames, or after a jump that rose to a platform. Long airdodges that happen to land are not counted (not on the dashboard; in `player_games`) | count |
| Rolls / spot dodges per min | Entries into roll / spot-dodge states | count ÷ minutes |
| Missed tech rate | Missed techs ÷ (missed + techs in place + tech rolls + wall techs) | ratio of sums |
| Grab success rate | Opponent entering a grabbed state ÷ my grab attempts (standing + dash grab) | ratio of sums |

## Stocks

| Metric | Definition |
|---|---|
| Death | A stock lost (stock count drops) |
| Kill | An opponent death while my conversion on them is still running; otherwise counted as a self-destruct |
| Kill move | The attacker's last landed move at the final hit before the death. *Other / unknown* groups the few deaths where the replay gives no usable move name |
| Percent at death | Victim's percent on the frame before the stock was lost |
| Share of my deaths | Deaths to a move ÷ all my deaths in the current filter |
| Stock duration | Seconds from the previous stock loss (or game start) to this one |

## Unranked practice

Worked out from replay timestamps, so it covers the full history with nothing logged by hand.

| Metric | Definition |
|---|---|
| Unranked session | The same session as above. Direct games are ignored, so a long stretch of them ends it |
| Unranked minutes | First game's start to last game's end, added up over the day's sessions. Includes queueing and short breaks |
| Practice day | A day with at least one unranked session. A session that passes midnight counts for the day it started |
| Time in game share | Minutes spent inside games ÷ unranked minutes |
| Minutes per practice day | Unranked minutes ÷ practice days (days without unranked are left out) |

**Limits:** Marth games only, like every other metric. Solo practice, warm-ups and time queueing
before the first game leave no replay, so true practice time is somewhat higher. A day with one
game shows only that game's length. The 30-minute rule is a choice, but not a sensitive one: with
15 minutes the total is 136 hours, with 30 it is 142, and with 60 it is 146.

## Data quality

| Metric | Definition |
|---|---|
| Replays | All `.slp` files found, after de-duplication |
| Valid replay share | Valid games ÷ replays. Low by design: doubles, other people's games and my other characters are out of scope |
| Rollback frames removed | Duplicate netplay frames dropped (the last copy of each frame is kept) |
| Checks passed / warning / failing | Results of `sql/03_qa_checks.sql`; failing = error-level check with failing rows |
| Data status | "All checks passed", "Published with N warning(s)" or "QA errors" |

## Known limitations

- These are **my own implementations** of Slippi's stats. On 400 random games they match
  Slippi's library exactly or within 1.5% in total: see `reconciliation.md`.
- A slow slide off an edge is treated as an edge cancel, where Slippi counts some as misses
  (under 1% of missed L-cancels).
- Character and stage are taken from the start of the game; a Sheik ↔ Zelda transformation
  mid-game isn't tracked.
- Session boundaries use a fixed 30-minute gap.
