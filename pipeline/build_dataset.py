"""
Turn a folder of Slippi replays into analysis-ready CSVs.

    python build_dataset.py <replay_folder> [...] [--me "ABCD#123,ABCD#456"] [--character Marth] [--out data/]

Outputs (one row per ...):
    games.csv           game           — stage, length, how it ended, validity
    player_games.csv    player x game  — character, result, neutral/punish/tech/defense stats
    stocks.csv          stock lost     — percent at death, kill move, stock duration
    validation_log.csv  rule hit       — why a replay was excluded or flagged

Opponent connect codes and names are replaced with anonymous IDs (opp_xxxxxxxx).
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import os
import pickle
import secrets
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

from slp import POST_COLS, PRE_COLS, read_slp

# ---------------------------------------------------------------- reference data
CHARACTERS = {  # external character IDs (game start event)
    0: "Captain Falcon", 1: "Donkey Kong", 2: "Fox", 3: "Mr. Game & Watch", 4: "Kirby",
    5: "Bowser", 6: "Link", 7: "Luigi", 8: "Mario", 9: "Marth", 10: "Mewtwo", 11: "Ness",
    12: "Peach", 13: "Pikachu", 14: "Ice Climbers", 15: "Jigglypuff", 16: "Samus",
    17: "Yoshi", 18: "Zelda", 19: "Sheik", 20: "Falco", 21: "Young Link", 22: "Dr. Mario",
    23: "Roy", 24: "Pichu", 25: "Ganondorf",
}
STAGES = {
    2: "Fountain of Dreams", 3: "Pokémon Stadium", 8: "Yoshi's Story", 28: "Dream Land",
    31: "Battlefield", 32: "Final Destination",
}
MOVES = {
    1: "Misc", 2: "Jab 1", 3: "Jab 2", 4: "Jab 3", 5: "Rapid Jabs", 6: "Dash Attack",
    7: "Forward Tilt", 8: "Up Tilt", 9: "Down Tilt", 10: "Forward Smash", 11: "Up Smash",
    12: "Down Smash", 13: "Neutral Air", 14: "Forward Air", 15: "Back Air", 16: "Up Air",
    17: "Down Air", 18: "Neutral B", 19: "Side B", 20: "Up B", 21: "Down B",
    50: "Getup Attack", 51: "Getup Attack (Slow)", 52: "Pummel", 53: "Forward Throw",
    54: "Back Throw", 55: "Up Throw", 56: "Down Throw", 61: "Ledge Attack (Slow)",
    62: "Ledge Attack",
}
END_METHODS = {1: "time", 2: "game", 3: "game", 7: "no_contest"}

# action-state IDs (Melee internal)
JUMPSQUAT, LANDING_SPECIAL = 24, 43
AERIAL_LANDINGS, EDGE_CANCELS = range(70, 75), {29, 245}   # then falling or teetering
ROLLS, SPOTDODGE, AIRDODGE, LEDGE_GRAB = {233, 234}, 235, 236, 252
TECH_IN_PLACE, TECH_ROLLS, WALL_TECHS, MISSED_TECHS = 199, {200, 201}, {202, 203}, {183, 191}
GRAB_ATTEMPTS, GRABBED = {212, 214}, {223, 226}
# punish rules follow Slippi's own stats code (slippi-js), checked in docs/reconciliation.md
STUNNED = (set(range(75, 92)) | {38, 185, 193} | set(range(223, 233))  # damaged, grabbed
           | (set(range(266, 305)) - {293}) | set(range(327, 339)))  # command-grabbed
IN_CONTROL = set(range(14, 25)) | set(range(39, 42)) | set(range(45, 65)) | {212}

FIRST_PLAYABLE_FRAME = -39
MIN_GAME_SECONDS = 30
CONVERSION_RESET_FRAMES = 45   # same reset window Slippi uses for punishes
BUTTON_MASK = 0x0F70           # A B X Y Z L R (no D-pad / Start)


# fixed CSV layouts (must match schema.sql)
GAME_COLS = ["game_id", "file_name", "start_at", "stage", "duration_s", "match_mode",
             "game_number", "replay_version", "rollback_frames", "end_method", "ended_by_quit",
             "quitter", "quitter_stock_lead", "is_valid", "invalid_reason"]
PLAYER_COLS = ["game_id", "is_me", "player_id", "opponent_id", "character", "opp_character",
               "won", "stocks_remaining", "stocks_taken", "kills", "opp_self_destructs",
               "took_first_stock", "damage_dealt", "openings", "neutral_wins", "counter_hits",
               "trades", "neutral_win_ratio", "damage_per_opening", "openings_per_kill",
               "l_cancel_success", "l_cancel_fail", "l_cancel_rate", "button_presses_per_min",
               "wavedashes", "wavelands", "airdodges", "rolls", "spotdodges", "ledge_grabs",
               "techs_in_place", "tech_rolls", "wall_techs", "missed_techs", "grab_attempts",
               "grabs_landed"]
STOCK_COLS = ["game_id", "victim_is_me", "stock_number", "death_frame", "percent_at_death",
              "stock_duration_s", "killed_by", "kill_move"]
LOG_COLS = ["game_id", "file_name", "rule", "detail"]
INT_COLS = {"game_number", "rollback_frames", "quitter_stock_lead", "stocks_remaining",
            "stocks_taken", "kills", "opp_self_destructs", "openings", "neutral_wins",
            "counter_hits", "trades", "l_cancel_success", "l_cancel_fail", "wavedashes",
            "wavelands", "airdodges", "rolls", "spotdodges", "ledge_grabs", "techs_in_place",
            "tech_rolls", "wall_techs", "missed_techs", "grab_attempts", "grabs_landed",
            "stock_number", "death_frame"}


ROOT = Path(__file__).resolve().parent.parent
SALT_FILE = ROOT / ".anon_salt"        # secret, git-ignored; deleting it changes every opponent ID
CACHE_FILE = ROOT / ".cache" / "parsed.pkl"
_SALT: bytes | None = None


def salt() -> bytes:
    global _SALT
    if _SALT is None:
        if not SALT_FILE.exists():
            SALT_FILE.write_text(secrets.token_hex(32))
        _SALT = SALT_FILE.read_text().strip().encode()
    return _SALT


def anon(code: str) -> str:
    """Keyed hash: without the secret salt, IDs can't be matched to guessed connect codes."""
    return "opp_" + hmac.new(salt(), code.encode(), hashlib.sha256).hexdigest()[:10]


def parse_codes(me) -> set[str]:
    """'ABCD#123,ABCD#456' or a list -> set of connect codes (case-insensitive)."""
    parts = me.split(",") if isinstance(me, str) else (me or [])
    return {c.strip().upper() for c in parts if c.strip()}


def entries(states: np.ndarray, targets) -> np.ndarray:
    """Boolean array: True on the first frame of entering any state in `targets`."""
    inside = np.isin(states, list(targets) if isinstance(targets, (set, list)) else [targets])
    prev = np.concatenate([[False], inside[:-1]])
    return inside & ~prev


# ---------------------------------------------------------------- per-game processing
def frame_table(rows, cols) -> tuple[pd.DataFrame, int]:
    df = pd.DataFrame(rows, columns=cols)
    df = df[df.is_follower == 0]                     # drop Ice Climbers' Nana
    before = len(df)
    df = df.drop_duplicates(["frame", "port"], keep="last")  # rollback: last copy wins
    return df, before - len(df)


def process_game(path: str, me_codes: set[str], my_character: str | None = None):
    log = []
    g = read_slp(path, header_only=True)   # cheap checks first; frames only if in scope
    file_id = hashlib.sha1(Path(path).read_bytes()).hexdigest()[:12]
    base = {"game_id": file_id, "file_name": Path(path).name}
    start_at = g.metadata.get("startAt")

    def invalid(reason, detail=""):
        log.append({**base, "rule": reason, "detail": detail})
        return {**base, "start_at": start_at, "is_valid": False, "invalid_reason": reason}, [], []

    if g.raw_size == 0 or not g.players:
        return invalid("empty_replay") + (log,)
    humans = [p for p in g.players if p["player_type"] == 0]
    if len(g.players) != 2 or len(humans) != 2 or g.settings["is_teams"]:
        return invalid("not_1v1_humans", f"{len(g.players)} players, {len(humans)} human") + (log,)

    codes = [p["connect_code"] for p in g.players]
    mine = [c for c in codes if c.upper() in me_codes]
    if len(mine) != 1:
        return invalid("me_not_in_game", "both players are me" if mine else "") + (log,)
    me_code = mine[0]
    my_char = CHARACTERS.get(g.players[codes.index(me_code)]["external_char"])
    if my_character and my_char != my_character:
        return invalid("other_character", str(my_char)) + (log,)

    g = read_slp(path)
    if not g.post_frames:
        return invalid("empty_replay") + (log,)

    post, rb_post = frame_table(g.post_frames, POST_COLS)
    pre, _ = frame_table(g.pre_frames, PRE_COLS)
    if rb_post:
        log.append({**base, "rule": "rollback_frames_removed", "detail": str(rb_post)})

    last_frame = int(post.frame.max())
    duration_s = round((last_frame - FIRST_PLAYABLE_FRAME) / 60, 1)
    match_id = g.settings["match_id"] or ""
    mode = match_id.split("-")[0].replace("mode.", "") if match_id.startswith("mode.") else "unknown"
    game_row = {
        **base,
        "start_at": g.metadata.get("startAt"),
        "stage": STAGES.get(g.settings["stage_id"], f"stage_{g.settings['stage_id']}"),
        "duration_s": duration_s,
        "match_mode": mode,
        "match_key": f"{match_id}|{g.settings['game_number']}|{g.settings['tiebreak_number']}",
        "game_number": g.settings["game_number"],
        "replay_version": g.version,
        "rollback_frames": rb_post,
        "end_method": END_METHODS.get(g.end["method"], "unknown") if g.end else None,
        "ended_by_quit": bool(g.end and g.end["lras_initiator"] is not None and g.end["lras_initiator"] >= 0),
        "is_valid": True,
        "invalid_reason": None,
    }

    # ---- align both players' frames into arrays
    ports = [p["port"] for p in g.players]
    frames = np.arange(post.frame.min(), last_frame + 1)
    P = {}
    for port in ports:
        po = post[post.port == port].set_index("frame").reindex(frames).ffill()
        pr = pre[pre.port == port].set_index("frame").reindex(frames).ffill()
        P[port] = {
            "state": po.action_state.to_numpy().astype(int),
            "pct": po.percent.to_numpy(),
            "stocks": po.stocks.to_numpy().astype(int),
            "last_attack": po.last_attack_landed.to_numpy(),
            "lcancel": po.l_cancel.to_numpy(),
            "age": po.state_age.to_numpy(),
            "y": po.y.to_numpy(),
            "buttons": pr.physical_buttons.fillna(0).to_numpy().astype(int),
        }

    # ---- result
    a, b = ports
    end = g.end
    final = {p: (P[p]["stocks"][-1], P[p]["pct"][-1]) for p in ports}
    winner, quitter = None, None
    if end is None:
        game_row.update(is_valid=False, invalid_reason="no_game_end")
        log.append({**base, "rule": "no_game_end", "detail": "crash, disconnect, or still recording"})
    else:
        if game_row["ended_by_quit"]:
            quitter = end["lras_initiator"]
            winner = b if quitter == a else a
            diff = final[quitter][0] - final[winner][0]
            log.append({**base, "rule": "ended_by_quit",
                        "detail": f"quitter stock lead at quit: {diff:+d}"})
            game_row["quitter_stock_lead"] = int(diff)
        elif end["placements"] and 0 in end["placements"][:4]:
            winner = end["placements"].index(0)
        else:  # older replays / timeouts: most stocks, then lowest percent
            winner = max(ports, key=lambda p: (final[p][0], -final[p][1]))
    if duration_s < MIN_GAME_SECONDS:
        game_row.update(is_valid=False, invalid_reason="too_short")
        log.append({**base, "rule": "too_short", "detail": f"{duration_s}s"})
    game_row["quitter"] = None if quitter is None else ("me" if codes[ports.index(quitter)] == me_code else "opp")

    # ---- deaths, hits, conversions (joint loop over frames)
    n = len(frames)
    dmg = {}                                              # damage p took this frame
    death, stunned, control = {}, {}, {}
    for p in ports:
        dmg[p] = np.diff(P[p]["pct"], prepend=P[p]["pct"][0])
        death[p] = np.diff(P[p]["stocks"], prepend=P[p]["stocks"][0]) < 0
        stunned[p] = np.isin(P[p]["state"], list(STUNNED))
        control[p] = np.isin(P[p]["state"], list(IN_CONTROL))

    other = {a: b, b: a}
    open_conv = {p: None for p in ports}   # conversion currently being done TO player p
    reset = {p: 0 for p in ports}          # frames since p got back in control
    conversions = []                       # dicts: attacker, defender, start, end, damage, type
    stocks_rows = []
    stock_start = {p: 0 for p in ports}

    for i in range(n):
        for d in ports:  # d = defender
            atk = other[d]
            if stunned[d][i]:
                if open_conv[d] is None:
                    open_conv[d] = {"attacker": atk, "defender": d, "start": i, "end": None,
                                    "damage": 0.0, "last_move": None, "type": None}
                    conversions.append(open_conv[d])
                if dmg[d][i] > 0:
                    open_conv[d]["damage"] += dmg[d][i]
                    open_conv[d]["last_move"] = int(P[atk]["last_attack"][i])
                reset[d] = 0
            conv = open_conv[d]
            if conv is not None and (reset[d] > 0 or (control[d][i] and not stunned[d][i])):
                reset[d] += 1              # once started, the clock runs until the next hit

            if death[d][i]:
                move = None
                if conv is not None and conv["last_move"] is not None:
                    move = MOVES.get(conv["last_move"], f"move_{conv['last_move']}")
                stocks_rows.append({
                    "game_id": file_id,
                    "victim_is_me": codes[ports.index(d)] == me_code,
                    "stock_number": int(P[d]["stocks"][i - 1]) if i else None,
                    "death_frame": int(frames[i]),
                    "percent_at_death": round(float(P[d]["pct"][i - 1]), 1),
                    "stock_duration_s": round((i - stock_start[d]) / 60, 1),
                    "killed_by": "self_destruct" if conv is None else "opponent",
                    "kill_move": move if conv is None or move else "Unknown",
                })
                stock_start[d] = i
            if conv is not None and (death[d][i] or reset[d] > CONVERSION_RESET_FRAMES):
                conv["end"] = i
                open_conv[d], reset[d] = None, 0

    # opening types, in start order
    last_end = {p: None for p in ports}    # end of the latest conversion done TO player p
    starts = Counter(c["start"] for c in conversions)
    for conv in sorted(conversions, key=lambda c: c["start"]):
        last_end[conv["defender"]] = conv["end"]
        if starts[conv["start"]] == 2:
            conv["type"] = "trade"
            continue
        # Slippi looks up the attacker, or the defender when no damage was dealt (e.g. a dropped grab)
        prior = last_end[conv["attacker"] if conv["last_move"] is not None else conv["defender"]]
        conv["type"] = "counter_hit" if prior is not None and prior > conv["start"] else "neutral_win"

    first_death = min((s["death_frame"], s["victim_is_me"]) for s in stocks_rows) if stocks_rows else None

    # ---- per-player rows
    playing = frames >= FIRST_PLAYABLE_FRAME
    minutes = playing.sum() / 3600
    player_rows = []
    for p in ports:
        q = other[p]
        st = P[p]["state"]
        info = g.players[ports.index(p)]
        is_me = info["connect_code"] == me_code
        my_conv = [c for c in conversions if c["attacker"] == p]
        kills = sum(1 for s in stocks_rows
                    if s["victim_is_me"] != is_me and s["killed_by"] == "opponent")
        opp_sds = sum(1 for s in stocks_rows
                      if s["victim_is_me"] != is_me and s["killed_by"] == "self_destruct")
        lc = P[p]["lcancel"]
        # one attempt per aerial landing; sliding off an edge skips the lag, so it isn't a miss
        age = P[p]["age"]
        starts_at = np.flatnonzero(np.concatenate([[True], (st[1:] != st[:-1]) | (age[1:] < age[:-1])]))
        next_state = np.append(st[starts_at[1:]], -1)
        landing = np.isin(st[starts_at], list(AERIAL_LANDINGS))
        lc_ok = int((landing & (lc[starts_at] == 1)).sum())
        lc_fail = int((landing & (lc[starts_at] == 2) & ~np.isin(next_state, list(EDGE_CANCELS))).sum())
        btn = P[p]["buttons"] & BUTTON_MASK
        presses = sum(bin(int(x)).count("1") for x in (btn & ~np.concatenate([[0], btn[:-1]]))[playing])

        # special landing out of a jump or airdodge. Frame-perfect wavedashes go straight from
        # jumpsquat to landing, so an airdodge frame is not required.
        wd = wl = 0
        y = P[p]["y"]
        for f in np.flatnonzero(entries(st, LANDING_SPECIAL)):
            if f == 0 or not (JUMPSQUAT <= st[f - 1] <= 34 or st[f - 1] == AIRDODGE):
                continue
            recent = st[max(0, f - 14):f + 1]
            if AIRDODGE in recent and len(np.unique(recent)) == 2:
                continue                       # a long airdodge that happened to land
            squat = np.flatnonzero(recent == JUMPSQUAT)
            if len(squat) == 0:
                wl += 1
                continue
            jump_frames = ((recent > JUMPSQUAT) & (recent <= 34)).sum()
            rose = abs(y[f] - y[f - len(recent) + 1 + squat[-1]]) > 0.1
            if jump_frames >= 5 and rose:      # jumped to a platform, then landed on it
                wl += 1
            else:
                wd += 1

        opp_code = g.players[ports.index(q)]["connect_code"]
        neutral = [c for c in my_conv if c["type"] == "neutral_win"]
        opp_neutral = [c for c in conversions if c["attacker"] == q and c["type"] == "neutral_win"]
        dmg_dealt = float(sum(c["damage"] for c in my_conv))
        player_rows.append({
            "game_id": file_id,
            "is_me": is_me,
            "player_id": "me" if is_me else anon(info["connect_code"]),
            "opponent_id": "me" if opp_code == me_code else anon(opp_code),
            "character": CHARACTERS.get(info["external_char"], str(info["external_char"])),
            "opp_character": CHARACTERS.get(g.players[ports.index(q)]["external_char"]),
            "won": None if winner is None else p == winner,
            "stocks_remaining": int(P[p]["stocks"][-1]),
            "stocks_taken": kills + opp_sds,
            "kills": kills,
            "opp_self_destructs": opp_sds,
            "took_first_stock": None if first_death is None else (first_death[1] != is_me),
            "damage_dealt": round(dmg_dealt, 1),
            "openings": len(my_conv),
            "neutral_wins": len(neutral),
            "counter_hits": sum(c["type"] == "counter_hit" for c in my_conv),
            "trades": sum(c["type"] == "trade" for c in my_conv),
            "neutral_win_ratio": round(len(neutral) / max(1, len(neutral) + len(opp_neutral)), 3),
            "damage_per_opening": round(dmg_dealt / max(1, len(my_conv)), 1),
            "openings_per_kill": round(len(my_conv) / kills, 2) if kills else None,
            "l_cancel_success": lc_ok,
            "l_cancel_fail": lc_fail,
            "l_cancel_rate": round(lc_ok / (lc_ok + lc_fail), 3) if lc_ok + lc_fail else None,
            "button_presses_per_min": round(presses / minutes, 1),
            "wavedashes": wd,
            "wavelands": wl,
            "airdodges": int(entries(st, AIRDODGE).sum()),
            "rolls": int(entries(st, ROLLS).sum()),
            "spotdodges": int(entries(st, SPOTDODGE).sum()),
            "ledge_grabs": int(entries(st, LEDGE_GRAB).sum()),
            "techs_in_place": int(entries(st, TECH_IN_PLACE).sum()),
            "tech_rolls": int(entries(st, TECH_ROLLS).sum()),
            "wall_techs": int(entries(st, WALL_TECHS).sum()),
            "missed_techs": int(entries(st, MISSED_TECHS).sum()),
            "grab_attempts": int(entries(st, GRAB_ATTEMPTS).sum()),
            "grabs_landed": int(entries(P[q]["state"], GRABBED).sum()),
        })

    return game_row, player_rows, stocks_rows, log


# ---------------------------------------------------------------- folder driver
def detect_me(paths) -> str:
    """The connect code present in the most replays is assumed to be the owner's."""
    counts = Counter()
    for p in paths:
        try:
            g = read_slp(p, header_only=True)
            counts.update({pl["connect_code"] for pl in g.players if pl["connect_code"]})
        except Exception:
            pass
    if not counts:
        sys.exit("No connect codes found; pass --me CODE")
    code, n = counts.most_common(1)[0]
    print(f"Detected your connect code as {code!r} (in {n}/{len(paths)} replays). "
          "Override with --me if wrong.")
    return code


def _process_file(path: str, me_codes: set[str], my_character: str | None):
    try:
        return process_game(path, me_codes, my_character)
    except Exception as e:  # corrupt or unsupported file: log it, keep going
        base = {"game_id": hashlib.sha1(Path(path).read_bytes()).hexdigest()[:12],
                "file_name": Path(path).name}
        return ({**base, "is_valid": False, "invalid_reason": "parse_error"}, [], [],
                [{**base, "rule": "parse_error", "detail": repr(e)[:200]}])


def _process_batch(batch, me_codes, my_character):
    return [(key, _process_file(key[0], me_codes, my_character)) for key in batch]


def _cache_version(me_codes, my_character) -> str:
    """Changes when the parser, the settings or the salt change, which forces a re-parse."""
    h = hashlib.sha256(repr((sorted(me_codes), my_character)).encode() + salt())
    for f in ("build_dataset.py", "slp.py"):
        h.update((Path(__file__).resolve().parent / f).read_bytes())
    return h.hexdigest()


def _save_cache(version, results):
    CACHE_FILE.parent.mkdir(exist_ok=True)
    tmp = CACHE_FILE.with_suffix(".tmp")
    tmp.write_bytes(pickle.dumps({"version": version, "results": results}))
    tmp.replace(CACHE_FILE)


def parse_all(paths, me_codes, my_character, workers):
    """Parse new or changed files in parallel; reuse cached results for the rest."""
    version, results = _cache_version(me_codes, my_character), {}
    if CACHE_FILE.exists():
        cached = pickle.loads(CACHE_FILE.read_bytes())
        if cached["version"] == version:
            results = cached["results"]
    keys = [(p, os.path.getsize(p), os.path.getmtime(p)) for p in paths]
    todo = [k for k in keys if k not in results]
    print(f"{len(paths)} replays: {len(paths) - len(todo)} already parsed, {len(todo)} to parse")
    if todo:
        batches = [todo[i:i + 16] for i in range(0, len(todo), 16)]
        saved = time.time()
        with ProcessPoolExecutor(min(workers, len(batches))) as ex:
            futures = [ex.submit(_process_batch, b, me_codes, my_character) for b in batches]
            for n, fut in enumerate(as_completed(futures), start=1):
                results.update(fut.result())
                if time.time() - saved > 30:      # an interrupted run resumes from here
                    _save_cache(version, results)
                    saved = time.time()
                    print(f"  {min(n * 16, len(todo))}/{len(todo)}", flush=True)
        _save_cache(version, results)
    return [results[k] for k in keys]


def build(folders, me, out: str, my_character: str | None = None, workers: int | None = None):
    folders = [folders] if isinstance(folders, str) else list(folders)
    paths = sorted({str(p) for f in folders for p in Path(f).rglob("*.slp")})
    if not paths:
        sys.exit(f"No .slp files under {', '.join(folders)}")
    if my_character and my_character not in CHARACTERS.values():
        sys.exit(f"Unknown character {my_character!r}. Options: {', '.join(CHARACTERS.values())}")
    me_codes = parse_codes(me) or parse_codes([detect_me(paths)])
    workers = workers or max(1, min(8, (os.cpu_count() or 2) - 4))
    salt()                                        # create the salt before workers start

    games, players, stocks, logs = [], [], [], []
    for gr, pr, sr, lg in parse_all(paths, me_codes, my_character, workers):
        games.append(gr); players += pr; stocks += sr; logs += lg

    g = pd.DataFrame(games)
    # duplicates: identical file bytes, or the same match/game number saved twice
    dup = g.duplicated("game_id", keep="first")
    if "match_key" in g:
        dup |= g.match_key.notna() & g.duplicated(["match_key", "start_at"], keep="first")
    for _, row in g[dup].iterrows():
        logs.append({"game_id": row.game_id, "file_name": row.file_name,
                     "rule": "duplicate", "detail": ""})
    g.loc[dup, ["is_valid", "invalid_reason"]] = [False, "duplicate"]
    g = g.drop_duplicates("game_id")
    g = g.drop(columns=["match_key"], errors="ignore")
    g["stage"] = g["stage"].str.replace(r"^stage_\d+$", "Other stage", regex=True)   # non-tournament stages

    os.makedirs(out, exist_ok=True)
    tables = {
        "games": (g, GAME_COLS),
        "player_games": (pd.DataFrame(players).drop_duplicates(["game_id", "player_id"]) if players else pd.DataFrame(), PLAYER_COLS),
        "stocks": (pd.DataFrame(stocks).drop_duplicates() if stocks else pd.DataFrame(), STOCK_COLS),
        "validation_log": (pd.DataFrame(logs), LOG_COLS),
    }
    for name, (df, cols) in tables.items():
        df = df.reindex(columns=cols)          # fixed column order for COPY into PostgreSQL
        for c in df.columns:                   # keep integer columns integer when NULLs exist
            if c in INT_COLS:
                df[c] = df[c].astype("Int64")
        df.to_csv(f"{out}/{name}.csv", index=False)

    valid = int(g.is_valid.sum())
    print(f"{len(paths)} replay files -> {len(g)} unique games -> {valid} valid games")
    print(g.invalid_reason.value_counts(dropna=True).to_string() if valid < len(g) else "No games excluded.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", nargs="+")
    ap.add_argument("--me", help="your connect codes, comma separated, e.g. ABCD#123,ABCD#456")
    ap.add_argument("--character", help="only count games where you played this character")
    ap.add_argument("--out", default="data")
    args = ap.parse_args()
    build(args.folder, args.me, args.out, args.character)
