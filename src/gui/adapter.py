"""GameBackendAdapter: nối GUI với Game Engine, Logic Agent và verifier thật.

Owner: TV3

Không import Engine hay Agent: main.py tạo chúng rồi truyền vào (contract §3, bất biến 2),
nên GUI vẫn chỉ thấy GameBackend. Adapter đóng vai Controller cho chế độ tương tác
(chơi tay, Hint, Auto Solve từng bước); AutoSolveController vẫn dùng cho CLI và experiments.

shortcut: auto_step() lặp một vòng của AutoSolveController.run(); tests/test_adapter.py so
khớp hai bên trên mọi puzzle. Khi TV4 thêm AutoSolveController.step() thì gọi nó và bỏ bản này.
"""
from pathlib import Path
from typing import Any, Callable

from ..contracts.enums import SATStatus, Status, VerdictOutcome
from ..contracts.errors import InconsistentKBError, ProjectError, PuzzleValidationError
from ..contracts.models import PublicState, SATQueryTrace
from .backend import AutoReply, AutoStatus, Check, HintReply, KBStats, PuzzleInfo, QueryRow, TraceStep, VerdictReply

DEFAULT_DIR = Path(__file__).resolve().parents[2] / "data" / "puzzles"
DEMO_ERROR_DIR = DEFAULT_DIR.parent / "demo_errors"


class GameBackendAdapter:
    is_mock = False

    def __init__(
        self,
        engine: Any,
        agent: Any,
        verifier: Any,
        encoder_factory: Callable[[int], Any],
        load_puzzle: Callable[[str], dict],
        validator: Any = None,
        puzzle_dir: Path | str = DEFAULT_DIR,
    ):
        """validator: PuzzleValidator (tùy chọn); có thì load() từ chối puzzle không duy nhất nghiệm."""
        self._engine, self._agent, self._verifier = engine, agent, verifier
        self._encoder_factory, self._load_puzzle, self._validator = encoder_factory, load_puzzle, validator
        self._dir = Path(puzzle_dir)
        self._steps: list[TraceStep] = []
        self._cell_of: dict[int, str] = {}

    # ---------- Load / Restart ----------
    def puzzles(self) -> list[PuzzleInfo]:
        out = []
        paths = sorted(self._dir.glob("*.json"))
        if self._dir.resolve() == DEFAULT_DIR.resolve():
            paths += sorted(DEMO_ERROR_DIR.glob("*.json"))
        for f in paths:
            try:
                d = self._load_puzzle(str(f))
                out.append(PuzzleInfo(str(f), d["puzzle_id"], d["size"], len(d["characters"]), clues=len(d["clues_by_id"])))
            except ProjectError as e:
                out.append(PuzzleInfo(str(f), f.stem, 0, 0, str(e), error_kind=type(e).__name__))
        return out

    def load(self, path: str) -> PublicState:
        full = self._load_puzzle(path)  # lỗi schema ném ProjectError con, GUI hiện hộp lỗi
        if self._validator is not None and not self._validator.check_uniqueness(list(full["clues_by_id"].values()), full["size"]):
            raise PuzzleValidationError("Puzzle phải có đúng một nghiệm, nhưng bộ manh mối này có nhiều hơn một")
        return self._reset(self._engine.load(path))

    def restart(self) -> PublicState:
        return self._reset(self._engine.restart())

    def _reset(self, state: PublicState) -> PublicState:
        self._agent.take_trace()
        self._verifier.take_trace()
        self._steps = []
        encoder = self._encoder_factory(state.size)
        self._cell_of = {encoder.get_variable(c.cell_id): c.cell_id for c in state.characters}
        return state

    # ---------- SATQueryTrace -> QueryRow ----------
    def _rows(self, traces: list[SATQueryTrace]) -> tuple[QueryRow, ...]:
        """assumptions rỗng là truy vấn nhất quán KB; [+v] là KB ∧ C (assume CRIMINAL), [-v] là KB ∧ ¬C."""
        rows = []
        for t in traces:
            if not t.assumptions:
                rows.append(QueryRow(None, None, t.result, t.stats))
            else:
                lit = t.assumptions[0]  # EntailmentChecker chỉ truyền đúng một literal
                rows.append(QueryRow(self._cell_of[abs(lit)], Status.CRIMINAL if lit > 0 else Status.INNOCENT, t.result, t.stats))
        return tuple(rows)

    def _step(self, state: PublicState, cell: str, verdict: Status, queries: int, clue_id: str | None) -> TraceStep:
        step = TraceStep(len(self._steps) + 1, cell, verdict, tuple(c.clue_id for c in state.revealed_clues), queries, clue_id)
        self._steps.append(step)
        return step

    # ---------- Engine ----------
    def submit_verdict(self, cell_id: str, verdict: Status) -> VerdictReply:
        before = self._engine.get_public_state()
        r = self._engine.submit_verdict(cell_id, verdict)
        check = Check(cell_id, self._rows(self._verifier.take_trace()))
        if r.outcome == VerdictOutcome.ACCEPTED:
            self._step(before, cell_id, verdict, len(check.rows), r.revealed_clue.clue_id)
        return VerdictReply(r.outcome, r.public_state, r.revealed_clue, check)

    # ---------- Agent ----------
    def hint(self) -> HintReply | None:
        self._agent.take_trace()
        found = self._agent.hint_with_clues(self._engine.get_public_state())
        traces = self._agent.take_trace()
        if found is None:
            return None
        cell, verdict, clue_ids = found
        # Agent quét row-major tới ô bị ép (UNSAT), rồi bỏ dần từng manh mối để tìm tập tối thiểu: bảng chỉ hiện phần quét
        cut = next((i for i, t in enumerate(traces) if t.assumptions and t.result == SATStatus.UNSAT
                    and self._cell_of[abs(t.assumptions[0])] == cell), len(traces) - 1)
        rows = self._rows(traces[:cut + 1])
        context = f"Agent duyệt ô theo row-major, dừng ở forced verdict đầu tiên; thêm {len(traces) - cut - 1} truy vấn để tối giản tập manh mối"
        return HintReply(cell, verdict, tuple(clue_ids), Check(cell, rows, context))

    def auto_step(self) -> AutoReply:
        state = self._engine.get_public_state()
        if all(c.revealed for c in state.characters):
            return AutoReply(AutoStatus.SOLVED, state)
        self._agent.take_trace()
        try:
            forced = self._agent.next_forced_verdict(state)
            rows = self._rows(self._agent.take_trace())
            if forced is None:
                left = sum(not c.revealed for c in state.characters)
                check = Check(None, rows, "Quét row-major: không ô nào bị ép",
                              "Mọi ô chưa giải đều có KB ∧ ¬C và KB ∧ C cùng SAT ⇒ UNKNOWN ⇒ STUCK.")
                return AutoReply(AutoStatus.STUCK, state, check=check, message=f"còn {left} nhân vật chưa giải")
            cell, verdict = forced
            r = self._engine.submit_verdict(cell, verdict)
            self._verifier.take_trace()
            check = Check(cell, rows)
            if r.outcome == VerdictOutcome.INCONSISTENT:
                return AutoReply(AutoStatus.INCONSISTENT, state, check=check, message="Engine báo KB không nhất quán")
            if r.outcome != VerdictOutcome.ACCEPTED:  # verdict do chính Agent chứng minh mà Engine không nhận: lỗi triển khai
                return AutoReply(AutoStatus.ERROR, state, check=check, message=f"Engine trả {r.outcome.value} cho verdict bị ép {cell}={verdict.value}")
            step = self._step(state, cell, verdict, len(rows), r.revealed_clue.clue_id if r.revealed_clue else None)
            done = all(c.revealed for c in r.public_state.characters)
            return AutoReply(AutoStatus.SOLVED if done else AutoStatus.RUNNING, r.public_state, step, check)
        except InconsistentKBError as e:
            return AutoReply(AutoStatus.INCONSISTENT, state, check=Check(None, self._rows(self._agent.take_trace())), message=str(e))
        except Exception as e:  # noqa: BLE001  giống AutoSolveController: lỗi dữ liệu/triển khai là ERROR, không phải STUCK
            return AutoReply(AutoStatus.ERROR, state, message=f"{type(e).__name__}: {e}")

    # ---------- Thống kê ----------
    def kb_stats(self) -> KBStats:
        state = self._engine.get_public_state()
        f = self._encoder_factory(state.size).build_kb(state)
        return KBStats(f.num_primary_vars, f.num_aux_vars, len(f.clauses))

    def trace(self) -> list[TraceStep]:
        return list(self._steps)
