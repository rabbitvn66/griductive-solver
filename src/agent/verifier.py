"""EntailmentVerdictVerifier: verifier cho Game Engine, dựa trên EntailmentChecker.

Owner: TV4

Cùng interface với SATVerdictVerifier của TV1 (src/game/verifier.py):
    check(state, cell_id, verdict) -> VerdictOutcome
nên gắn vào GameEngine bằng GameEngine(verifier) hoặc engine.set_verifier(...).

Chiều phụ thuộc: module này (thuộc agent) không import Game Engine, và Game
Engine không import module này. Controller/main là nơi ghép hai bên.
"""
from typing import Any, Callable

from src.agent.entailment import EntailmentChecker
from src.contracts.enums import Status, VerdictOutcome
from src.contracts.errors import InconsistentKBError
from src.contracts.models import PublicState, SATQueryTrace


class EntailmentVerdictVerifier:
    def __init__(
        self,
        encoder_factory: Callable[[int], Any],
        solver: Any,
        use_model_shortcut: bool = True,
    ):
        self._checker = EntailmentChecker(encoder_factory, solver, use_model_shortcut)
        self._trace: list[SATQueryTrace] = []
        self._taken = 0

    def check(self, state: PublicState, cell_id: str, verdict: Status) -> VerdictOutcome:
        """Đối chiếu verdict đề xuất với những gì KB chứng minh được.

        INCONSISTENT   KB(state) không có nghiệm (ở đây là outcome, không ném lỗi:
                       Engine trả nó cho Controller, xem docs/contract-issues.md #3)
        ACCEPTED       KB ⊨ verdict
        CONTRADICTED   KB ⊨ ¬verdict
        NOT_PROVABLE   cả hai giả thiết đều SAT
        """
        if verdict not in (Status.CRIMINAL, Status.INNOCENT):
            raise ValueError(f"verdict phải là CRIMINAL hoặc INNOCENT, nhận {verdict!r}")
        try:
            proved, _ = self._checker.classify_cell(state, cell_id, trace=self._trace)
        except InconsistentKBError:
            return VerdictOutcome.INCONSISTENT
        if proved == verdict:
            return VerdictOutcome.ACCEPTED
        if proved == Status.UNKNOWN:
            return VerdictOutcome.NOT_PROVABLE
        return VerdictOutcome.CONTRADICTED

    # ---------- trace (cùng quy ước với LogicAgent) ----------
    def take_trace(self) -> list[SATQueryTrace]:
        taken, self._trace = self._trace, []
        self._taken += len(taken)
        return taken

    @property
    def total_sat_calls(self) -> int:
        return self._taken + len(self._trace)
