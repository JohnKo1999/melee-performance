"""Draw page wireframes (16:9, Power BI default canvas) for the build guide."""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT = Path(__file__).resolve().parent / "wireframes"
INK, MUTED, LINE, CARD, PAGE, ACCENT = "#191919", "#666666", "#c9ccd1", "#ffffff", "#f4f5f7", "#257de0"

SLICERS = ("Slicers", "Date range (dim_date[date])  ·  Opponent character  ·  Stage  ·  Match mode", "slicer")

PAGES = {
    "1_overview": ("Overview", [
        # (x, y, w, h, title, body, kind)   -- canvas is 1280 x 720, origin top-left
        (20, 60, 1240, 44, *SLICERS),
        (20, 116, 190, 96, "Card", "[Games]\n[Sample Size Note] as subtitle", "card"),
        (222, 116, 190, 96, "Card", "[Record]", "card"),
        (424, 116, 190, 96, "Card", "[Win Rate]\nsubtitle: CI [Win Rate CI Low]–[High]", "card"),
        (626, 116, 210, 96, "Card", "[Win Rate Last 30 Days]\n▲▼ [Win Rate Change vs Prior 30 Days]", "card"),
        (848, 116, 200, 96, "Card", "[Latest Rating]\n[Rating Change]", "card"),
        (1060, 116, 200, 96, "Card", "[Practice Hours]", "card"),
        (20, 226, 820, 230, "Line chart: win rate by week",
         "X: dim_date[week_start]   Y: [Win Rate]\nError bars: [Win Rate CI Low] / [Win Rate CI High]\nTooltip: [Games], [Record]", "chart"),
        (852, 226, 408, 230, "Column chart: games per week",
         "X: dim_date[week_start]   Y: [Games]\nTooltip: [Sessions], [Practice Hours]", "chart"),
        (20, 470, 620, 230, "Column chart: session fatigue",
         "X: fact_game[game_in_session_bucket]   Y: [Win Rate]\nData labels: [Games] (small)\nQuestion: do I get worse late in a session?", "chart"),
        (652, 470, 608, 230, "Line chart: ranked rating",
         "X: fact_rating[snapshot_date]   Y: fact_rating[rating]\nSeparate chart on purpose: never put rating and\nwin rate on two y-axes", "chart"),
    ]),
    "2_matchups": ("Matchups & Stages", [
        (20, 60, 1240, 44, *SLICERS),
        (20, 116, 640, 290, "Matrix: matchup × stage",
         "Rows: fact_game[opp_char]   Columns: fact_game[stage]\nValues: [Win Rate (Min Games)]\nBackground color: diverging, red 0% · grey 50% · blue 100%\nTooltip: [Games], [Win Rate CI Low], [Win Rate CI High]\nBlank cell = fewer than [Min Games Threshold] games", "chart"),
        (672, 116, 588, 290, "Bar chart: win rate by opponent character",
         "Y: fact_game[opp_char]   X: [Win Rate]\nError bars: CI Low / CI High\nSort by [Games] desc; tooltip [Record]", "chart"),
        (20, 420, 410, 280, "Bar chart: how I die",
         "Y: fact_stock[kill_move]   X: [Deaths]\nTooltip: [Avg Death Percent], [Share of My Deaths]\nTop N = 8 by [Deaths]", "chart"),
        (442, 420, 410, 280, "Bar chart: how I kill",
         "Y: fact_stock[kill_move]   X: [Kills]\nTooltip: [Avg Kill Percent]\nTop N = 8 by [Kills]", "chart"),
        (864, 420, 396, 280, "Table: repeat opponents",
         "dim_opponent[opponent_id], [main_character]\n[Games], [Record], [Win Rate]\nFilter: [Games] >= 3", "chart"),
    ]),
    "3_habits": ("Habits & Execution", [
        (20, 60, 1240, 44, *SLICERS),
        (20, 116, 610, 290, "Matrix: controllable habits, wins vs. losses",
         "Columns: fact_game[result]\nValues (switch values to rows): [L-Cancel Rate],\n[Button Presses per Min], [Wavedashes per Min], [Rolls per Min],\n[Spotdodges per Min], [Missed Tech Rate], [Grab Success Rate]\nTip: filter to ONE opponent character; across matchups\nthis comparison is confounded", "chart"),
        (642, 116, 618, 290, "Scatter: L-cancel rate vs. neutral win ratio (per game)",
         "Values: fact_game[game_id]\nX: fact_game[l_cancel_rate_game]   Y: fact_game[neutral_win_ratio_game]\nLegend: fact_game[result] (2 colors)\nTooltip: opp_char, stage, game_date", "chart"),
        (20, 420, 610, 280, "Matrix: neutral & punish by matchup (context, not causes)",
         "Rows: fact_game[opp_char]\nValues: [Neutral Win Ratio], [Damage per Opening],\n[Opp Damage per Opening], [Openings per Kill], [Opp Openings per Kill]", "chart"),
        (642, 420, 300, 280, "Cards: first stock",
         "[First Stock Rate]\n[Win Rate When Taking First Stock]\n[Win Rate When Losing First Stock]", "card"),
        (954, 420, 306, 280, "Text box: how to read this page",
         "Habits = things I control.\nNeutral/punish = how games were won.\nDifferences need [Games] >= 30 per\ngroup before they mean much.", "text"),
    ]),
    "4_data_quality": ("Data Quality", [
        (20, 60, 400, 44, "Slicer", "Date range (dim_date[date])", "slicer"),
        (432, 60, 828, 44, "Card (wide)", "[Data Status]   ·   Last refresh: [Last Refresh]", "card"),
        (20, 116, 236, 96, "Card", "[Replays]", "card"),
        (268, 116, 236, 96, "Card", "[Valid Replay Share]", "card"),
        (516, 116, 236, 96, "Card", "[Excluded Replays]", "card"),
        (764, 116, 236, 96, "Card", "[Rollback Frames Removed]", "card"),
        (1012, 116, 248, 96, "Card", "[Checks Passed] / Warning / Failing", "card"),
        (20, 226, 820, 474, "Table: automated QA checks",
         "dq_results: check_id, check_name, severity, status,\nfailing_rows, examples\nConditional formatting on status: icon + label\n(pass ✓ green · warn ! amber · fail ✕ red), never color alone", "chart"),
        (852, 226, 408, 230, "Bar chart: replays by status",
         "Y: fact_replay[status]   X: [Replays]\n(valid, too_short, duplicate, no_game_end, ...)", "chart"),
        (852, 470, 408, 230, "Column chart: replays per week",
         "X: dim_date[week_start]   Y: [Replays]\nLegend: fact_replay[status]\nSpot gaps = missing replay folders", "chart"),
    ]),
}


def draw(name, title, boxes):
    fig = plt.figure(figsize=(12.8, 7.2), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1280); ax.set_ylim(720, 0); ax.axis("off")
    ax.add_patch(plt.Rectangle((0, 0), 1280, 720, color=PAGE))
    ax.text(20, 32, f"Melee Performance Reporting  ·  {title}", fontsize=15, color=INK,
            fontweight="bold", va="center", family="DejaVu Sans")
    for x, y, w, h, head, body, kind in boxes:
        face = {"slicer": "#e8eef8", "text": "#fbfbfb"}.get(kind, CARD)
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=6",
                                    fc=face, ec=LINE, lw=1))
        if kind == "slicer":
            ax.text(x + 12, y + h / 2, f"{head}:  {body}", fontsize=9, color=INK, va="center")
            continue
        ax.text(x + 10, y + 16, head, fontsize=9.5, color=ACCENT if kind != "text" else MUTED,
                fontweight="bold", va="center")
        ax.text(x + 10, y + 34, body, fontsize=8.2, color=MUTED, va="top", linespacing=1.45)
    fig.savefig(OUT / f"{name}.png")
    plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for name, (title, boxes) in PAGES.items():
        draw(name, title, boxes)
    print(f"Wrote {len(PAGES)} wireframes to {OUT}")
