"""LogicAgent: classify_all, next_forced_verdict, hint, ghi trace SAT query.

Owner: TV4

Agent chỉ nhận PublicState. Module này không import gì từ phía Game Engine và
không đọc dữ liệu ẩn của puzzle (đáp án, clue chưa lật).

check_uniqueness có mặt vì contract §12 còn liệt kê, nhưng chỉ ủy quyền sang
PuzzleValidator (src/agent/uniqueness.py) và không được gọi từ gameplay
(docs/contract-issues.md, mục 5).
"""
from dataclasses import replace
from typing import Any, Callable

from src.agent.entailment import EntailmentChecker
from src.agent.uniqueness import PuzzleValidator
from src.contracts.enums import Status
from src.contracts.models import Clue, PublicState, SATQueryTrace


class LogicAgent:
    def __init__(
        self,
        encoder_factory: Callable[[int], Any],
        solver: Any,
        use_model_shortcut: bool = True,
    ):
        self._checker = EntailmentChecker(encoder_factory, solver, use_model_shortcut)
        self._validator = PuzzleValidator(encoder_factory, solver)
        self._trace: list[SATQueryTrace] = []     # SAT query kể từ lần take_trace trước
        self._taken = 0                           # số query đã được take_trace lấy đi

    # ---------- trace ----------
    def take_trace(self) -> list[SATQueryTrace]:
        """Trả mọi SATQueryTrace tích lũy từ lần gọi trước rồi xóa chúng.

        Controller gọi sau mỗi bước để lấp DeductionStep.queries.
        """
        taken, self._trace = self._trace, []
        self._taken += len(taken)
        return taken

    @property
    def total_sat_calls(self) -> int:
        """Tổng số SAT call thật của agent từ lúc tạo (cho experiments)."""
        return self._taken + len(self._trace)

    # ---------- API theo contract ----------
    def classify_all(self, state: PublicState) -> dict[str, Status]:
        """Kiểm tra KB SAT trước (ném InconsistentKBError nếu không), rồi phân loại
        mọi ô chưa lật theo row-major. Ô đã lật không nằm trong kết quả."""
        result, _ = self._checker.classify_unsolved(state, trace=self._trace)
        return result

    def next_forced_verdict(self, state: PublicState) -> tuple[str, Status] | None:
        """Ô bị ép đầu tiên theo row-major, hoặc None nếu không có.

        Dừng ngay khi gặp, không phân loại hết. Không bao giờ chọn UNKNOWN.
        """
        result, _ = self._checker.classify_unsolved(
            state, stop_at_first_forced=True, trace=self._trace
        )
        for cell_id, status in result.items():
            if status != Status.UNKNOWN:
                return cell_id, status
        return None

    def hint(self, state: PublicState) -> tuple[str, Status] | None:
        """Theo contract §12: (cell_id, verdict) của ô bị ép đầu tiên, hoặc None."""
        return self.next_forced_verdict(state)

    def check_uniqueness(self, full_clues: list[Clue], size: int) -> bool:
        """Ủy quyền cho PuzzleValidator.check_uniqueness (xem uniqueness.py).

        Chỉ dùng khi kiểm định puzzle, không dùng trong gameplay. SAT query vẫn
        được ghi vào trace của agent.
        """
        try:
            return self._validator.check_uniqueness(full_clues, size)
        finally:
            self._trace.extend(self._validator.take_trace())

    # ---------- mở rộng ----------
    def hint_with_clues(
        self, state: PublicState
    ) -> tuple[str, Status, list[str]] | None:
        """Như hint, kèm tập clue_id tối thiểu đủ để chứng minh verdict.

        Contract §12 chưa có clue_id trong chữ ký hint (docs/contract-issues.md,
        mục 14), nên đây là method riêng cho tới khi nhóm chốt.

        Tối giản bằng greedy deletion: duyệt revealed_clues theo đúng thứ tự
        trong PublicState (thứ tự lật, nên deterministic), thử bỏ từng clue; nếu
        verdict vẫn bị ép thì bỏ hẳn. Unit clause của status đã biết (kể cả ô
        lật sẵn) luôn giữ nguyên vì chỉ revealed_clues bị thay.

        Vì entailment đơn điệu theo tập clue, một lượt duyệt cho tập không còn
        clue thừa: bỏ thêm bất kỳ clue nào còn lại đều làm mất tính bị ép. Đó là
        tập tối thiểu theo bao hàm, không nhất thiết là tập nhỏ nhất.
        """
        forced = self.next_forced_verdict(state)
        if forced is None:
            return None
        cell_id, verdict = forced

        clues = state.revealed_clues
        kept = list(range(len(clues)))
        for i in range(len(clues)):
            trial = replace(
                state, revealed_clues=tuple(clues[j] for j in kept if j != i)
            )
            # KB(trial) ⊆ KB(state) đã được kiểm tra SAT, nên bỏ qua kiểm tra
            # nhất quán cho mỗi lần thử.
            entailed, _ = self._checker.entails(
                trial, cell_id, verdict, assume_consistent=True, trace=self._trace
            )
            if entailed:
                kept.remove(i)
        return cell_id, verdict, [clues[j].clue_id for j in kept]
