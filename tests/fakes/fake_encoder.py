"""FakeEncoder: encoder tối thiểu cho test Logic Agent, độc lập với src.logic.

Hỗ trợ FACT, SAME, DIFFERENT, EXACTLY bằng direct encoding (không biến phụ).
FLAVOR không mang thông tin logic nên cho []. Loại khác ném CNFEncodingError.
Biến chính 1..N² theo row-major. Cùng interface CNFEncoder của TV1.
"""
import re
from itertools import combinations

from src.contracts.enums import Status
from src.contracts.errors import CNFEncodingError, SchemaValidationError
from src.contracts.models import CNFFormula, Clue, PublicState

_CELL_RE = re.compile(r"^([A-Z])([1-9][0-9]*)$")


def _make_cell(row: int, col: int) -> str:
    return f"{chr(ord('A') + col - 1)}{row}"


class FakeEncoder:
    def __init__(self, size: int):
        self.size = size
        self._cells = [
            _make_cell(r, c) for r in range(1, size + 1) for c in range(1, size + 1)
        ]
        self._var = {cell: i + 1 for i, cell in enumerate(self._cells)}

    # ---------- biến ----------
    def get_variable(self, cell_id: str) -> int:
        try:
            return self._var[cell_id]
        except (KeyError, TypeError):
            raise SchemaValidationError(f"Cell không tồn tại: {cell_id!r}") from None

    # ---------- region ----------
    def _region(self, region: dict) -> list[str]:
        kind = region.get("type") if isinstance(region, dict) else None
        n = self.size
        if kind == "ROW":
            idx = region.get("index")
            if isinstance(idx, bool) or not isinstance(idx, int) or not 1 <= idx <= n:
                raise SchemaValidationError(f"ROW index không hợp lệ: {idx!r}")
            cells = [_make_cell(idx, c) for c in range(1, n + 1)]
        elif kind == "COLUMN":
            idx = region.get("index")
            if not isinstance(idx, str) or len(idx) != 1 or not "A" <= idx <= chr(64 + n):
                raise SchemaValidationError(f"COLUMN index không hợp lệ: {idx!r}")
            col = ord(idx) - ord("A") + 1
            cells = [_make_cell(r, col) for r in range(1, n + 1)]
        elif kind == "NEIGHBORS":
            center = region.get("cell")
            self.get_variable(center)
            m = _CELL_RE.match(center)
            r0, c0 = int(m.group(2)), ord(m.group(1)) - ord("A") + 1
            cells = [
                _make_cell(r, c)
                for r in range(r0 - 1, r0 + 2)
                for c in range(c0 - 1, c0 + 2)
                if (r, c) != (r0, c0) and 1 <= r <= n and 1 <= c <= n
            ]
        elif kind == "EXPLICIT":
            cells = list(region.get("cells") or [])
            for c in cells:
                self.get_variable(c)
            if len(set(cells)) != len(cells):
                raise SchemaValidationError(f"EXPLICIT có ô trùng: {cells}")
        else:
            raise SchemaValidationError(f"Region không hỗ trợ: {region!r}")
        if not cells:
            raise SchemaValidationError(f"Region rỗng: {region!r}")
        return sorted(cells, key=self.get_variable)   # row-major

    # ---------- clue ----------
    def encode_clue(self, clue: Clue) -> list[list[int]]:
        p = clue.params
        if clue.type == "FLAVOR":
            return []
        if clue.type == "FACT":
            v = self.get_variable(p["cell"])
            status = str(getattr(p["status"], "value", p["status"]))
            if status == "CRIMINAL":
                return [[v]]
            if status == "INNOCENT":
                return [[-v]]
            raise SchemaValidationError(f"FACT status không hợp lệ: {status!r}")
        if clue.type in ("SAME", "DIFFERENT"):
            cells = p.get("cells")
            if not isinstance(cells, (list, tuple)) or len(cells) != 2 or cells[0] == cells[1]:
                raise SchemaValidationError(f"Cần đúng 2 ô khác nhau: {cells!r}")
            a, b = (self.get_variable(c) for c in cells)
            if clue.type == "SAME":
                return [[-a, b], [a, -b]]
            return [[a, b], [-a, -b]]
        if clue.type == "EXACTLY":
            vs = [self.get_variable(c) for c in self._region(p["region"])]
            k = p.get("k")
            if isinstance(k, bool) or not isinstance(k, int) or not 0 <= k <= len(vs):
                raise SchemaValidationError(f"k={k!r} không hợp lệ cho vùng {len(vs)} ô")
            clauses: list[list[int]] = []
            if k > 0:      # ít nhất k: mọi tập (n-k+1) biến có ít nhất 1 biến True
                clauses += [list(s) for s in combinations(vs, len(vs) - k + 1)]
            if k < len(vs):  # nhiều nhất k: mọi tập (k+1) biến có ít nhất 1 biến False
                clauses += [[-v for v in s] for s in combinations(vs, k + 1)]
            return clauses
        raise CNFEncodingError(f"FakeEncoder không hỗ trợ clue type {clue.type!r}")

    # ---------- KB ----------
    def build_kb(self, state: PublicState) -> CNFFormula:
        """Unit clause cho mọi ô đã biết status (gồm ô lật sẵn), rồi clause của
        các clue đã lộ theo clue_id. Chỉ đọc PublicState."""
        if state.size != self.size:
            raise SchemaValidationError(
                f"State size {state.size} khác encoder size {self.size}"
            )
        clauses: list[list[int]] = []
        for ch in sorted(state.characters, key=lambda c: self.get_variable(c.cell_id)):
            v = self.get_variable(ch.cell_id)
            if ch.status == Status.CRIMINAL:
                clauses.append([v])
            elif ch.status == Status.INNOCENT:
                clauses.append([-v])
        for clue in sorted(state.revealed_clues, key=lambda c: c.clue_id):
            clauses.extend(self.encode_clue(clue))
        n = self.size * self.size
        return CNFFormula(
            clauses=clauses,
            primary_var_map=dict(self._var),
            num_primary_vars=n,
            num_aux_vars=0,
            num_vars=n,
        )
