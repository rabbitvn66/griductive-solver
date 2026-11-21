"""BruteForceSolver: solver giả cho test, cùng interface với DPLLSolver.

Liệt kê mọi phép gán nên chỉ dùng cho CNF nhỏ. Không import src.sat.
"""
from itertools import product

from src.contracts.enums import SATStatus
from src.contracts.models import CNFFormula, SATResult, SolverStats

MAX_VARS = 25


class BruteForceSolver:
    def __init__(self, max_vars: int = MAX_VARS):
        self.max_vars = max_vars
        self.calls: list[tuple[int, ...]] = []   # assumptions của từng lần gọi

    @property
    def call_count(self) -> int:
        return len(self.calls)

    def solve(
        self, formula: CNFFormula, assumptions: list[int] | None = None
    ) -> SATResult:
        assumptions = list(assumptions or [])
        self.calls.append(tuple(assumptions))
        for model in self._models(formula, assumptions):
            return SATResult(SATStatus.SAT, model, SolverStats())
        return SATResult(SATStatus.UNSAT, None, SolverStats())

    def enumerate_models(
        self, formula: CNFFormula, assumptions: list[int] | None = None
    ) -> list[dict[int, bool]]:
        """Mọi phép gán thỏa mãn (oracle cho test uniqueness). Không tính vào calls."""
        return list(self._models(formula, list(assumptions or [])))

    def _models(self, formula: CNFFormula, assumptions: list[int]):
        n = formula.num_vars
        if n > self.max_vars:
            raise ValueError(
                f"BruteForceSolver chỉ dùng cho tối đa {self.max_vars} biến, nhận {n}"
            )
        for lit in assumptions:
            if not isinstance(lit, int) or lit == 0 or abs(lit) > n:
                raise ValueError(f"Assumption không hợp lệ: {lit!r}")
        clauses = [list(c) for c in formula.clauses] + [[a] for a in assumptions]
        for clause in clauses:
            for lit in clause:
                if not isinstance(lit, int) or lit == 0 or abs(lit) > n:
                    raise ValueError(f"Literal không hợp lệ: {lit!r}")

        # product([False, True]) cho thứ tự cố định: kết quả deterministic.
        for values in product((False, True), repeat=n):
            assignment = {i + 1: v for i, v in enumerate(values)}
            if all(any(assignment[abs(l)] == (l > 0) for l in c) for c in clauses):
                yield assignment
