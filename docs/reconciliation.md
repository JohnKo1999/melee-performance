# Reconciliation against Slippi Launcher

**Why:** my stats are my own implementation of Slippi-style metrics. Before anyone trusts
the dashboard, I compare a sample of games against Slippi Launcher's own stats page and
explain every difference.

## Procedure

1. The 20 games below cover several matchups and stages, with two quit-outs and one game
   against Ice Climbers.
2. Open each one in Slippi Launcher → **Stats**.
3. Type its numbers into the yellow cells of `reconciliation.xlsx`.
4. **Tolerance:** winner and kills must match exactly, and L-cancel rate after rounding.
   Damage, neutral wins, damage per opening and openings per kill may differ by up to 10%, because the
   conversion logic is a reimplementation. Anything outside tolerance gets a row in the
   *Differences* table.
5. Fix bugs, or document intended definition differences in `metrics_dictionary.md`, and
   log the change in `changelog.md`.

## Sample

**Status: not started.** The games are chosen and this project's values are filled in; Slippi
Launcher's values still have to be typed into [`reconciliation.xlsx`](reconciliation.xlsx).

| # | File | Opponent | Stage | Notes |
|---|---|---|---|---|
| 1 | `Game_20250209T174432.slp` | Luigi | Final Destination |  |
| 2 | `Game_20250228T104211.slp` | Ice Climbers | Fountain of Dreams |  |
| 3 | `Game_20250329T120158.slp` | Yoshi | Battlefield |  |
| 4 | `Game_20250508T152542.slp` | Link | Final Destination | quit-out |
| 5 | `Game_20250714T211005.slp` | Pikachu | Dream Land |  |
| 6 | `Game_20251111T001705.slp` | Marth | Final Destination |  |
| 7 | `Game_20251111T224251.slp` | Peach | Dream Land |  |
| 8 | `Game_20260206T215346.slp` | Sheik | Yoshi's Story | quit-out |
| 9 | `Game_20260414T214350.slp` | Dr. Mario | Fountain of Dreams |  |
| 10 | `Game_20260421T172439.slp` | Sheik | Fountain of Dreams |  |
| 11 | `Game_20260704T000051.slp` | Young Link | Fountain of Dreams |  |
| 12 | `Game_20260804T111917.slp` | Fox | Battlefield |  |
| 13 | `Game_20260925T144436.slp` | Donkey Kong | Battlefield |  |
| 14 | `Game_20261014T113040.slp` | Ice Climbers | Pokémon Stadium |  |
| 15 | `Game_20261111T150009.slp` | Captain Falcon | Fountain of Dreams |  |
| 16 | `Game_20261214T220354.slp` | Mr. Game & Watch | Dream Land |  |
| 17 | `Game_20261214T225952.slp` | Falco | Final Destination |  |
| 18 | `Game_20261226T142828.slp` | Fox | Dream Land |  |
| 19 | `Game_20261226T143401.slp` | Fox | Fountain of Dreams |  |
| 20 | `Game_20261226T144253.slp` | Fox | Final Destination |  |

## Comparison

In [`reconciliation.xlsx`](reconciliation.xlsx): type Launcher's number in the yellow column and
the sheet marks each row OK or CHECK. Explain every CHECK below.

## Differences found and their causes

| Metric | Size of difference | Cause | Action (fixed / documented) | Changelog entry |
|---|---|---|---|---|
| | | | | |

## Result

*Fill in when done:* "Of 20 games, N metrics matched exactly, M were within tolerance,
K differences were explained and fixed (see changelog v1.x)."
