"""EntailmentChecker: phân loại ô bằng entailment (no-guess).

Owner: TV4

Chỉ phụ thuộc src.contracts. Encoder và solver được tiêm từ ngoài, nên module
này không import gì từ phía Game Engine và không thể chạm vào dữ liệu ẩn của
puzzle (đáp án, clue chưa lật): Agent chỉ nhìn thấy PublicState.

Quy tắc phân loại cho ô C chưa lật, với KB dựng từ PublicState:
    KB ∧ ¬C là UNSAT  => CRIMINAL   (KB ⊨ C)
    KB ∧  C là UNSAT  => INNOCENT   (KB ⊨ ¬C)
    cả hai đều SAT    => UNKNOWN
KB không SAT ném InconsistentKBError, không bao giờ trả UNKNOWN cho lỗi.
"""
from typing import Any, Callable

from src.contracts.enums import SATStatus, Status
from src.contracts.errors import InconsistentKBError
from src.contracts.models import CNFFormula, PublicState, SATQueryTrace, SATResult


class EntailmentChecker:
    def __init__(
        self,
        encoder_factory: Callable[[int], Any],
        solver: Any,
        use_model_shortcut: bool = True,
    ):
        """encoder_factory(size) -> encoder có get_variable(cell_id) và build_kb(state).
        solver có solve(formula, assumptions=None) -> SATResult (DPLLSolver)."""
        self._encoder_factory = encoder_factory
        self._solver = solver
        self.use_model_shortcut = use_model_shortcut

    # ---------- nội bộ ----------
    def _build(self, state: PublicState) -> tuple[Any, CNFFormula]:
        # Encoder mới cho mỗi lần build KB: không chia sẻ bộ cấp phát biến phụ
        # giữa các KB, nên kết quả không phụ thuộc vào lịch sử gọi.
        encoder = self._encoder_factory(state.size)
        return encoder, encoder.build_kb(state)

    def _query(
        self, kb: CNFFormula, assumptions: list[int], trace: list[SATQueryTrace]
    ) -> SATResult:
        """Một SAT call thật; ghi vào trace đúng một mục."""
        result = self._solver.solve(kb, list(assumptions))
        trace.append(SATQueryTrace(list(assumptions), result.status, result.stats))
        return result

    def _consistency(
        self, kb: CNFFormula, trace: list[SATQueryTrace]
    ) -> dict[int, bool]:
        result = self._query(kb, [], trace)
        if result.status == SATStatus.UNSAT:
            raise InconsistentKBError(
                "KB từ PublicState không có nghiệm (UNSAT): dữ liệu hoặc encoder có lỗi"
            )
        if result.assignment is None:
            # Solver vi phạm contract (SAT phải trả assignment). Đây là lỗi lập
            # trình, không được nuốt thành UNKNOWN.
            raise RuntimeError("Solver trả SAT nhưng assignment=None")
        return result.assignment

    # ---------- API ----------
    def check_consistency(self, state: PublicState) -> dict[int, bool]:
        """Trả một model của KB, hoặc ném InconsistentKBError nếu KB là UNSAT."""
        _, kb = self._build(state)
        return self._consistency(kb, [])

    def classify_cell(
        self, state: PublicState, cell_id: str
    ) -> tuple[Status, list[SATQueryTrace]]:
        """Phân loại một ô. Trả (status, trace các SAT call thật đã thực hiện).

        Query đầu tiên trong trace luôn là kiểm tra nhất quán (assumptions=[]).
        Ô đã lật trả status công khai của nó, không hỏi thêm.
        """
        encoder, kb = self._build(state)
        var = encoder.get_variable(cell_id)      # mã ô sai -> SchemaValidationError

        trace: list[SATQueryTrace] = []
        model = self._consistency(kb, trace)

        character = next((c for c in state.characters if c.cell_id == cell_id), None)
        if character is not None and character.revealed:
            return character.status, trace

        # Với shortcut: model ban đầu gán C một giá trị, nên giả thiết trùng giá
        # trị đó đã biết là SAT (chính model là bằng chứng) và không cần hỏi lại.
        model_value = model[var] if self.use_model_shortcut else None

        # KB ∧ ¬C là UNSAT => KB ⊨ C => CRIMINAL.
        if model_value is not False:
            if self._query(kb, [-var], trace).status == SATStatus.UNSAT:
                return Status.CRIMINAL, trace

        # KB ∧ C là UNSAT => KB ⊨ ¬C => INNOCENT.
        if model_value is not True:
            if self._query(kb, [var], trace).status == SATStatus.UNSAT:
                return Status.INNOCENT, trace

        # Cả hai giả thiết đều SAT (đã hỏi, hoặc đã biết từ model): chưa suy ra được.
        return Status.UNKNOWN, trace
