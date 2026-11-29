"""Experimental alternatives only; production defaults remain unchanged."""
from collections import Counter

from src.contracts.errors import SchemaValidationError
from src.logic.kb_builder import CNFEncoder
from src.logic.regions import resolve_region
from src.sat.dpll import DPLLSolver


def encode_count_compare_aux(params, alloc, size):
    """Functional unary threshold counters and implications between thresholds.

    T[i,j] iff at least j of the first i inputs are true. Every gate is encoded
    in both directions, so existential projection onto primary variables is
    exactly the clue, including overlapping regions and unequal region sizes.
    """
    op = params.get('operator')
    if op not in {'EQ', 'LT', 'LE', 'GT', 'GE'}:
        raise SchemaValidationError('Invalid comparison operator')
    clauses = []

    def clause(*lits):
        if any(x is True for x in lits):
            return
        clauses.append([x for x in lits if x is not False])

    def neg(x):
        return not x if isinstance(x, bool) else -x

    def gate(a, b, conjunction):
        if isinstance(a, bool):
            return b if a == conjunction else a
        if isinstance(b, bool):
            return a if b == conjunction else b
        if a == b:
            return a
        y = alloc.new_aux()
        if conjunction:
            clause(-y, a); clause(-y, b); clause(y, -a, -b)
        else:
            clause(y, -a); clause(y, -b); clause(-y, a, b)
        return y

    def thresholds(region):
        previous = [True]
        for cell in resolve_region(region, size):
            x = alloc.primary(cell)
            current = [True]
            for j in range(1, len(previous) + 1):
                old = previous[j] if j < len(previous) else False
                term = gate(x, previous[j-1], True)
                current.append(gate(old, term, False))
            previous = current
        return previous

    left = thresholds(params['left_region'])
    right = thresholds(params['right_region'])

    def ge(a, b, strict=False):
        for j in range(0 if strict else 1, len(b)):
            k = j + int(strict)
            clause(neg(b[j]), a[k] if k < len(a) else False)

    if op in {'GE', 'EQ'}:
        ge(left, right)
    if op in {'LE', 'EQ'}:
        ge(right, left)
    if op == 'GT':
        ge(left, right, True)
    if op == 'LT':
        ge(right, left, True)
    return clauses


class AuxiliaryCompareEncoder(CNFEncoder):
    def encode_clue(self, clue):
        if clue.type == 'COUNT_COMPARE':
            return encode_count_compare_aux(clue.params, self.alloc, self.size)
        return super().encode_clue(clue)


class FrequencyDPLL(DPLLSolver):
    """Change only variable selection: most occurrences in unresolved clauses.

    Ties use the smallest ID; values are still tried True then False. This is
    a policy ablation, not a guarantee of fewer backtracks or shorter runtime.
    """
    @staticmethod
    def _pick(clauses, assign):
        counts = Counter()
        for clause in clauses:
            if any(assign.get(abs(lit)) == (lit > 0) for lit in clause):
                continue
            counts.update(abs(lit) for lit in clause if abs(lit) not in assign)
        return min(counts, key=lambda v: (-counts[v], v)) if counts else None
