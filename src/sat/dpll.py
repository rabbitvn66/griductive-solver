"""DPLLSolver + SolverStats.

Owner: TV3

DPLL = unit propagation + chọn biến + quay lui. Solver chỉ biết CNF và assumptions.
"""
from time import perf_counter

from ..contracts.enums import SATStatus
from ..contracts.models import CNFFormula, SATResult, SolverStats

__all__ = ["DPLLSolver", "SATResult", "SolverStats"]


class DPLLSolver:
    def solve(self, formula: CNFFormula, assumptions: list[int] | None = None) -> SATResult:
        t0 = perf_counter()
        stats = SolverStats()
        assign: dict[int, bool] = {}
        sat = self._assume(assumptions or [], formula.num_vars, assign) and self._search(
            formula.clauses, assign, stats
        )
        stats.runtime_ms = (perf_counter() - t0) * 1000
        if not sat:
            return SATResult(SATStatus.UNSAT, None, stats)
        # Biến tự do (không xuất hiện hoặc không bị ràng buộc) mặc định False.
        full = {v: assign.get(v, False) for v in range(1, formula.num_vars + 1)}
        return SATResult(SATStatus.SAT, full, stats)

    @staticmethod
    def _assume(assumptions: list[int], num_vars: int, assign: dict[int, bool]) -> bool:
        for lit in assumptions:
            if lit == 0 or abs(lit) > num_vars:
                raise ValueError(f"assumption không hợp lệ: {lit}")
            if assign.setdefault(abs(lit), lit > 0) != (lit > 0):
                return False  # x và ¬x cùng là assumption
        return True

    # shortcut: đệ quy sâu tối đa = số biến (giới hạn recursion của Python ~1000),
    # nâng lên vòng lặp + trail tường minh nếu KB lớn hơn 4x4 nhiều.
    def _search(self, clauses: list[list[int]], assign: dict[int, bool], stats: SolverStats) -> bool:
        trail: list[int] = []
        if self._propagate(clauses, assign, trail, stats):
            var = self._pick(clauses, assign)
            if var is None:
                return True  # mọi clause đã thỏa
            for value in (True, False):
                stats.decisions += 1
                assign[var] = value
                if self._search(clauses, assign, stats):
                    return True
                del assign[var]
                stats.backtracks += 1
        for v in trail:
            del assign[v]
        return False

    @staticmethod
    def _propagate(clauses, assign, trail, stats) -> bool:
        """Unit propagation đến điểm dừng. False nếu có conflict (đã ghi vào trail để hoàn tác)."""
        changed = True
        while changed:
            changed = False
            for clause in clauses:
                free = set()
                for lit in clause:
                    val = assign.get(abs(lit))
                    if val is None:
                        free.add(lit)
                    elif val == (lit > 0):
                        free = None  # clause đã thỏa
                        break
                if free is None:
                    continue
                if not free:
                    return False
                if len(free) == 1:
                    (lit,) = free
                    assign[abs(lit)] = lit > 0
                    trail.append(abs(lit))
                    stats.propagations += 1
                    changed = True
        return True

    @staticmethod
    def _pick(clauses, assign) -> int | None:
        """Deterministic: biến chưa gán nhỏ nhất trong clause chưa thỏa đầu tiên."""
        for clause in clauses:
            if any(assign.get(abs(l)) == (l > 0) for l in clause):
                continue
            return min(abs(l) for l in clause if abs(l) not in assign)
        return None
