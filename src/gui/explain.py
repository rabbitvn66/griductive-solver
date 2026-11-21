"""Văn bản giải thích truy vấn SAT cho Sổ suy luận. Hàm thuần, dễ test."""
from ..contracts.enums import SATStatus, Status
from ..contracts.models import SolverStats
from .backend import Check, QueryRow
from .clue_text import STATUS_VN


def query_label(row: QueryRow) -> str:
    if row.cell_id is None:
        return "KB (kiểm tra nhất quán)"
    return f"KB ∧ {'' if row.assume == Status.CRIMINAL else '¬'}{row.cell_id}"  # C1 = True nghĩa là ô C1 là Tội phạm


def stats_text(s: SolverStats) -> str:
    return f"{s.decisions} decisions · {s.propagations} propagations · {s.backtracks} backtracks · {s.runtime_ms:.2f} ms"


def conclusion_for(check: Check) -> str:
    if check.conclusion:
        return check.conclusion
    kb = next((r for r in check.rows if r.cell_id is None), None)
    if kb and kb.result == SATStatus.UNSAT:
        return "KB UNSAT ⇒ INCONSISTENT: các manh mối đã lật mâu thuẫn nhau."
    cell = check.cell_id
    for r in check.rows:
        if r.cell_id and r.result == SATStatus.UNSAT:
            verdict = Status.CRIMINAL if r.assume == Status.INNOCENT else Status.INNOCENT
            return f"{query_label(r)} = UNSAT ⇒ {cell} là {STATUS_VN[verdict.value]}"
    return f"Cả hai giả thiết đều SAT ⇒ {cell} là UNKNOWN ⇒ NOT_PROVABLE."
