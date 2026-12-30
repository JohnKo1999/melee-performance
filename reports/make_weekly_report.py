"""
Build reports/weekly_report.xlsx from exports/*.csv.

The data sheets (Games, Weekly, DQ) are rewritten on every refresh; the Report sheet is
pure formulas (INDEX/MATCH, COUNTIFS, SUMIFS) driven by one input cell, the week to report
on, so changing that cell re-points the whole report.

    python reports/make_weekly_report.py            # uses ../exports
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.workbook.properties import CalcProperties
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.table import Table, TableStyleInfo

FONT = "Arial"
NAVY = "1F3A5F"
INPUT_FILL = PatternFill("solid", start_color="FFF2CC")
HEAD_FILL = PatternFill("solid", start_color=NAVY)
SUB_FILL = PatternFill("solid", start_color="E8EEF8")
THIN = Side(style="thin", color="C9CCD1")
BOX = Border(top=THIN, bottom=THIN, left=THIN, right=THIN)

GAME_COLS = ["game_date", "opp_char", "stage", "result", "won_flag", "l_cancel_success",
             "l_cancel_fail", "neutral_wins", "opp_neutral_wins", "duration_s"]


def f(bold=False, size=10, color="000000", italic=False):
    return Font(name=FONT, bold=bold, size=size, color=color, italic=italic)


def write_table(ws, df: pd.DataFrame, name: str, date_cols=(), pct_cols=(), widths=None):
    for j, col in enumerate(df.columns, start=1):
        c = ws.cell(row=1, column=j, value=col)
        c.font = f(bold=True, color="FFFFFF")
        c.fill = HEAD_FILL
    for i, row in enumerate(df.itertuples(index=False), start=2):
        for j, v in enumerate(row, start=1):
            if isinstance(v, float) and pd.isna(v):
                v = None
            c = ws.cell(row=i, column=j, value=v)
            c.font = f()
            col = df.columns[j - 1]
            if col in date_cols and v is not None:
                c.number_format = "yyyy-mm-dd"
            elif col in pct_cols:
                c.number_format = "0.0%"
    last = max(len(df) + 1, 2)
    t = Table(displayName=name, ref=f"A1:{get_column_letter(len(df.columns))}{last}")
    t.tableStyleInfo = TableStyleInfo(name="TableStyleLight9", showRowStripes=True)
    ws.add_table(t)
    ws.freeze_panes = "A2"
    for j, col in enumerate(df.columns, start=1):
        ws.column_dimensions[get_column_letter(j)].width = (widths or {}).get(col, max(12, len(col) + 2))
    return last


def build_report(exports_dir, out_path):
    exports_dir, out_path = Path(exports_dir), Path(out_path)
    games = pd.read_csv(exports_dir / "fact_game.csv", parse_dates=["game_date"])
    weekly = pd.read_csv(exports_dir / "weekly_summary.csv", parse_dates=["week_start"])
    dq = pd.read_csv(exports_dir / "dq_results.csv")

    wb = Workbook()
    rep = wb.active
    rep.title = "Report"

    # ------------------------------------------------------------ data sheets
    gs = wb.create_sheet("Games")
    gdf = games[GAME_COLS].copy()
    gdf["game_date"] = gdf["game_date"].dt.date
    n_games = write_table(gs, gdf, "GamesData", date_cols={"game_date"},
                          widths={"opp_char": 16, "stage": 20})
    # week_start as a formula column (Monday start), so the sheet explains itself
    wcol = len(GAME_COLS) + 1
    gs.cell(row=1, column=wcol, value="week_start")
    gs.cell(row=1, column=wcol).font = f(bold=True, color="FFFFFF")
    gs.cell(row=1, column=wcol).fill = HEAD_FILL
    for r in range(2, n_games + 1):
        c = gs.cell(row=r, column=wcol, value=f"=IF(A{r}=\"\",\"\",A{r}-WEEKDAY(A{r},3))")
        c.number_format = "yyyy-mm-dd"
        c.font = f()
    gs.tables["GamesData"].ref = f"A1:{get_column_letter(wcol)}{n_games}"
    gs.column_dimensions[get_column_letter(wcol)].width = 12
    WEEK = f"Games!${get_column_letter(wcol)}$2:${get_column_letter(wcol)}${n_games}"
    G = lambda col: f"Games!${col}$2:${col}${n_games}"   # noqa: E731

    ws_w = wb.create_sheet("Weekly")
    wdf = weekly.copy()
    wdf["week_start"] = wdf["week_start"].dt.date
    n_weeks = write_table(ws_w, wdf, "WeeklyData", date_cols={"week_start"},
                          pct_cols={"win_rate", "win_rate_ci_low", "win_rate_ci_high",
                                    "l_cancel_rate", "neutral_win_ratio"})
    WK = lambda col: f"Weekly!${col}$2:${col}${n_weeks}"  # noqa: E731
    wcols = {c: get_column_letter(i + 1) for i, c in enumerate(wdf.columns)}

    us = wb.create_sheet("Unranked by day")
    pdf = pd.read_csv(exports_dir / "fact_practice.csv", parse_dates=["practice_date"])
    pdf["practice_date"] = pdf["practice_date"].dt.date
    pdf["win_rate"] = pdf.wins / pdf.games
    write_table(us, pdf[["practice_date", "session_minutes", "game_minutes", "sessions", "games", "wins",
                         "win_rate", "first_start", "last_end"]], "UnrankedByDay",
                date_cols={"practice_date"}, pct_cols={"win_rate"},
                widths={"first_start": 20, "last_end": 20})

    ds = wb.create_sheet("DQ")
    n_dq = write_table(ds, dq[["check_id", "check_name", "severity", "status", "failing_rows", "examples"]],
                       "DQResults", widths={"check_name": 70, "examples": 40})

    # ------------------------------------------------------------ Report sheet
    rep.sheet_view.showGridLines = False
    for col, w in zip("ABCDEFG", [30, 14, 14, 14, 14, 14, 3]):
        rep.column_dimensions[col].width = w
    rep["A1"] = "Melee unranked report by week"
    rep["A1"].font = f(bold=True, size=16, color=NAVY)
    rep["A2"] = "Formulas recalculate when the week in B4 changes. Data sheets are rebuilt by refresh.py."
    rep["A2"].font = f(italic=True, size=9, color="666666")

    rep["A4"] = "Week starting (Monday)"
    rep["A4"].font = f(bold=True)
    latest = wdf.loc[wdf.games > 0, "week_start"].max() if (wdf.games > 0).any() else None
    rep["B4"] = latest
    rep["B4"].number_format = "yyyy-mm-dd"
    rep["B4"].fill = INPUT_FILL
    rep["B4"].font = f(bold=True, color="0000FF")
    rep["B4"].border = BOX
    rep["B4"].comment = Comment("Input: pick a week from the list (weeks in the Weekly sheet). "
                                "Defaults to the latest week with games.", "refresh.py")
    dv = DataValidation(type="list", formula1=f"=Weekly!$A$2:$A${n_weeks}", allow_blank=False)
    rep.add_data_validation(dv)
    dv.add("B4")
    rep["C4"] = "← input (yellow)"
    rep["C4"].font = f(italic=True, size=9, color="666666")

    # --- KPI block
    r0 = 6
    for j, h in enumerate(["Metric", "This week", "Prior week", "Change", "All time"], start=1):
        c = rep.cell(row=r0, column=j, value=h)
        c.font = f(bold=True, color="FFFFFF"); c.fill = HEAD_FILL
        c.alignment = Alignment(horizontal="left" if j == 1 else "right")

    def wk(col, week_cell):
        rng = WK(wcols[col])
        look = f'INDEX({rng},MATCH({week_cell},{WK("A")},0))'
        return f'IFERROR(IF({look}="","",{look}),"")'

    kpis = [
        # label, this-week formula, prior-week formula, all-time formula, format, change format
        ("Games", f"={wk('games', '$B$4')}", f"={wk('games', '$B$4-7')}",
         f"=COUNT({G('A')})", "0", "+0;-0;0"),
        ("Wins", f"={wk('wins', '$B$4')}", f"={wk('wins', '$B$4-7')}",
         f"=SUM({G('E')})", "0", "+0;-0;0"),
        ("Win rate", f"={wk('win_rate', '$B$4')}", f"={wk('win_rate', '$B$4-7')}",
         f'=IFERROR(SUM({G("E")})/COUNT({G("A")}),"")', "0.0%", "+0.0%;-0.0%;0.0%"),
        ("Win rate 95% CI (low)", f"={wk('win_rate_ci_low', '$B$4')}", f"={wk('win_rate_ci_low', '$B$4-7')}",
         None, "0.0%", "+0.0%;-0.0%;0.0%"),
        ("Sessions", f"={wk('sessions', '$B$4')}", f"={wk('sessions', '$B$4-7')}", None, "0", "+0;-0;0"),
        ("L-cancel rate", f"={wk('l_cancel_rate', '$B$4')}", f"={wk('l_cancel_rate', '$B$4-7')}",
         f'=IFERROR(SUM({G("F")})/(SUM({G("F")})+SUM({G("G")})),"")', "0.0%", "+0.0%;-0.0%;0.0%"),
        ("Neutral win ratio", f"={wk('neutral_win_ratio', '$B$4')}", f"={wk('neutral_win_ratio', '$B$4-7')}",
         f'=IFERROR(SUM({G("H")})/(SUM({G("H")})+SUM({G("I")})),"")', "0.0%", "+0.0%;-0.0%;0.0%"),
        ("Unranked practice minutes", f"={wk('unranked_minutes', '$B$4')}", f"={wk('unranked_minutes', '$B$4-7')}",
         f"=SUM({WK(wcols['unranked_minutes'])})", "#,##0", "+#,##0;-#,##0;0"),
    ]
    for i, (label, this_w, prior_w, all_t, fmt, chg_fmt) in enumerate(kpis, start=r0 + 1):
        rep.cell(row=i, column=1, value=label).font = f()
        for col, formula in ((2, this_w), (3, prior_w), (5, all_t)):
            c = rep.cell(row=i, column=col, value=formula if formula else "–")
            c.number_format = fmt
            c.font = f(color="008000" if formula else "999999")  # green = pulls from another sheet
            c.alignment = Alignment(horizontal="right")
        c = rep.cell(row=i, column=4, value=f'=IF(OR(B{i}="",C{i}=""),"",B{i}-C{i})')
        c.number_format = chg_fmt
        c.font = f()
        for col in range(1, 6):
            rep.cell(row=i, column=col).border = Border(bottom=THIN)
    r_end = r0 + len(kpis)
    note = rep.cell(row=r_end + 1, column=1,
                    value="Prior week is blank when no games were played that week. "
                          "Weekly win rates on a handful of games swing a lot: check the CI row.")
    note.font = f(italic=True, size=9, color="666666")
    note.alignment = Alignment(wrap_text=True, vertical="top")
    rep.merge_cells(start_row=r_end + 1, start_column=1, end_row=r_end + 1, end_column=6)
    rep.row_dimensions[r_end + 1].height = 26

    # --- breakdown tables for the selected week
    def breakdown(start_row, title, key_col_letter, keys):
        rep.cell(row=start_row, column=1, value=title).font = f(bold=True, size=12, color=NAVY)
        hdr = start_row + 1
        for j, h in enumerate(["", "Games (wk)", "Wins (wk)", "Win rate (wk)", "Games (all)", "Win rate (all)"], start=1):
            c = rep.cell(row=hdr, column=j, value=h)
            c.font = f(bold=True); c.fill = SUB_FILL
            c.alignment = Alignment(horizontal="left" if j == 1 else "right")
        key_rng = G(key_col_letter)
        for i, k in enumerate(keys, start=hdr + 1):
            rep.cell(row=i, column=1, value=k).font = f()
            rep.cell(row=i, column=2, value=f"=COUNTIFS({key_rng},$A{i},{WEEK},$B$4)")
            rep.cell(row=i, column=3, value=f"=SUMIFS({G('E')},{key_rng},$A{i},{WEEK},$B$4)")
            rep.cell(row=i, column=4, value=f'=IF(B{i}=0,"",C{i}/B{i})')
            rep.cell(row=i, column=5, value=f"=COUNTIFS({key_rng},$A{i})")
            rep.cell(row=i, column=6, value=f'=IF(E{i}=0,"",SUMIFS({G("E")},{key_rng},$A{i})/E{i})')
            for col in range(2, 7):
                c = rep.cell(row=i, column=col)
                c.font = f(); c.alignment = Alignment(horizontal="right")
                c.number_format = "0.0%" if col in (4, 6) else "0"
            for col in range(1, 7):
                rep.cell(row=i, column=col).border = Border(bottom=THIN)
        last = hdr + len(keys)
        # highlight weak spots: 5+ points below my all-time win rate, with 20+ games
        rep.conditional_formatting.add(
            f"F{hdr + 1}:F{last}",
            FormulaRule(formula=[f"AND($E{hdr + 1}>=20,$F{hdr + 1}<$E$9-0.05)"],
                        font=Font(name=FONT, color="C00000", bold=True)))
        return last

    after = breakdown(r_end + 3, "By opponent character", "B", sorted(games.opp_char.dropna().unique()))
    after = breakdown(after + 2, "By stage", "C", sorted(games.stage.dropna().unique()))

    # --- data quality summary
    q = after + 2
    rep.cell(row=q, column=1, value="Data quality (this refresh)").font = f(bold=True, size=12, color=NAVY)
    for i, (label, status) in enumerate((("Checks passed", "pass"), ("Warnings", "warn"), ("Errors", "fail")), start=q + 1):
        rep.cell(row=i, column=1, value=label).font = f()
        c = rep.cell(row=i, column=2, value=f'=COUNTIF(DQ!$D$2:$D${n_dq},"{status}")')
        c.font = f(color="008000"); c.number_format = "0"
    rep.cell(row=q + 4, column=1, value="Details of each check: DQ sheet. Errors block the refresh unless --force was used.").font = f(italic=True, size=9, color="666666")
    rep.conditional_formatting.add(f"B{q + 3}", CellIsRule(operator="greaterThan", formula=["0"],
                                                           font=Font(name=FONT, color="C00000", bold=True)))

    # --- About sheet
    ab = wb.create_sheet("About")
    ab.column_dimensions["A"].width = 100
    notes = [
        ("About this workbook", True),
        ("Generated by refresh.py from exports/*.csv. Rebuilt every refresh, so keep notes and commentary in reports/memos/.", False),
        ("Yellow cell with blue text (Report!B4) = input. Green text = formula pulling from another sheet. Black = formula on this sheet.", False),
        ("Win rate = wins / games. L-cancel rate = successes / attempts. Neutral win ratio = my neutral wins / all neutral wins.", False),
        ("Rates are ratios of sums, not averages of per-game rates. Full definitions: docs/metrics_dictionary.md.", False),
        ("Win rate 95% CI (low) = lower bound of the Wilson score interval, computed in PostgreSQL (sql/02_views.sql, v_weekly).", False),
        ("Unranked practice time runs from the first game of a session to the end of the last; a break over 30 minutes starts a new session.", False),
        ("Weeks start on Monday, in the time zone passed to refresh.py (--tz).", False),
    ]
    for i, (t, b) in enumerate(notes, start=1):
        c = ab.cell(row=i, column=1, value=t)
        c.font = f(bold=b, size=12 if b else 10)
        c.alignment = Alignment(wrap_text=True)

    # print: fit the report to one page wide
    rep.sheet_properties.pageSetUpPr.fitToPage = True
    rep.page_setup.fitToWidth = 1
    rep.page_setup.fitToHeight = 0
    rep.print_area = f"A1:F{q + 4}"

    wb.calculation = CalcProperties(fullCalcOnLoad=True)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_path)
    print(f"      wrote {out_path.relative_to(out_path.parents[1])}")


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    build_report(root / "exports", root / "reports" / "weekly_report.xlsx")
