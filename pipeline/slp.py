"""
Minimal Slippi (.slp) replay parser — standard library only.

Follows the Slippi replay spec (github.com/project-slippi/slippi-wiki/blob/master/SPEC.md).
Reads only what this project needs: game settings, per-frame pre/post data for each
player, the game-end event, and the UBJSON metadata block.

Usage:
    from slp import read_slp
    game = read_slp("Game_20250102T165436.slp")
    game.settings, game.metadata, game.end, game.pre_frames, game.post_frames
"""
from __future__ import annotations

import struct
import unicodedata
from dataclasses import dataclass, field

# ---------------------------------------------------------------- event codes
EV_PAYLOADS = 0x35
EV_GAME_START = 0x36
EV_PRE_FRAME = 0x37
EV_POST_FRAME = 0x38
EV_GAME_END = 0x39


# ---------------------------------------------------------------- UBJSON (metadata only)
class _UBJ:
    """Just enough UBJSON to read the .slp wrapper and its metadata object."""

    INT_TYPES = {b"i": ">b", b"U": ">B", b"I": ">h", b"l": ">i", b"L": ">q"}

    def __init__(self, buf: bytes, pos: int = 0):
        self.buf, self.pos = buf, pos

    def _take(self, n: int) -> bytes:
        out = self.buf[self.pos:self.pos + n]
        self.pos += n
        return out

    def _int(self, marker: bytes) -> int:
        fmt = self.INT_TYPES[marker]
        return struct.unpack(fmt, self._take(struct.calcsize(fmt)))[0]

    def _length(self) -> int:
        return self._int(self._take(1))

    def value(self, marker: bytes | None = None):
        m = marker or self._take(1)
        if m in self.INT_TYPES:
            return self._int(m)
        if m == b"d":
            return struct.unpack(">f", self._take(4))[0]
        if m == b"D":
            return struct.unpack(">d", self._take(8))[0]
        if m == b"S":
            return self._take(self._length()).decode("utf-8", errors="replace")
        if m == b"T":
            return True
        if m == b"F":
            return False
        if m == b"Z":
            return None
        if m == b"{":
            obj = {}
            while self.buf[self.pos:self.pos + 1] != b"}":
                key = self._take(self._length()).decode("utf-8", errors="replace")
                obj[key] = self.value()
            self.pos += 1
            return obj
        if m == b"[":
            # optimized container: [$<type>#<count>
            if self.buf[self.pos:self.pos + 1] == b"$":
                self.pos += 1
                typ = self._take(1)
                assert self._take(1) == b"#"
                count = self._length()
                if typ == b"U":  # byte array (the 'raw' event stream)
                    return self._take(count)
                return [self.value(typ) for _ in range(count)]
            arr = []
            while self.buf[self.pos:self.pos + 1] != b"]":
                arr.append(self.value())
            self.pos += 1
            return arr
        raise ValueError(f"Unsupported UBJSON marker {m!r} at byte {self.pos - 1}")


# ---------------------------------------------------------------- helpers
def _fixed_str(raw: bytes) -> str:
    """Decode a null-padded Shift-JIS string and normalise full-width characters."""
    raw = raw.split(b"\x00", 1)[0]
    try:
        s = raw.decode("shift_jis")
    except UnicodeDecodeError:
        s = raw.decode("latin-1")
    return unicodedata.normalize("NFKC", s)


class _Reader:
    """Read typed big-endian fields from one event, returning None past the payload
    end (older replay versions have shorter payloads)."""

    def __init__(self, buf: bytes, start: int, size: int):
        self.buf, self.start, self.size = buf, start, size

    def get(self, fmt: str, offset: int):
        n = struct.calcsize(fmt)
        if offset + n > self.size + 1:  # +1: offsets in the spec include the command byte
            return None
        return struct.unpack_from(">" + fmt, self.buf, self.start + offset)[0]

    def raw(self, offset: int, n: int) -> bytes | None:
        if offset + n > self.size + 1:
            return None
        return self.buf[self.start + offset:self.start + offset + n]


# ---------------------------------------------------------------- result container
@dataclass
class Game:
    path: str
    version: str = ""
    settings: dict = field(default_factory=dict)
    players: list = field(default_factory=list)      # one dict per occupied port
    metadata: dict = field(default_factory=dict)
    end: dict | None = None                           # None => replay has no Game End event
    pre_frames: list = field(default_factory=list)    # list of tuples, see PRE_COLS
    post_frames: list = field(default_factory=list)   # list of tuples, see POST_COLS
    raw_size: int = 0


PRE_COLS = ["frame", "port", "is_follower", "action_state", "joy_x", "joy_y",
            "cstick_x", "cstick_y", "trigger", "physical_buttons", "percent"]

POST_COLS = ["frame", "port", "is_follower", "internal_char", "action_state", "x", "y",
             "facing", "percent", "shield", "last_attack_landed", "combo_count",
             "last_hit_by", "stocks", "state_age", "hitstun", "airborne",
             "jumps_left", "l_cancel", "hurtbox"]


# ---------------------------------------------------------------- main entry point
def read_slp(path: str, skip_frames: bool = False, header_only: bool = False) -> Game:
    """header_only stops after the Game Start event (settings, players, metadata)."""
    with open(path, "rb") as f:
        buf = f.read()

    ubj = _UBJ(buf)
    assert ubj._take(1) == b"{", "Not a .slp file (missing UBJSON object)"
    raw, metadata = b"", {}
    while ubj.buf[ubj.pos:ubj.pos + 1] not in (b"}", b""):
        key = ubj._take(ubj._length()).decode()
        if key == "raw":
            # raw length can be 0 for replays that were still being written
            raw = ubj.value()
        elif key == "metadata":
            metadata = ubj.value()
        else:
            ubj.value()

    game = Game(path=path, metadata=metadata, raw_size=len(raw))
    if not raw:
        return game

    # --- event payload sizes
    assert raw[0] == EV_PAYLOADS, "Raw stream must begin with Event Payloads"
    info_size = raw[1]
    sizes = {EV_PAYLOADS: info_size}
    for i in range(2, info_size + 1, 3):
        cmd = raw[i]
        sizes[cmd] = struct.unpack_from(">H", raw, i + 1)[0]

    pos = 0
    n = len(raw)
    while pos < n:
        cmd = raw[pos]
        size = sizes.get(cmd)
        if size is None:  # unknown command: stream is corrupt from here
            break
        if pos + 1 + size > n:  # truncated final event (crash / disconnect)
            break
        r = _Reader(raw, pos, size)

        if cmd == EV_GAME_START:
            v = r.raw(1, 3)
            game.version = ".".join(str(b) for b in v)
            game.settings = {
                "is_teams": bool(r.get("B", 0xD)),
                "stage_id": r.get("H", 0x13),
                "is_pal": bool(r.get("B", 0x1A1) or 0),
                "match_id": _fixed_str(r.raw(0x2BE, 51) or b""),
                "game_number": r.get("I", 0x2F1),
                "tiebreak_number": r.get("I", 0x2F5),
            }
            for port in range(4):
                ptype = r.get("B", 0x66 + 0x24 * port)
                if ptype == 3:  # empty slot
                    continue
                game.players.append({
                    "port": port,
                    "external_char": r.get("B", 0x65 + 0x24 * port),
                    "player_type": ptype,               # 0 human, 1 CPU, 2 demo
                    "start_stocks": r.get("B", 0x67 + 0x24 * port),
                    "costume": r.get("B", 0x68 + 0x24 * port),
                    "display_name": _fixed_str(r.raw(0x1A5 + 0x1F * port, 31) or b""),
                    "connect_code": _fixed_str(r.raw(0x221 + 0xA * port, 10) or b""),
                })
            if header_only:
                break

        elif cmd == EV_PRE_FRAME and not skip_frames:
            game.pre_frames.append((
                r.get("i", 0x1), r.get("B", 0x5), r.get("B", 0x6), r.get("H", 0xB),
                r.get("f", 0x19), r.get("f", 0x1D), r.get("f", 0x21), r.get("f", 0x25),
                r.get("f", 0x29), r.get("H", 0x31), r.get("f", 0x3C),
            ))

        elif cmd == EV_POST_FRAME and not skip_frames:
            game.post_frames.append((
                r.get("i", 0x1), r.get("B", 0x5), r.get("B", 0x6), r.get("B", 0x7),
                r.get("H", 0x8), r.get("f", 0xA), r.get("f", 0xE), r.get("f", 0x12),
                r.get("f", 0x16), r.get("f", 0x1A), r.get("B", 0x1E), r.get("B", 0x1F),
                r.get("B", 0x20), r.get("B", 0x21), r.get("f", 0x22), r.get("f", 0x2B),
                r.get("B", 0x2F), r.get("B", 0x32), r.get("B", 0x33), r.get("B", 0x34),
            ))

        elif cmd == EV_GAME_END:
            placements = [r.get("b", 0x3 + i) for i in range(4)]
            game.end = {
                "method": r.get("B", 0x1),          # 1 TIME, 2 GAME, 7 NO_CONTEST (0/3 = older)
                "lras_initiator": r.get("b", 0x2),  # port that pressed L+R+A+Start, -1 none
                "placements": placements if None not in placements else None,
            }

        pos += 1 + size

    return game
