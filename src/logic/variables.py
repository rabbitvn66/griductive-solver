"""Ánh xạ cell_id <-> biến, bộ cấp phát biến phụ dùng chung (TV1+TV2).

Owner: TV1
"""
from src.contracts.errors import SchemaValidationError
from src.logic.regions import all_cells


class VarAllocator:
    def __init__(self, size: int):
        self.size = size
        self._cells = all_cells(size)
        self._cell_to_var = {c: i + 1 for i, c in enumerate(self._cells)}
        self._next_aux = size * size + 1

    def primary(self, cell_id: str) -> int:
        """Biến chính 1..N², row-major."""
        try:
            return self._cell_to_var[cell_id]
        except KeyError:
            raise SchemaValidationError(f"Cell không tồn tại: {cell_id!r}") from None

    def new_aux(self) -> int:
        """Biến phụ N²+1, N²+2, ... tăng dần."""
        v = self._next_aux
        self._next_aux += 1
        return v

    def reset(self) -> None:
        """Về trạng thái ban đầu (hết aux)."""
        self._next_aux = self.size * self.size + 1

    def cell_of(self, var: int) -> str:
        """Biến chính -> cell_id (ngược của primary)."""
        if not 1 <= var <= self.size * self.size:
            raise SchemaValidationError(f"{var} không phải biến chính")
        return self._cells[var - 1]

    def primary_var_map(self) -> dict[str, int]:
        return dict(self._cell_to_var)

    @property
    def num_primary(self) -> int:
        return self.size * self.size

    @property
    def num_aux(self) -> int:
        return self._next_aux - self.size * self.size - 1