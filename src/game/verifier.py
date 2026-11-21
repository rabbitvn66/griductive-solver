"""Dịch vụ kiểm chứng verdict từ PublicState (Engine dùng, Agent không bị phụ thuộc).

Owner: TV1
"""
from src.contracts.enums import SATStatus, Status, VerdictOutcome
from src.contracts.models import PublicState
from src.logic.kb_builder import CNFEncoder


class SATVerdictVerifier:
    def __init__(self, solver):
        # solver: object có solve(formula, assumptions=None) -> SATResult
        self._solver = solver

    def check(self, state: PublicState, cell_id: str, verdict: Status) -> VerdictOutcome:
        enc = CNFEncoder(state.size)
        kb = enc.build_kb(state)

        if self._solver.solve(kb).status == SATStatus.UNSAT:
            return VerdictOutcome.INCONSISTENT

        lit = enc.get_variable(cell_id)
        if verdict == Status.INNOCENT:
            lit = -lit            # lit = literal của verdict được đề xuất

        # KB |= verdict  <=>  KB ∧ ¬verdict là UNSAT
        if self._solver.solve(kb, [-lit]).status == SATStatus.UNSAT:
            return VerdictOutcome.ACCEPTED
        # KB |= ¬verdict  <=>  KB ∧ verdict là UNSAT
        if self._solver.solve(kb, [lit]).status == SATStatus.UNSAT:
            return VerdictOutcome.CONTRADICTED
        return VerdictOutcome.NOT_PROVABLE