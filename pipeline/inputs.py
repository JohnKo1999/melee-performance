"""
Read the hand-filled practice log workbook into clean CSVs.

Rows that can't be read (bad date, non-numeric minutes or rating) are not guessed at:
they are written to data/input_issues.csv so the QA step can report them.
Value-level problems (minutes out of range, future dates, unknown focus) are left in
place and flagged by sql/03_qa_checks.sql instead.
"""
from pathlib import Path

import pandas as pd

ISSUE_COLS = ["source_sheet", "excel_row", "problem", "raw_values"]


def _read(path: Path, sheet: str, value_col: str, issues: list) -> pd.DataFrame:
    df = pd.read_excel(path, sheet_name=sheet)
    df = df.dropna(how="all")
    out = []
    for idx, row in df.iterrows():
        excel_row = int(idx) + 2  # header is row 1
        raw = "; ".join(f"{k}={row[k]}" for k in df.columns if pd.notna(row[k]))
        date = pd.to_datetime(row.get("Date"), errors="coerce")
        value = pd.to_numeric(row.get(value_col), errors="coerce")
        if pd.isna(date):
            issues.append([sheet, excel_row, "missing or unreadable Date", raw]); continue
        if pd.isna(value):
            issues.append([sheet, excel_row, f"missing or non-numeric {value_col}", raw]); continue
        out.append({**row.to_dict(), "Date": date.date(), value_col: value})
    return pd.DataFrame(out, columns=df.columns)


def load_inputs(workbook: str, out_dir: str) -> None:
    path = Path(workbook)
    out = Path(out_dir)
    issues: list = []
    if path.exists():
        practice = _read(path, "Practice", "Minutes", issues)
        rating = _read(path, "Rating", "Rating", issues)
    else:
        print(f"No practice log at {path}; continuing without practice/rating data.")
        practice = pd.DataFrame(columns=["Date", "Minutes", "Focus", "Notes"])
        rating = pd.DataFrame(columns=["Date", "Rating", "Rank", "Notes"])

    practice = practice.rename(columns={"Date": "entry_date", "Minutes": "minutes",
                                        "Focus": "focus", "Notes": "notes"})
    practice["minutes"] = practice["minutes"].round().astype("Int64")
    practice[["entry_date", "minutes", "focus", "notes"]].to_csv(out / "practice_log.csv", index=False)

    rating = rating.rename(columns={"Date": "snapshot_date", "Rating": "rating",
                                    "Rank": "rank_tier", "Notes": "notes"})
    rating[["snapshot_date", "rating", "rank_tier", "notes"]].to_csv(out / "rating_history.csv", index=False)

    pd.DataFrame(issues, columns=ISSUE_COLS).to_csv(out / "input_issues.csv", index=False)
    print(f"Practice log: {len(practice)} practice rows, {len(rating)} rating rows, "
          f"{len(issues)} unreadable rows")
