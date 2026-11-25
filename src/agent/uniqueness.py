"""PuzzleValidator: kiểm định puzzle (KHÔNG thuộc gameplay).

Owner: TV4

Hai thuộc tính khác nhau (contract §19.5):
  UNIQUE_SOLUTION        toàn bộ clue có đúng một nghiệm.
  SEQUENTIALLY_SOLVABLE  từ trạng thái ban đầu giải được không đoán tới khi SOLVED.

Dùng trước khi chơi, bao gồm callback được composition root tiêm vào Engine.load.
Agent gameplay không gọi kiểm định này: nó nhận TOÀN BỘ clue, kể cả clue chưa lật.

Module này không import Game Engine hay Controller. check_sequentially_solvable
nhận một auto_solver_factory từ ngoài, nên validator không bao giờ tự đọc dữ liệu
ẩn của puzzle: nó chỉ chuyển đối tượng puzzle cho factory.
"""
from typing import Any, Callable

from src.contracts.enums import SATStatus
from src.contracts.models import CNFFormula, Clue, SATQueryTrace, SATResult


def _all_cells(size: int) -> list[str]:
    """Cell ID row-major: A1, B1, C1, A2, ..."""
    return [f"{chr(ord('A') + c)}{r}" for r in range(1, size + 1) for c in range(size)]


class PuzzleValidator:
    def __init__(
        self,
        encoder_factory: Callable[[int], Any],
        solver: Any,
        auto_solver_factory: Callable[[Any], Any] | None = None,
    ):
        """encoder_factory(size) -> encoder có get_variable và encode_clue.
        solver có solve(formula, assumptions=None) -> SATResult.
        auto_solver_factory(full_puzzle) -> object có run() trả kết quả Auto Solve
        (ví dụ AutoSolveController đã gắn Engine mới ở initial state); chỉ cần cho
        check_sequentially_solvable."""
        self._encoder_factory = encoder_factory
        self._solver = solver
        self._auto_solver_factory = auto_solver_factory
        self._trace: list[SATQueryTrace] = []
        self._taken = 0

    # ---------- trace (cùng quy ước với LogicAgent) ----------
    def take_trace(self) -> list[SATQueryTrace]:
        taken, self._trace = self._trace, []
        self._taken += len(taken)
        return taken

    @property
    def total_sat_calls(self) -> int:
        return self._taken + len(self._trace)

    def _solve(self, formula: CNFFormula) -> SATResult:
        result = self._solver.solve(formula, [])
        self._trace.append(SATQueryTrace([], result.status, result.stats))
        return result

    # ---------- CNF từ danh sách clue ----------
    def build_formula(self, clues: list[Clue], size: int) -> CNFFormula:
        """CNF của toàn bộ clue (không có unit clause nào của status ẩn).

        Dùng encode_clue từng clue trên MỘT encoder, nên biến phụ của các clue
        khác nhau không trùng ID. num_vars suy từ literal lớn nhất, nên không phụ
        thuộc thuộc tính nội bộ của encoder. Clue được xử lý theo clue_id tăng dần
        để kết quả không phụ thuộc thứ tự đầu vào.
        """
        encoder = self._encoder_factory(size)
        primary = {cell: encoder.get_variable(cell) for cell in _all_cells(size)}
        clauses: list[list[int]] = []
        for clue in sorted(clues, key=lambda c: c.clue_id):
            clauses.extend(encoder.encode_clue(clue))
        n_primary = size * size
        num_vars = max([n_primary] + [abs(lit) for c in clauses for lit in c])
        return CNFFormula(
            clauses=clauses,
            primary_var_map=primary,
            num_primary_vars=n_primary,
            num_aux_vars=num_vars - n_primary,
            num_vars=num_vars,
        )

    # ---------- UNIQUE_SOLUTION ----------
    def check_uniqueness(self, full_clues: list[Clue], size: int) -> bool:
        """True khi toàn bộ clue có đúng một nghiệm TRÊN BIẾN CHÍNH.

        1. Giải KB lấy một model. UNSAT => không có nghiệm => False.
        2. Thêm blocking clause chặn đúng phép gán của biến chính 1..N², giải lại.
           UNSAT => không còn nghiệm nào khác => duy nhất.

        Blocking clause CHỈ trên biến chính. Biến phụ của encoding (ví dụ bộ đếm
        của cardinality) không phải là một phần của nghiệm: với cùng phép gán biến
        chính, có thể có nhiều cách gán biến phụ. Nếu chặn cả biến phụ thì lần giải
        thứ hai tìm được model chỉ khác ở biến phụ và kết luận sai là "không duy nhất".
        """
        kb = self.build_formula(full_clues, size)
        first = self._solve(kb)
        if first.status == SATStatus.UNSAT:
            return False
        if first.assignment is None:
            raise RuntimeError("Solver trả SAT nhưng assignment=None")

        blocking = [
            -v if first.assignment[v] else v for v in range(1, kb.num_primary_vars + 1)
        ]
        blocked = CNFFormula(
            clauses=kb.clauses + [blocking],      # list mới, không sửa kb gốc
            primary_var_map=kb.primary_var_map,
            num_primary_vars=kb.num_primary_vars,
            num_aux_vars=kb.num_aux_vars,
            num_vars=kb.num_vars,
        )
        return self._solve(blocked).status == SATStatus.UNSAT

    # ---------- SEQUENTIALLY_SOLVABLE ----------
    def check_sequentially_solvable(self, full_puzzle: Any) -> tuple[bool, Any]:
        """Mô phỏng Engine + AutoSolveController từ initial_revealed tới SOLVED/STUCK.

        Trả (True nếu SOLVED, kết quả Auto Solve). Kết quả đó chính là trace: .steps
        là các DeductionStep, .status cho biết SOLVED/STUCK/INCONSISTENT/ERROR.
        Chỉ STUCK/INCONSISTENT/ERROR mới cho False; việc phân biệt nằm ở trace.
        """
        if self._auto_solver_factory is None:
            raise RuntimeError(
                "PuzzleValidator chưa có auto_solver_factory nên không mô phỏng được Auto Solve"
            )
        result = self._auto_solver_factory(full_puzzle).run()
        status = getattr(result.status, "value", result.status)
        return status == "SOLVED", result
