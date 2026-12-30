"""
Generate the complete Power BI project (model + 5 report pages) from the files in this folder.

    python powerbi/build_pbip.py --path-only   after cloning or moving the project
    python powerbi/build_pbip.py      ->  powerbi/melee_reporting.pbip   (double-click to open)

Sources: queries/*.pq (tables), measures.dax (measures), melee_theme.json (theme), and PAGES
below (layout). Rerun it only when one of those changes, with Power BI closed: it overwrites
melee_reporting.SemanticModel/ and melee_reporting.Report/, including edits saved from
Power BI Desktop. A normal data refresh does not need it.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "melee_reporting"
MODEL = HERE / f"{NAME}.SemanticModel"
REPORT = HERE / f"{NAME}.Report"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"
M_TYPES = {"type text": "string", "Int64.Type": "int64", "type number": "double",
           "type date": "dateTime", "type datetime": "dateTime",
           "type datetimezone": "dateTime", "type logical": "boolean"}
RELATIONSHIPS = [  # many side, one side
    ("fact_game.game_date", "dim_date.date"), ("fact_practice.practice_date", "dim_date.date"),
    ("fact_replay.replay_date", "dim_date.date"),
    ("fact_game.opponent_id", "dim_opponent.opponent_id"), ("fact_stock.game_id", "fact_game.game_id"),
]
SORT_BY = {("dim_date", "weekday_name"): "weekday_num", ("dim_date", "month_name"): "month_start"}
HIDDEN = {"game_id", "session_id", "passed_flag", "status_rank"}

PCT, ONE = "0.0%", "0.0"
FORMATS = {
    PCT: ["Win Rate", "Win Rate CI Low", "Win Rate CI High", "Win Rate (Min Games)",
          "Win Rate by Stage", "Win Rate CI Low (Min Games)", "Win Rate CI High (Min Games)",
          "Win Rate Last 90 Days", "Win Rate Prior 90 Days", "First Stock Rate",
          "Win Rate When Taking First Stock", "Win Rate When Losing First Stock",
          "Neutral Win Ratio", "L-Cancel Rate", "Missed Tech Rate", "Grab Success Rate",
          "Share of My Deaths", "Valid Replay Share", "Repeat Opponent Win Rate",
          "Unranked Win Rate", "Time in Game Share"],
    "+0.0%;-0.0%;0.0%": ["Win Rate Change vs Prior 90 Days"],
    ONE: ["Damage per Opening", "Opp Damage per Opening", "Openings per Kill",
          "Opp Openings per Kill", "Button Presses per Min", "Wavedashes per Min",
          "Rolls per Min", "Spotdodges per Min", "Avg Death Percent", "Avg Kill Percent",
          "Avg Stock Duration (s)", "Games per Session", "Unranked Hours"],
    "yyyy-mm-dd hh:nn": ["Last Refresh"], "yyyy-mm-dd": ["Last Game Date"],
}
TEXT_MEASURES = {"Record", "Sample Size Note", "Data Status", "Win Rate Color", "Win Rate by Stage Color", "Check Status Color",
                 "Repeat Opponent Record", "Record (Min Games)", "Win Rate 95% Interval"}


def write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def write_json(path: Path, obj):
    write(path, json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


def guid(key: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{NAME}/{key}"))


def indent(text: str, tabs: int) -> str:
    return "\n".join("\t" * tabs + line if line.strip() else "" for line in text.splitlines())


# ---------------------------------------------------------------- semantic model
def read_measures():
    """measures.dax -> [(name, expression, display folder)]"""
    text = (HERE / "measures.dax").read_text(encoding="utf-8").split("\nEVALUATE")[0]
    folder, out, current = "", [], None
    for line in text.splitlines():
        head = re.match(r"\s*// -{10,} (.+)", line)
        start = re.match(r"\s*MEASURE '_Measures'\[(.+?)\] =\s?(.*)", line)
        if head:
            folder, current = head.group(1).strip(), None
        elif start:
            current = [start.group(1), [start.group(2)], folder]
            out.append(current)
        elif line.strip().startswith("//"):
            continue
        elif current:
            current[1].append(line)
    result = []
    for name, lines, fold in out:
        body = [ln for ln in lines if ln.strip()]
        pad = min((len(ln) - len(ln.lstrip()) for ln in body if ln.startswith(" ")), default=0)
        result.append((name, "\n".join(ln[pad:] if ln.startswith(" ") else ln for ln in body), fold))
    return result


def read_queries():
    """queries/*.pq -> {table: (M text, [(column, TMDL type, M type)])}"""
    tables = {}
    for f in sorted((HERE / "queries").glob("*.pq")):
        text = f.read_text(encoding="utf-8")
        cols = [(c, M_TYPES[t], t) for c, t in re.findall(r'\{"(\w+)", ([\w. ]+)\}', text)]
        m = "\n".join(ln for ln in text.splitlines() if not ln.startswith("//"))
        tables[f.stem] = (m, cols)
    return tables


def write_export_path():
    """The only file that depends on where the project is stored (git-ignored)."""
    exports = str(HERE.parent / "exports") + "\\"
    write(MODEL / "definition" / "expressions.tmdl",
          f'expression ExportFolder = "{exports}" meta '
          '[IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n'
          f"\tlineageTag: {guid('ExportFolder')}\n")


def build_model():
    fmt = {m: f for f, ms in FORMATS.items() for m in ms}
    measures, tables = read_measures(), read_queries()
    d = MODEL / "definition"

    write_json(MODEL / "definition.pbism", {"version": "4.2", "settings": {}})
    write(d / "database.tmdl", "database\n\tcompatibilityLevel: 1567\n")
    refs = "".join(f"ref table {t}\n" for t in ["_Measures", *tables])
    write(d / "model.tmdl",
          "model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n"
          "\tsourceQueryCulture: en-US\n\n\tannotation __PBI_TimeIntelligenceEnabled = 0\n\n" + refs)
    write_export_path()
    write(d / "relationships.tmdl", "\n".join(
        f"relationship {guid(a + b)}\n\tfromColumn: {a}\n\ttoColumn: {b}\n" for a, b in RELATIONSHIPS))

    for t, (m, cols) in tables.items():
        s = f"table {t}\n\tlineageTag: {guid(t)}\n"
        if t == "dim_date":
            s += "\tdataCategory: Time\n"
        for c, typ, mtype in cols:
            s += f"\n\tcolumn {c}\n\t\tdataType: {typ}\n"
            if (t, c) == ("dim_date", "date"):
                s += "\t\tisKey\n"
            if c in HIDDEN or c.endswith("_flag"):
                s += "\t\tisHidden\n"
            if mtype == "type date":
                s += "\t\tformatString: yyyy-mm-dd\n"
            s += f"\t\tlineageTag: {guid(t + '.' + c)}\n\t\tsummarizeBy: none\n\t\tsourceColumn: {c}\n"
            if (t, c) in SORT_BY:
                s += f"\t\tsortByColumn: {SORT_BY[t, c]}\n"
        s += f"\n\tpartition {t} = m\n\t\tmode: import\n\t\tsource =\n{indent(m, 4)}\n"
        write(d / "tables" / f"{t}.tmdl", s)

    s = f"table _Measures\n\tlineageTag: {guid('_Measures')}\n"
    for name, expr, folder in measures:
        s += f"\n\tmeasure '{name}' =\n{indent(expr, 4)}\n"
        if name not in TEXT_MEASURES:
            s += f"\t\tformatString: {fmt.get(name, '#,0')}\n"
        s += f"\t\tdisplayFolder: {folder}\n\t\tlineageTag: {guid('m.' + name)}\n"
    s += (f"\n\tcolumn x\n\t\tdataType: string\n\t\tisHidden\n\t\tlineageTag: {guid('_Measures.x')}\n"
          "\t\tsummarizeBy: none\n\t\tsourceColumn: x\n"
          "\n\tpartition _Measures = m\n\t\tmode: import\n"
          "\t\tsource = #table(type table [x = text], {})\n")
    write(d / "tables" / "_Measures.tmdl", s)
    return len(tables), len(measures)


# ---------------------------------------------------------------- report building blocks
def lit(v):
    if isinstance(v, bool):
        v = "true" if v else "false"
    elif isinstance(v, (int, float)):
        v = f"{v}D"
    else:
        v = "'" + v.replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": v}}}


def color(hex_):
    return {"solid": {"color": lit(hex_)}}


def field(ref: str):
    """'[Win Rate]' is a measure; 'fact_game.stage' is a column."""
    if ref.startswith("["):
        return {"Measure": {"Expression": {"SourceRef": {"Entity": "_Measures"}}, "Property": ref[1:-1]}}
    t, c = ref.split(".")
    return {"Column": {"Expression": {"SourceRef": {"Entity": t}}, "Property": c}}


def query_ref(ref):
    return f"_Measures.{ref[1:-1]}" if ref.startswith("[") else ref


def projection(item):
    ref, label = item if isinstance(item, tuple) else (item, None)
    p = {"field": field(ref), "queryRef": query_ref(ref),
         "nativeQueryRef": label or ref.strip("[]").split(".")[-1]}
    if label:
        p["displayName"] = label
    return p


def visual(kind, box, title=None, roles=None, objects=None, sort=None, sync=None):
    v = {"visualType": kind}
    if roles:
        v["query"] = {"queryState": {r: {"projections": [projection(i) for i in items]}
                                     for r, items in roles.items()}}
        if sort:
            v["query"]["sortDefinition"] = {
                "sort": [{"field": field(sort[0]), "direction": sort[1]}], "isDefaultSort": False}
    if objects:
        v["objects"] = objects
    v["visualContainerObjects"] = {"title": [{"properties": (
        {"show": lit(True), "text": lit(title)} if title else {"show": lit(False)})}]}
    if sync:
        v["syncGroup"] = {"groupName": sync, "fieldChanges": True, "filterChanges": True}
    v["drillFilterOtherVisuals"] = True
    return box, v


def card(box, title, measure):
    return visual("card", box, title, {"Values": [measure]},
                  {"categoryLabels": [{"properties": {"show": lit(False)}}],
                   "labels": [{"properties": {"fontSize": lit(22), "labelDisplayUnits": lit(1)}}]})


def slicer(box, title, ref, mode="Dropdown", sync=True):
    b, v = visual("slicer", box, None, {"Values": [(ref, title)]},
                  {"data": [{"properties": {"mode": lit(mode)}}],
                   "header": [{"properties": {"show": lit(True), "text": lit(title)}}]},
                  sync=ref.replace(".", "_") if sync else None)
    return b, v


def text(box, runs):
    paras = [{"textRuns": [{"value": t, "textStyle": style}]} for t, style in runs]
    return visual("textbox", box, None, None, {"general": [{"properties": {"paragraphs": paras}}]})


def percent_axis(low=0.0, high=1.0):
    return {"valueAxis": [{"properties": {"start": lit(low), "end": lit(high)}}]}


def no_legend(o=None):
    return {**(o or {}), "legend": [{"properties": {"show": lit(False)}}]}


def labels(o=None):
    return {**(o or {}), "labels": [{"properties": {"show": lit(True), "labelDisplayUnits": lit(1)}}]}


def measure_color(prop, measure, target):
    """Conditional formatting: colour comes from a measure that returns a hex code."""
    return {"values": [{"properties": {prop: {"solid": {"color": {"expr": field(measure)}}}},
                        "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}],
                                     "metadata": query_ref(target)}}]}


NO_TOTAL = {"total": [{"properties": {"totals": lit(False)}}]}
BOLD = {"fontWeight": "bold", "fontSize": "18pt", "color": "#191919"}
BODY = {"fontSize": "10pt", "color": "#666666"}


def header(title, question):
    return text((20, 8, 1240, 56), [(f"{title}: {question}", BOLD)])


def slicers():
    return [slicer((20, 68, 420, 64), "Date range", "dim_date.date", "Between"),
            slicer((452, 68, 398, 64), "Opponent character", "fact_game.opp_char"),
            slicer((862, 68, 398, 64), "Stage", "fact_game.stage")]


CI = ["[Win Rate CI Low]", "[Win Rate CI High]"]
CI20 = [("[Win Rate CI Low (Min Games)]", "95% low"), ("[Win Rate CI High (Min Games)]", "95% high")]
PAGES = [
    ("overview", "Overview", [
        header("Overview", "how are my unranked games going, and is it changing?"), *slicers(),
        card((20, 142, 197, 90), "Games", "[Games]"),
        card((229, 142, 197, 90), "Record", "[Record]"),
        card((438, 142, 197, 90), "Win rate", "[Win Rate]"),
        card((647, 142, 197, 90), "Last 90 days", "[Win Rate Last 90 Days]"),
        card((856, 142, 197, 90), "vs prior 90 days", "[Win Rate Change vs Prior 90 Days]"),
        card((1065, 142, 195, 90), "Opponents faced", "[Opponents Faced]"),
        visual("lineChart", (20, 242, 820, 226), "Win rate by month with 95% interval (20+ games, axis from 50%)",
               {"Category": ["dim_date.month_start"], "Y": [("[Win Rate (Min Games)]", "Win rate"), *CI20],
                "Tooltips": ["[Games (Min Games)]", "[Record (Min Games)]"]}, percent_axis(0.5)),
        visual("clusteredColumnChart", (852, 242, 408, 226), "Games per month",
               {"Category": ["dim_date.month_start"], "Y": ["[Games]"],
                "Tooltips": ["[Sessions]"]}, no_legend()),
        visual("clusteredColumnChart", (20, 478, 614, 226), "Do long sessions hurt? Win rate by game in session",
               {"Category": [("fact_game.session_part", "Game in session")], "Y": ["[Win Rate]"],
                "Tooltips": ["[Games]", *CI]}, labels(no_legend(percent_axis())),
               sort=("fact_game.session_part", "Ascending")),
        visual("clusteredColumnChart", (646, 478, 614, 226), "Rematches are harder: win rate by game against the same person",
               {"Category": [("fact_game.opponent_familiarity", "Game against this opponent")], "Y": ["[Win Rate]"],
                "Tooltips": ["[Games]", *CI]}, labels(no_legend(percent_axis())),
               sort=("fact_game.opponent_familiarity", "Ascending")),
    ]),
    ("practice", "Unranked Practice", [
        header("Unranked Practice", "how long did I play each day?"),
        slicer((20, 68, 420, 64), "Date range", "dim_date.date", "Between"),
        text((452, 68, 808, 64), [
            ("Measured from replay timestamps: first game to last, including queue time. A break over "
             "30 minutes starts a new session. Marth games only.", BODY)]),
        card((20, 142, 197, 90), "Practice days", "[Practice Days]"),
        card((229, 142, 197, 90), "Total hours", "[Unranked Hours]"),
        card((438, 142, 197, 90), "Minutes per day", "[Minutes per Practice Day]"),
        card((647, 142, 197, 90), "Longest day (min)", "[Longest Day (min)]"),
        card((856, 142, 197, 90), "Games", "[Unranked Games]"),
        card((1065, 142, 195, 90), "Time spent in games", "[Time in Game Share]"),
        visual("clusteredColumnChart", (20, 242, 1240, 220), "Unranked minutes per day",
               {"Category": ["dim_date.date"], "Y": ["[Unranked Minutes]"],
                "Tooltips": ["[Unranked Games]", "[Unranked Sessions]", "[Unranked Win Rate]"]}, no_legend()),
        visual("clusteredColumnChart", (20, 472, 380, 232), "Hours per month",
               {"Category": ["dim_date.month_start"], "Y": ["[Unranked Hours]"],
                "Tooltips": ["[Practice Days]", "[Unranked Games]"]}, no_legend()),
        visual("clusteredColumnChart", (412, 472, 340, 232), "Win rate by length of day",
               {"Category": [("fact_practice.day_length", "Length of day")], "Y": ["[Unranked Win Rate]"],
                "Tooltips": ["[Practice Days]", "[Unranked Games]"]}, labels(no_legend(percent_axis())),
               sort=("fact_practice.day_length", "Ascending")),
        visual("tableEx", (764, 472, 496, 232), "Every practice day",
               {"Values": [("fact_practice.practice_date", "Date"), ("[Unranked Minutes]", "Minutes"),
                           ("[Unranked Sessions]", "Sessions"), ("[Unranked Games]", "Games"),
                           ("[Unranked Win Rate]", "Win rate")]}, NO_TOTAL,
               sort=("fact_practice.practice_date", "Descending")),
    ]),
    ("matchups", "Matchups & Stages", [
        header("Matchups & Stages", "where do I win and lose, and how do I die?"), *slicers(),
        visual("pivotTable", (20, 142, 700, 280), "Win rate by stage (20+ games): red or blue = clearly off my average",
               {"Rows": [("fact_game.opp_char", "Opponent")], "Columns": [("fact_game.stage", "Stage")],
                "Values": [("[Win Rate by Stage]", "Win rate")]},
               {**measure_color("backColor", "[Win Rate by Stage Color]", "[Win Rate by Stage]"),
                "subTotals": [{"properties": {"columnSubtotals": lit(False)}}]}),
        visual("tableEx", (732, 142, 528, 280), "Weakest matchups first (20+ games): red = clearly below average",
               {"Values": [("fact_game.opp_char", "Opponent"), ("[Win Rate (Min Games)]", "Win rate"), *CI20,
                           ("[Games (Min Games)]", "Games"), ("[Record (Min Games)]", "Record"),
                           ("[Opponents Faced (Min Games)]", "People")]},
               {**measure_color("backColor", "[Win Rate Color]", "[Win Rate (Min Games)]"), **NO_TOTAL},
               sort=("[Win Rate (Min Games)]", "Ascending")),
        visual("clusteredBarChart", (20, 432, 400, 272), "How I die: top 8 moves",
               {"Category": [("fact_stock.kill_move", "Move")], "Y": ["[Deaths (Top 8 Moves)]"]}, labels(no_legend()),
               sort=("[Deaths (Top 8 Moves)]", "Descending")),
        visual("clusteredBarChart", (432, 432, 400, 272), "How I kill: top 8 moves",
               {"Category": [("fact_stock.kill_move", "Move")], "Y": ["[Kills (Top 8 Moves)]"]}, labels(no_legend()),
               sort=("[Kills (Top 8 Moves)]", "Descending")),
        visual("tableEx", (844, 432, 416, 272), "Repeat opponents (10+ games)",
               {"Values": [("dim_opponent.opponent_id", "Opponent"), ("dim_opponent.main_character", "Main"),
                           ("[Repeat Opponent Games]", "Games"), ("[Repeat Opponent Record]", "Record"),
                           ("[Repeat Opponent Win Rate]", "Win rate")]}, NO_TOTAL,
               sort=("[Repeat Opponent Games]", "Descending")),
    ]),
    ("habits", "Habits & Execution", [
        header("Habits & Execution", "what differs between my wins and losses?"), *slicers(),
        visual("pivotTable", (20, 142, 380, 280), "Habits I control: wins vs losses",
               {"Columns": [("fact_game.result", "Result")],
                "Values": ["[L-Cancel Rate]", "[Button Presses per Min]", "[Wavedashes per Min]",
                           "[Rolls per Min]", "[Spotdodges per Min]", "[Missed Tech Rate]",
                           "[Grab Success Rate]"]},
               {"values": [{"properties": {"valuesOnRow": lit(True)}}]}),
        visual("clusteredColumnChart", (412, 142, 418, 280), "Win rate by grab success in the game",
               {"Category": [("fact_game.grab_success_band", "Grabs that connected")], "Y": ["[Win Rate]"],
                "Tooltips": ["[Games]", *CI]}, labels(no_legend(percent_axis())),
               sort=("fact_game.grab_success_band", "Ascending")),
        visual("clusteredColumnChart", (842, 142, 418, 280), "Win rate by wavedashes per minute",
               {"Category": [("fact_game.wavedash_band", "Wavedashes per minute")], "Y": ["[Win Rate]"],
                "Tooltips": ["[Games]", *CI]}, labels(no_legend(percent_axis())),
               sort=("fact_game.wavedash_band", "Ascending")),
        visual("pivotTable", (20, 432, 760, 272), "Neutral and punish by matchup (how games went, not why)",
               {"Rows": [("fact_game.opp_char", "Opponent")],
                "Values": ["[Games]", "[Neutral Win Ratio]", "[Damage per Opening]", "[Opp Damage per Opening]",
                           "[Openings per Kill]", "[Opp Openings per Kill]"]}, sort=("[Games]", "Descending")),
        card((792, 432, 228, 84), "I take first stock", "[First Stock Rate]"),
        card((792, 526, 228, 84), "Win rate after taking it", "[Win Rate When Taking First Stock]"),
        card((792, 620, 228, 84), "Win rate after losing it", "[Win Rate When Losing First Stock]"),
        text((1032, 432, 228, 272), [
            ("How to read this page", {**BODY, "fontWeight": "bold"}),
            ("Pick one opponent character first: matchups differ, so mixing them can mislead.", BODY),
            ("Differences are associations, not proof of cause: stronger opponents also make grabs and "
             "movement harder.", BODY),
            ("Look for 30+ games in each group.", BODY)]),
    ]),
    ("data_quality", "Data Quality", [
        header("Data Quality", "can I trust these numbers?"),
        slicer((20, 68, 420, 64), "Date range", "dim_date.date", "Between", sync=False),
        card((452, 68, 500, 64), None, "[Data Status]"),
        card((964, 68, 296, 64), None, "[Last Refresh]"),
        card((20, 142, 236, 84), "Replays read", "[Replays]"),
        card((268, 142, 236, 84), "Unranked Marth games", "[Valid Replays]"),
        card((516, 142, 236, 84), "Not counted", "[Excluded Replays]"),
        card((764, 142, 236, 84), "Checks passed", "[Checks Passed]"),
        card((1012, 142, 248, 84), "Checks with warnings", "[Checks Warning]"),
        visual("tableEx", (20, 236, 820, 468), "Automated checks",
               {"Values": [("dq_results.check_id", "ID"), ("dq_results.check_name", "Check"),
                           ("dq_results.severity", "Severity"), ("dq_results.status", "Status"),
                           ("dq_results.failing_rows", "Rows"), ("dq_results.examples", "Examples")]},
               {**measure_color("fontColor", "[Check Status Color]", "dq_results.status"), **NO_TOTAL},
               sort=("dq_results.check_id", "Ascending")),
        visual("clusteredBarChart", (852, 236, 408, 228), "Replays by status",
               {"Category": [("fact_replay.status", "Status")], "Y": ["[Replays]"]}, labels(no_legend()),
               sort=("[Replays]", "Descending")),
        visual("columnChart", (852, 474, 408, 230), "Replays per month (gaps can mean missing files)",
               {"Category": ["dim_date.month_start"], "Y": ["[Replays]"], "Series": ["fact_replay.status"]}),
    ]),
]


def build_report():
    d = REPORT / "definition"
    write_json(REPORT / "definition.pbir", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
        "version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    write_json(d / "version.json", {"$schema": f"{SCHEMA}/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    write_json(d / "report.json", {
        "$schema": f"{SCHEMA}/report/2.0.0/schema.json",
        "themeCollection": {"customTheme": {"name": "melee_theme.json", "reportVersionAtImport": "5.61",
                                            "type": "RegisteredResources"}},
        "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources", "items": [
            {"name": "melee_theme.json", "path": "melee_theme.json", "type": "CustomTheme"}]}]})
    theme = REPORT / "StaticResources" / "RegisteredResources" / "melee_theme.json"
    theme.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(HERE / "melee_theme.json", theme)
    write_json(d / "pages" / "pages.json", {"$schema": f"{SCHEMA}/pagesMetadata/1.0.0/schema.json",
                                            "pageOrder": [p[0] for p in PAGES], "activePageName": PAGES[0][0]})
    n = 0
    for name, title, visuals in PAGES:
        write_json(d / "pages" / name / "page.json", {
            "$schema": f"{SCHEMA}/page/2.0.0/schema.json", "name": name, "displayName": title,
            "displayOption": "FitToPage", "height": 720, "width": 1280})
        for i, ((x, y, w, h), v) in enumerate(visuals):
            vid = f"{name}_{i:02d}_{v['visualType']}"
            write_json(d / "pages" / name / "visuals" / vid / "visual.json", {
                "$schema": f"{SCHEMA}/visualContainer/2.0.0/schema.json", "name": vid,
                "position": {"x": x, "y": y, "z": i * 1000, "height": h, "width": w, "tabOrder": i * 1000},
                "visual": v})
            n += 1
    return len(PAGES), n


def main():
    if "--path-only" in sys.argv:           # after cloning or moving the project
        write_export_path()
        print("Updated the exports folder path")
        return
    for folder in (MODEL, REPORT):          # generated output only
        if folder.exists():
            shutil.rmtree(folder)
    tables, measures = build_model()
    pages, visuals = build_report()
    write_json(HERE / f"{NAME}.pbip", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0", "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
        "settings": {"enableAutoRecovery": True}})
    print(f"Wrote powerbi/{NAME}.pbip: {tables} tables, {measures} measures, {pages} pages, {visuals} visuals")


if __name__ == "__main__":
    main()
