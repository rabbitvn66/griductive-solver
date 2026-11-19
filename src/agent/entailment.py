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
        self,
        state: PublicState,
        cell_id: str,
        trace: list[SATQueryTrace] | None = None,
    ) -> tuple[Status, list[SATQueryTrace]]:
        """Phân loại một ô. Trả (status, trace các SAT call thật đã thực hiện).

        Query đầu tiên trong trace luôn là kiểm tra nhất quán (assumptions=[]).
        Ô đã lật trả status công khai của nó, không hỏi thêm.
        `trace` là tham số ra tùy chọn (xem classify_unsolved).
        """
        encoder, kb = self._build(state)
        var = encoder.get_variable(cell_id)      # mã ô sai -> SchemaValidationError

        trace = [] if trace is None else trace
        model = self._consistency(kb, trace)

        character = next((c for c in state.characters if c.cell_id == cell_id), None)
        if character is not None and character.revealed:
            return character.status, trace

        return self._classify_var(kb, var, model, trace), trace

    def classify_unsolved(
        self,
        state: PublicState,
        stop_at_first_forced: bool = False,
        trace: list[SATQueryTrace] | None = None,
    ) -> tuple[dict[str, Status], list[SATQueryTrace]]:
        """Phân loại mọi ô chưa lật theo row-major, build KB và kiểm tra nhất quán
        đúng một lần cho cả lượt.

        stop_at_first_forced=True: dừng ngay ở ô bị ép đầu tiên (ô đó là mục cuối
        của dict trả về; các ô UNKNOWN đứng trước nó vẫn nằm trong dict).
        `trace` là tham số ra tùy chọn: nếu truyền vào, các SAT call được ghi
        thẳng vào đó, nên không mất khi InconsistentKBError được ném giữa chừng.
        """
        trace = [] if trace is None else trace
        encoder, kb = self._build(state)
        model = self._consistency(kb, trace)

        pending = sorted(
            (c for c in state.characters if not c.revealed),
            key=lambda c: encoder.get_variable(c.cell_id),      # row-major
        )
        result: dict[str, Status] = {}
        for ch in pending:
            status = self._classify_var(kb, encoder.get_variable(ch.cell_id), model, trace)
            result[ch.cell_id] = status
            if stop_at_first_forced and status != Status.UNKNOWN:
                break
        return result, trace

    def entails(
        self,
        state: PublicState,
        cell_id: str,
        verdict: Status,
        assume_consistent: bool = False,
        trace: list[SATQueryTrace] | None = None,
    ) -> tuple[bool, list[SATQueryTrace]]:
        """KB(state) ⊨ (cell_id = verdict)? Đúng một query: KB ∧ ¬verdict là UNSAT.

        assume_consistent=True bỏ bước kiểm tra nhất quán. Chỉ dùng khi người
        gọi đã biết KB(state) là tập con của một KB đã được kiểm tra SAT (bỏ
        clue chỉ làm KB yếu đi, nên không thể biến SAT thành UNSAT). Nếu KB thật
        ra UNSAT thì mọi verdict đều bị "entail" một cách tầm thường.
        """
        if verdict not in (Status.CRIMINAL, Status.INNOCENT):
            raise ValueError(f"verdict phải là CRIMINAL hoặc INNOCENT, nhận {verdict!r}")
        trace = [] if trace is None else trace
        encoder, kb = self._build(state)
        var = encoder.get_variable(cell_id)
        if not assume_consistent:
            self._consistency(kb, trace)
        literal = var if verdict == Status.CRIMINAL else -var
        entailed = self._query(kb, [-literal], trace).status == SATStatus.UNSAT
        return entailed, trace

    def _classify_var(
        self,
        kb: CNFFormula,
        var: int,
        model: dict[int, bool],
        trace: list[SATQueryTrace],
    ) -> Status:
        # Với shortcut: model ban đầu gán C một giá trị, nên giả thiết trùng giá
        # trị đó đã biết là SAT (chính model là bằng chứng) và không cần hỏi lại.
        model_value = model[var] if self.use_model_shortcut else None

        # KB ∧ ¬C là UNSAT => KB ⊨ C => CRIMINAL.
        if model_value is not False:
            if self._query(kb, [-var], trace).status == SATStatus.UNSAT:
                return Status.CRIMINAL

        # KB ∧ C là UNSAT => KB ⊨ ¬C => INNOCENT.
        if model_value is not True:
            if self._query(kb, [var], trace).status == SATStatus.UNSAT:
                return Status.INNOCENT

        # Cả hai giả thiết đều SAT (đã hỏi, hoặc đã biết từ model): chưa suy ra được.
        return Status.UNKNOWN
