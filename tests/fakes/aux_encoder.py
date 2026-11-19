"""AuxFakeEncoder: FakeEncoder thêm AT_MOST bằng bộ đếm tuần tự (Sinz) CÓ biến phụ.

Dùng để kiểm tra những thuật toán phải phân biệt biến chính và biến phụ (ví dụ
check_uniqueness). Biến phụ cấp phát N²+1, N²+2, ... đúng quy ước contract §10.

Bộ đếm chỉ có chiều kéo theo nên biến phụ KHÔNG được xác định duy nhất bởi biến
chính: khi số Criminal trong vùng nhỏ hơn k, cùng một phép gán biến chính có nhiều
cách gán biến phụ. Contract mục 10 cho phép điều đó:
    clue(x)  <=>  tồn tại a sao cho CNF(x, a).
"""
from src.contracts.errors import SchemaValidationError
from src.contracts.models import CNFFormula, Clue, PublicState

from .fake_encoder import FakeEncoder


class AuxFakeEncoder(FakeEncoder):
    def __init__(self, size: int):
        super().__init__(size)
        self._first_aux = size * size + 1
        self._next_aux = self._first_aux

    def _new_aux(self) -> int:
        v = self._next_aux
        self._next_aux += 1
        return v

    def _sinz_at_most(self, lits: list[int], k: int) -> list[list[int]]:
        """Sinz 2005: tổng các literal đúng không vượt quá k."""
        n = len(lits)
        if k >= n:
            return []
        if k == 0:
            return [[-lit] for lit in lits]
        s = [[self._new_aux() for _ in range(k)] for _ in range(n - 1)]
        clauses = [[-lits[0], s[0][0]]]
        clauses += [[-s[0][j]] for j in range(1, k)]
        for i in range(1, n - 1):
            clauses.append([-lits[i], s[i][0]])
            clauses.append([-s[i - 1][0], s[i][0]])
            for j in range(1, k):
                clauses.append([-lits[i], -s[i - 1][j - 1], s[i][j]])
                clauses.append([-s[i - 1][j], s[i][j]])
            clauses.append([-lits[i], -s[i - 1][k - 1]])
        clauses.append([-lits[n - 1], -s[n - 2][k - 1]])
        return clauses

    def encode_clue(self, clue: Clue) -> list[list[int]]:
        if clue.type != "AT_MOST":
            return super().encode_clue(clue)
        lits = [self.get_variable(c) for c in self._region(clue.params["region"])]
        k = clue.params.get("k")
        if isinstance(k, bool) or not isinstance(k, int) or not 0 <= k <= len(lits):
            raise SchemaValidationError(f"k={k!r} không hợp lệ cho vùng {len(lits)} ô")
        return self._sinz_at_most(lits, k)

    def build_kb(self, state: PublicState) -> CNFFormula:
        self._next_aux = self._first_aux
        kb = super().build_kb(state)
        kb.num_aux_vars = self._next_aux - self._first_aux
        kb.num_vars = kb.num_primary_vars + kb.num_aux_vars
        return kb
