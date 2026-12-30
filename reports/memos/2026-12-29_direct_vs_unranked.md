# Why do I win 90% of unranked games but only 56% of direct ones?

*Date: 2026-12-29 · Data: Marth games from 2025-01-02 to 2026-12-26 (n = 4,302) · Status: DRAFT, to be reviewed by the author*

## Bottom line

Most likely because my direct opponents are better, not because I play worse against them.
Three people account for 60% of my direct games, and I run close to even with all three. Track
direct and unranked results separately; the combined win rate mainly shows which mode I played.

## What I saw

| Mode | Games | Win rate (95% interval) | Different opponents | Share of games against top 3 |
|---|---:|---|---:|---:|
| Unranked | 2,933 | 90.3% (89.2–91.3%) | 860 | 3% |
| Direct | 1,369 | 56.2% (53.6–58.9%) | 28 | 60% |

## What I checked

| Check | Result | Verdict |
|---|---|---|
| Quit-outs | Without them the gap is wider: 91% vs 52% | Not the cause |
| Matchup mix | With direct's mix of characters, my unranked win rate would be 92% | Not the cause |
| My execution | L-cancel rate 88.0% direct vs 87.6% unranked; wavedashes 10.8 vs 11.2 per minute; missed techs 49.5% vs 48.8% | Not the cause |
| Opponent mix | Win rates of 50% (400 games), 53% (334) and 59% (92) against the top 3; 63% against everyone else | Part of the cause |
| Opponent strength | See below | Likely the main cause |

Direct opponents beat me in the places a stronger player would:

| Measure | Direct | Unranked |
|---|---:|---:|
| I take the first stock | 51% | 79% |
| Neutral win ratio | 45.5% | 54.0% |
| Openings they need to take a stock | 5.4 | 8.2 |
| Openings I need to take a stock | 5.1 | 4.3 |
| Damage they deal per opening | 21.8 | 18.0 |

## Conclusion and recommendation

- Report the two modes separately, and use direct games to judge improvement: they are close
  contests, so a change in my play is easier to see.
- The biggest gap is on defense: direct opponents need about a third fewer openings to take a stock.
  Reviewing how I escape follow-ups is a sensible first practice topic.
- What would change this conclusion: opponent ratings showing the two groups are equally strong.

## Limitations

- Opponent strength is inferred. The replays hold no rating, and only 3 opponents appear in both
  modes (3 unranked games in total), so the same players can't be compared.
- Games against the same person are not independent, so the direct interval is too narrow.
- Neutral and punish numbers describe how games were won. They don't prove why.

*Source: `exports/fact_game.csv`, refresh of 2026-12-29, after the v1.2 corrections.*
