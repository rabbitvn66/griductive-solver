"""Tích lũy trace và đếm các truy vấn SAT."""

from src.contracts.models import SATQueryTrace


class TraceRecorder:
    def __init__(self):
        self._trace: list[SATQueryTrace] = []
        self._taken = 0

    def take_trace(self) -> list[SATQueryTrace]:
        """Trả mọi truy vấn tích lũy từ lần gọi trước rồi xóa chúng."""
        taken, self._trace = self._trace, []
        self._taken += len(taken)
        return taken

    @property
    def total_sat_calls(self) -> int:
        """Tổng số truy vấn SAT từ lúc tạo."""
        return self._taken + len(self._trace)
