"""
Compare this project's stats with Slippi's own stats library on a random sample of games.

    cd reconciliation && npm install && cd ..      # once; needs Node.js
    python reconciliation/compare.py               # 400 random games, about 90 seconds

Writes reconciliation/results.csv (one row per stat). Run it after any change to the parser.
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "pipeline"))
from build_dataset import parse_codes  # noqa: E402

STATS = ["won", "kills", "damage_dealt", "openings", "neutral_wins", "counter_hits",
         "l_cancel_success", "l_cancel_fail", "wavedashes", "wavelands", "rolls", "spotdodges",
         "ledge_grabs", "grab_attempts", "grabs_landed", "missed_techs", "ground_techs"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--games", type=int, default=400)
    ap.add_argument("--seed", type=int, default=11, help="change it to draw a different sample")
    ap.add_argument("--node", default=shutil.which("node") or "node")
    args = ap.parse_args()

    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    where = {p.name: str(p) for d in cfg["replays"] for p in Path(d).rglob("*.slp")}
    games = pd.read_csv(ROOT / "data" / "games.csv", low_memory=False)
    games = games[games.is_valid & games.file_name.isin(where)]
    games = games.sample(min(args.games, len(games)), random_state=args.seed)
    games["path"] = games.file_name.map(where)

    with tempfile.TemporaryDirectory() as tmp:
        jobs = []
        for k in range(4):
            src, dst = Path(tmp) / f"in{k}.json", Path(tmp) / f"out{k}.json"
            src.write_text(json.dumps({"files": games.path.tolist()[k::4], "me": sorted(parse_codes(cfg["me"]))}))
            jobs.append((dst, subprocess.Popen([args.node, "--no-warnings", str(HERE / "slippi_stats.cjs"),
                                                str(src), str(dst)], stderr=subprocess.DEVNULL)))
        if any(p.wait() for _, p in jobs):
            sys.exit("slippi-js failed: run 'npm install' in reconciliation/ first")
        slippi = pd.concat([pd.read_json(dst) for dst, _ in jobs])

    ours = pd.read_csv(ROOT / "data" / "player_games.csv", low_memory=False).merge(games[["game_id", "path"]], on="game_id")
    ours["ground_techs"] = ours.techs_in_place + ours.tech_rolls
    both = ours.merge(slippi, on=["path", "is_me"], suffixes=("", "_slippi"), validate="1:1")
    rows = []
    for s in STATS:
        a, b = both[s].astype(float), both[f"{s}_slippi"].astype(float)
        rows.append({"stat": s, "player_games": len(both), "exact_match": round(((a - b).abs() < 0.11).mean(), 4),
                     "ours_total": round(a.sum(), 1), "slippi_total": round(b.sum(), 1),
                     "total_difference": round(a.sum() / b.sum() - 1, 4)})
    out = pd.DataFrame(rows)
    out.to_csv(HERE / "results.csv", index=False)
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()
