"""Backend mô phỏng để làm GUI khi Engine/Agent/Controller chưa xong (contract §5, §20).

Đọc puzzle JSON theo schema §8.1. Thay cho encoder + DPLL, "KB entails" được tính bằng
cách liệt kê mọi gán 2^(N*N) thỏa các clue đã lật (đủ nhanh cho 3x3, 4x4). Quy ước công
khai/ẩn giống Engine thật: ô chưa lật là UNKNOWN và chưa có clue.

Số liệu SolverStats là số GIẢ suy từ số mô hình còn lại, chỉ để hiển thị.
shortcut: không dùng cho 5x5 trở lên (2^25 mô hình), dùng GameBackendAdapter (src/gui/adapter.py).
"""
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from ..contracts.enums import SATStatus, Status, VerdictOutcome
from ..contracts.errors import InvalidActionError, ProjectError, PuzzleValidationError, SchemaValidationError
from ..contracts.models import CharacterPublic, Clue, PublicState, SolverStats
from ..gui.backend import (AutoReply, AutoStatus, Check, HintReply, KBStats, PuzzleInfo, QueryRow,
                      TraceStep, VerdictReply)
from ..gui.clue_text import cell_index, clue_mentions, region_cells

DEFAULT_DIR = Path(__file__).resolve().parents[2] / "data" / "puzzles"
_CLUE_FIELDS = {
    "FLAVOR": ("text",), "FACT": ("cell", "status"), "SAME": ("cells",), "DIFFERENT": ("cells",),
    "EXACTLY": ("k", "region"), "AT_LEAST": ("k", "region"), "AT_MOST": ("k", "region"),
    "PARITY": ("parity", "region"), "COUNT_COMPARE": ("left_region", "operator", "right_region"),
}


@dataclass
class _Puzzle:
    puzzle_id: str
    size: int
    chars: list[dict]
    clues: dict[str, Clue]
    initial: list[str]
    solution: int  # bit i = ô i (row-major) là tội phạm


def _parse(path: Path) -> _Puzzle:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise SchemaValidationError(f"Không đọc được file JSON: {e}") from e
    try:
        n = raw["size"]
        if not isinstance(n, int) or not 2 <= n <= 4:
            raise SchemaValidationError(f"Backend mô phỏng chỉ mở bàn 2x2 đến 4x4 (nhận {n!r}). Bàn 5x5: chạy `python -m src.main` để dùng backend thật")
        ids = [f"{'ABCD'[c]}{r + 1}" for r in range(n) for c in range(n)]
        chars = raw["characters"]
        if sorted(c["cell_id"] for c in chars) != sorted(ids):
            raise SchemaValidationError(f"characters phải có đúng {n * n} ô, mỗi ô một lần")
        clues = {}
        for c in raw["clues"]:
            cid, typ = c["clue_id"], c["type"]
            if cid in clues:
                raise SchemaValidationError(f"clue_id trùng: {cid}")
            if typ not in _CLUE_FIELDS:
                raise SchemaValidationError(f"Loại clue không hỗ trợ: {typ}")
            missing = [f for f in _CLUE_FIELDS[typ] if f not in c]
            if missing:
                raise SchemaValidationError(f"Clue {cid} thiếu trường {missing}")
            clues[cid] = Clue(cid, typ, {k: v for k, v in c.items() if k not in ("clue_id", "type")})
        for c in chars:
            if c["clue_id"] not in clues:
                raise SchemaValidationError(f"{c['cell_id']} trỏ tới clue không tồn tại: {c['clue_id']}")
            if c["status"] not in ("CRIMINAL", "INNOCENT"):
                raise SchemaValidationError(f"{c['cell_id']} có status không hợp lệ: {c['status']}")
        init = raw["initial_revealed"]
        if len(set(init)) != len(init) or not set(init) <= set(ids):
            raise SchemaValidationError("initial_revealed chứa ô không hợp lệ hoặc trùng nhau")
        sol = sum(1 << cell_index(c["cell_id"], n) for c in chars if c["status"] == "CRIMINAL")
        chars = sorted(chars, key=lambda c: cell_index(c["cell_id"], n))
        return _Puzzle(raw["puzzle_id"], n, chars, clues, list(init), sol)
    except KeyError as e:
        raise SchemaValidationError(f"Thiếu trường bắt buộc: {e.args[0]}") from e
    except (TypeError, ValueError, IndexError, AttributeError) as e:
        raise SchemaValidationError(f"Cấu trúc JSON không đúng schema: {e}") from e


def _compile(clue: Clue, size: int) -> Callable[[int], bool]:
    p, t = clue.params, clue.type
    mask = lambda reg: sum(1 << cell_index(c, size) for c in region_cells(reg, size))  # noqa: E731
    pc = lambda m: (lambda x: (x & m).bit_count())  # noqa: E731
    try:
        if t == "FLAVOR":
            return lambda x: True
        if t == "FACT":
            i, want = cell_index(p["cell"], size), p["status"] == "CRIMINAL"
            return lambda x: bool(x >> i & 1) == want
        if t in ("SAME", "DIFFERENT"):
            a, b = (cell_index(c, size) for c in p["cells"])
            same = t == "SAME"
            return lambda x: ((x >> a ^ x >> b) & 1 == 0) == same
        if t in ("EXACTLY", "AT_LEAST", "AT_MOST"):
            f, k = pc(mask(p["region"])), p["k"]
            return {"EXACTLY": lambda x: f(x) == k, "AT_LEAST": lambda x: f(x) >= k,
                    "AT_MOST": lambda x: f(x) <= k}[t]
        if t == "PARITY":
            f, odd = pc(mask(p["region"])), p["parity"] == "ODD"
            return lambda x: (f(x) % 2 == 1) == odd
        fl, fr = pc(mask(p["left_region"])), pc(mask(p["right_region"]))
        op = {"EQ": int.__eq__, "LT": int.__lt__, "LE": int.__le__, "GT": int.__gt__, "GE": int.__ge__}[p["operator"]]
        return lambda x: op(fl(x), fr(x))
    except (KeyError, ValueError, IndexError) as e:
        raise SchemaValidationError(f"Clue {clue.clue_id} tham chiếu ô/vùng không hợp lệ: {e}") from e


class MockBackend:
    is_mock = True

    def __init__(self, puzzle_dir: Path | str = DEFAULT_DIR):
        self.puzzle_dir = Path(puzzle_dir)
        self._puz: _Puzzle | None = None

    # --- Load / Restart ---------------------------------------------------
    def puzzles(self) -> list[PuzzleInfo]:
        out = []
        for f in sorted(self.puzzle_dir.glob("*.json")):
            try:
                p = _parse(f)
                out.append(PuzzleInfo(str(f), p.puzzle_id, p.size, len(p.chars), clues=len(p.clues)))
            except ProjectError as e:
                out.append(PuzzleInfo(str(f), f.stem, 0, 0, str(e), error_kind=type(e).__name__))
        return out

    def load(self, path: str) -> PublicState:
        puz = _parse(Path(path))
        preds = {cid: _compile(c, puz.size) for cid, c in puz.clues.items()}
        n_all = sum(all(f(x) for f in preds.values()) for x in range(1 << puz.size ** 2))
        if n_all != 1:
            raise PuzzleValidationError(f"Puzzle phải có đúng một nghiệm, tìm thấy {n_all}")
        self._puz, self._preds = puz, preds
        return self.restart()

    def restart(self) -> PublicState:
        if self._puz is None:
            raise InvalidActionError("Chưa load puzzle")
        self._revealed: list[str] = []
        self._proved: dict[str, Status] = {}
        self._trace: list[TraceStep] = []
        self._models = list(range(1 << self._puz.size ** 2))
        for cell in self._puz.initial:
            self._reveal(cell)
        return self._state()

    # --- Engine ----------------------------------------------------------
    def _chars(self):
        return {c["cell_id"]: c for c in self._puz.chars}

    def _reveal(self, cell: str) -> Clue:
        i, ch = cell_index(cell, self._puz.size), self._chars()[cell]
        clue, pred, bit = self._puz.clues[ch["clue_id"]], self._preds[ch["clue_id"]], self._puz.solution >> i & 1
        self._models = [x for x in self._models if pred(x) and (x >> i & 1) == bit]
        self._revealed.append(cell)
        return clue

    def _state(self) -> PublicState:
        puz = self._puz
        people = []
        for ch in puz.chars:
            shown = ch["cell_id"] in self._revealed
            people.append(CharacterPublic(
                ch["cell_id"], ch["name"], ch["profession"],
                Status(ch["status"]) if shown else Status.UNKNOWN, shown,
                puz.clues[ch["clue_id"]] if shown else None))
        clues = tuple(c.clue for c in people if c.clue)
        return PublicState(puz.puzzle_id, puz.size, tuple(people), tuple(sorted(clues, key=lambda c: c.clue_id)),
                           dict(self._proved), len(self._trace))

    def _forced(self, cell: str) -> Status | None:
        i = cell_index(cell, self._puz.size)
        bits = {x >> i & 1 for x in self._models}
        return {frozenset({1}): Status.CRIMINAL, frozenset({0}): Status.INNOCENT}.get(frozenset(bits))

    def _stats(self, k: int = 0) -> SolverStats:
        d = len(self._models).bit_length() + k  # k: mỗi truy vấn một số liệu riêng (giá trị minh họa, backend thật trả SolverStats thật)
        return SolverStats(d, 2 * d + 1, d // 3, 0.05 + 0.02 * d)

    def _check(self, cell: str, context: str = "") -> Check:
        """Truy vấn như Agent: KB, rồi KB∧¬C, rồi KB∧C (bỏ qua nếu ¬C đã UNSAT)."""
        i = cell_index(cell, self._puz.size)
        sat = lambda b: SATStatus.SAT if any(x >> i & 1 == b for x in self._models) else SATStatus.UNSAT  # noqa: E731
        rows = [QueryRow(None, None, SATStatus.SAT if self._models else SATStatus.UNSAT, self._stats())]
        rows.append(QueryRow(cell, Status.INNOCENT, sat(0), self._stats(1)))
        if rows[-1].result == SATStatus.SAT:
            rows.append(QueryRow(cell, Status.CRIMINAL, sat(1), self._stats(2)))
        return Check(cell, tuple(rows), context)

    def _first_forced(self) -> tuple[str, Status] | None:
        for ch in self._puz.chars:
            if ch["cell_id"] not in self._revealed and (v := self._forced(ch["cell_id"])):
                return ch["cell_id"], v
        return None

    def _accept(self, cell: str, verdict: Status, check: Check) -> VerdictReply:
        truth = Status.CRIMINAL if self._puz.solution >> cell_index(cell, self._puz.size) & 1 else Status.INNOCENT
        if verdict != truth:
            raise ProjectError(f"Verdict chứng minh được nhưng trái hidden solution ở {cell}")
        active = tuple(sorted(c for c in (self._chars()[x]["clue_id"] for x in self._revealed)))
        clue = self._reveal(cell)
        self._proved[cell] = verdict
        self._trace.append(TraceStep(len(self._trace) + 1, cell, verdict, active, len(check.rows), clue.clue_id))
        return VerdictReply(VerdictOutcome.ACCEPTED, self._state(), clue, check)

    def submit_verdict(self, cell_id: str, verdict: Status) -> VerdictReply:
        if cell_id not in self._chars() or verdict not in (Status.CRIMINAL, Status.INNOCENT):
            raise InvalidActionError(f"Verdict không hợp lệ: {cell_id} {verdict}")
        if cell_id in self._revealed:
            raise InvalidActionError(f"{cell_id} đã được lật")
        check = self._check(cell_id)
        if not self._models:
            return VerdictReply(VerdictOutcome.INCONSISTENT, self._state(), None, check)
        forced = self._forced(cell_id)
        if forced is None:
            return VerdictReply(VerdictOutcome.NOT_PROVABLE, self._state(), None, check)
        if forced != verdict:
            return VerdictReply(VerdictOutcome.CONTRADICTED, self._state(), None, check)
        return self._accept(cell_id, verdict, check)

    # --- Agent -----------------------------------------------------------
    def hint(self) -> HintReply | None:
        if not self._models or (f := self._first_forced()) is None:
            return None
        cell, verdict = f
        mine = [c for c in self._state().revealed_clues if clue_mentions(c, cell, self._puz.size)]
        related = tuple(c.clue_id for c in (mine or self._state().revealed_clues))
        return HintReply(cell, verdict, related, self._check(cell, "Agent duyệt ô theo row-major, dừng ở forced verdict đầu tiên"))

    def auto_step(self) -> AutoReply:
        state = self._state()
        if not self._models:
            return AutoReply(AutoStatus.INCONSISTENT, state, message="KB không có nghiệm")
        if all(c.revealed for c in state.characters):
            return AutoReply(AutoStatus.SOLVED, state)
        f = self._first_forced()
        if f is None:
            left = [c.cell_id for c in state.characters if not c.revealed]
            rows = [self._check(c).rows[1:] for c in left[:3]]
            check = Check(None, (QueryRow(None, None, SATStatus.SAT, self._stats()), *(r for rr in rows for r in rr)),
                          "Quét row-major: không ô nào bị ép",
                          "Mọi ô chưa giải đều có KB ∧ ¬C và KB ∧ C cùng SAT ⇒ UNKNOWN ⇒ STUCK.")
            return AutoReply(AutoStatus.STUCK, state, check=check, message=f"còn {len(left)} nhân vật chưa giải")
        cell, verdict = f
        r = self._accept(cell, verdict, self._check(cell))
        done = all(c.revealed for c in r.state.characters)
        return AutoReply(AutoStatus.SOLVED if done else AutoStatus.RUNNING, r.state, self._trace[-1], r.check)

    # --- Thống kê --------------------------------------------------------
    def kb_stats(self) -> KBStats:
        n, clues = self._puz.size, self._state().revealed_clues
        card = sum(c.type in ("EXACTLY", "AT_LEAST", "AT_MOST", "PARITY", "COUNT_COMPARE") for c in clues)
        return KBStats(n * n, card * n, len(self._proved) + len(self._puz.initial) + 6 * len(clues))

    def trace(self) -> list[TraceStep]:
        return list(self._trace)

