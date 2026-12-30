"""
Create inputs/practice_log.xlsx: the hand-filled data source for practice time and
ranked rating. Run once; afterwards you only edit the workbook.

    python pipeline/make_practice_template.py
"""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.table import Table, TableStyleInfo

FOCUS_OPTIONS = ["Ranked netplay", "Unranked netplay", "Direct / friendlies", "Tournament",
                 "Tech skill (solo)", "Matchup study", "VOD review", "Other"]
OUT = Path(__file__).resolve().parents[1] / "inputs" / "practice_log.xlsx"

FONT = "Arial"
HEADER_FILL = PatternFill("solid", start_color="1F3A5F")
INPUT_FILL = PatternFill("solid", start_color="FFF8D6")


def header(ws, cols, widths):
    for i, (name, w) in enumerate(zip(cols, widths), start=1):
        c = ws.cell(row=1, column=i, value=name)
        c.font = Font(name=FONT, bold=True, color="FFFFFF")
        c.fill = HEADER_FILL
        ws.column_dimensions[c.column_letter].width = w
    ws.freeze_panes = "A2"


def body_font(ws, rows, cols):
    for r in range(2, rows + 2):
        for col in range(1, cols + 1):
            ws.cell(row=r, column=col).font = Font(name=FONT)


def main():
    wb = Workbook()

    # ---- Instructions
    ws = wb.active
    ws.title = "Instructions"
    ws.column_dimensions["A"].width = 22
    ws.column_dimensions["B"].width = 20
    ws.column_dimensions["C"].width = 22
    ws.column_dimensions["D"].width = 48
    lines = [
        ("Melee practice log", True),
        ("", False),
        ("Fill in the yellow cells on the Practice and Rating sheets. Add new rows directly "
         "under the last row; each sheet is an Excel Table, so it grows automatically.", False),
        ("The weekly refresh (python refresh.py) reads this file, checks it, and loads it "
         "next to your replay data. Rows it cannot read are listed in data/input_issues.csv.", False),
        ("", False),
        ("Practice sheet: one row per practice block", True),
        ("Date: the day you practiced. Minutes: 1–960. Focus: pick from the list. "
         "Notes: optional.", False),
        ("", False),
        ("Rating sheet: one row per check of your Slippi ranked rating", True),
        ("Date: when you checked it. Rating: the number shown in Slippi. Rank: the tier name "
         "(optional). Record it at least weekly; one row per date.", False),
        ("", False),
        ("Example rows (format only; not read by the pipeline)", True),
    ]
    for r, (text, bold) in enumerate(lines, start=1):
        c = ws.cell(row=r, column=1, value=text)
        c.font = Font(name=FONT, bold=bold, size=14 if r == 1 else 10)
        if not bold and text:
            ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=4)
            c.alignment = Alignment(wrap_text=True, vertical="top")
            ws.row_dimensions[r].height = 30
    r0 = len(lines) + 1
    examples = [
        ("Practice", "Date", "Minutes", "Focus", "Notes"),
        ("", "2026-12-20", 90, "Ranked netplay", "Worked on ledge options vs Jigglypuff"),
        ("Rating", "Date", "Rating", "Rank", "Notes"),
        ("", "2026-12-20", 1712.4, "Gold 2", ""),
    ]
    for i, row in enumerate(examples):
        for j, v in enumerate(row):
            c = ws.cell(row=r0 + i, column=j + 1, value=v)
            c.font = Font(name=FONT, bold=(i % 2 == 0), italic=(i % 2 == 1), color="595959")

    # ---- Lists (dropdown source)
    lists = wb.create_sheet("Lists")
    lists["A1"] = "Focus options"
    lists["A1"].font = Font(name=FONT, bold=True)
    for i, opt in enumerate(FOCUS_OPTIONS, start=2):
        lists.cell(row=i, column=1, value=opt).font = Font(name=FONT)
    lists.column_dimensions["A"].width = 24

    n_rows = 200  # pre-formatted input rows

    # ---- Practice
    ws = wb.create_sheet("Practice", 1)
    header(ws, ["Date", "Minutes", "Focus", "Notes"], [14, 10, 22, 50])
    body_font(ws, n_rows, 4)
    for r in range(2, n_rows + 2):
        ws.cell(row=r, column=1).number_format = "yyyy-mm-dd"
        for col in range(1, 5):
            ws.cell(row=r, column=col).fill = INPUT_FILL
    dv_date = DataValidation(type="date", operator="greaterThan", formula1="DATE(2015,1,1)",
                             showErrorMessage=True, error="Enter a date (e.g. 2026-12-20).")
    dv_min = DataValidation(type="whole", operator="between", formula1="1", formula2="960",
                            showErrorMessage=True, error="Minutes must be a whole number from 1 to 960.")
    dv_focus = DataValidation(type="list", formula1=f"=Lists!$A$2:$A${len(FOCUS_OPTIONS) + 1}",
                              showErrorMessage=True, error="Pick a focus from the list.")
    for dv, col in ((dv_date, "A"), (dv_min, "B"), (dv_focus, "C")):
        ws.add_data_validation(dv)
        dv.add(f"{col}2:{col}{n_rows + 1}")
    t = Table(displayName="PracticeLog", ref=f"A1:D{n_rows + 1}")
    t.tableStyleInfo = TableStyleInfo(name="TableStyleLight9", showRowStripes=False)
    ws.add_table(t)

    # ---- Rating
    ws = wb.create_sheet("Rating", 2)
    header(ws, ["Date", "Rating", "Rank", "Notes"], [14, 10, 16, 50])
    body_font(ws, n_rows, 4)
    for r in range(2, n_rows + 2):
        ws.cell(row=r, column=1).number_format = "yyyy-mm-dd"
        ws.cell(row=r, column=2).number_format = "0.0"
        for col in range(1, 5):
            ws.cell(row=r, column=col).fill = INPUT_FILL
    dv_date2 = DataValidation(type="date", operator="greaterThan", formula1="DATE(2015,1,1)",
                              showErrorMessage=True, error="Enter a date (e.g. 2026-12-20).")
    dv_rating = DataValidation(type="decimal", operator="between", formula1="0", formula2="4000",
                               showErrorMessage=True, error="Rating must be between 0 and 4000.")
    for dv, col in ((dv_date2, "A"), (dv_rating, "B")):
        ws.add_data_validation(dv)
        dv.add(f"{col}2:{col}{n_rows + 1}")
    t = Table(displayName="RatingHistory", ref=f"A1:D{n_rows + 1}")
    t.tableStyleInfo = TableStyleInfo(name="TableStyleLight9", showRowStripes=False)
    ws.add_table(t)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
