# Reconciliation against Slippi's own stats

**Why:** the parser is my own implementation of Slippi-style stats. Before anyone trusts the
dashboard, its numbers are compared with an outside source and every difference is explained.

**Source:** [`slippi-js`](https://github.com/project-slippi/slippi-js) 9.1.3, Slippi's official
stats library, which Slippi Launcher is built on. This compares with the library, not with
numbers read off Launcher's screen.

## Result (2026-12-29)

**Every stat matches exactly or within 1.5% in total**, on 400 random Marth games, both players
in each (800 player-games). This sample was drawn with a new random seed after the
fixes below were finished; a few games may overlap the 418 used to find the problems.

| Stat | Player-games matching exactly | This project | Slippi | Total difference |
|---|---:|---:|---:|---:|
| won | 100.0% | 400 | 400 | 0.0% |
| kills | 100.0% | 2,067 | 2,067 | 0.0% |
| damage dealt | 100.0% | 251,058 | 251,058 | 0.0% |
| openings | 100.0% | 11,061 | 11,061 | 0.0% |
| neutral wins | 100.0% | 6,123 | 6,123 | 0.0% |
| counter hits | 99.1% | 4,690 | 4,682 | +0.2% |
| l cancel success | 100.0% | 15,198 | 15,198 | 0.0% |
| l cancel fail | 99.0% | 1,966 | 1,974 | -0.4% |
| wavedashes | 100.0% | 17,118 | 17,118 | 0.0% |
| wavelands | 100.0% | 4,662 | 4,662 | 0.0% |
| rolls | 100.0% | 1,664 | 1,664 | 0.0% |
| spotdodges | 98.5% | 1,382 | 1,403 | -1.5% |
| ledge grabs | 100.0% | 6,171 | 6,171 | 0.0% |
| grab attempts | 97.4% | 7,731 | 7,741 | -0.1% |
| grabs landed | 99.2% | 4,487 | 4,485 | 0.0% |
| missed techs | 100.0% | 2,546 | 2,546 | 0.0% |
| ground techs | 100.0% | 3,355 | 3,355 | 0.0% |

## Differences found and their causes

The first comparison did not match. All four causes were errors in this project.

| Stat | Size | Cause | Action |
|---|---|---|---|
| Wavedashes | 77% missed | The rule required an airdodge frame, but frame-perfect wavedashes go straight from jumpsquat to landing | Fixed |
| Openings, neutral wins, damage per opening | Openings about 40% too high | A punish ended when the opponent left hitstun, even in mid-air. Slippi waits until they are in control on the ground | Fixed |
| Missed L-cancels | 18% too many | Landings that slid off an edge counted as misses | Fixed |
| Kills vs. self-destructs | Self-destructs 50% too high | A 4-second limit on crediting the last hit, which Slippi doesn't use | Fixed |
| Missed L-cancels, spot dodges, grabs, counter hits | 1.5% or less | Rare edge cases, such as slow slides off an edge | Accepted |

## Repeat it

Run this after any change to the parser (needs Node.js):

```bash
cd reconciliation && npm install && cd ..
python reconciliation/compare.py --seed 2026     # change the seed for a different sample
```
