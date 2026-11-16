"""FACT/SAME/DIFFERENT + EXACTLY/AT_LEAST/AT_MOST -> CNF.

Owner: TV1
Encoding trực tiếp (không biến phụ): num_aux = 0.
"""
from itertools import combinations

from src.contracts.errors import SchemaValidationError
from src.logic.regions import resolve_region


def _two_cells(params: dict) -> tuple[str, str]:
    cells = params.get("cells")
    if not isinstance(cells, (list, tuple)) or len(cells) != 2 or cells[0] == cells[1]:
        raise SchemaValidationError(f"Cần đúng 2 ô khác nhau: {cells!r}")
    return cells[0], cells[1]


def encode_fact(params, alloc, size) -> list[list[int]]:
    v = alloc.primary(params["cell"])
    status = str(getattr(params["status"], "value", params["status"]))
    if status == "CRIMINAL":
        return [[v]]
    if status == "INNOCENT":
        return [[-v]]
    raise SchemaValidationError(f"FACT status không hợp lệ: {status!r}")


def encode_same(params, alloc, size) -> list[list[int]]:
    a, b = (alloc.primary(c) for c in _two_cells(params))
    return [[-a, b], [a, -b]]            # a <-> b


def encode_different(params, alloc, size) -> list[list[int]]:
    a, b = (alloc.primary(c) for c in _two_cells(params))
    return [[a, b], [-a, -b]]            # a xor b


def _region_vars_and_k(params, alloc, size) -> tuple[list[int], int]:
    cells = resolve_region(params["region"], size)
    k = params.get("k")
    if isinstance(k, bool) or not isinstance(k, int) or not 0 <= k <= len(cells):
        raise SchemaValidationError(
            f"k={k!r} không hợp lệ cho vùng có {len(cells)} ô"
        )
    return [alloc.primary(c) for c in cells], k


def _at_least(vs: list[int], k: int) -> list[list[int]]:
    # Mọi tập con n-k+1 biến có ít nhất 1 biến True.
    if k == 0:
        return []
    return [list(sub) for sub in combinations(vs, len(vs) - k + 1)]


def _at_most(vs: list[int], k: int) -> list[list[int]]:
    # Mọi tập con k+1 biến có ít nhất 1 biến False.
    if k == len(vs):
        return []
    return [[-v for v in sub] for sub in combinations(vs, k + 1)]


def encode_at_least(params, alloc, size) -> list[list[int]]:
    vs, k = _region_vars_and_k(params, alloc, size)
    return _at_least(vs, k)


def encode_at_most(params, alloc, size) -> list[list[int]]:
    vs, k = _region_vars_and_k(params, alloc, size)
    return _at_most(vs, k)


def encode_exactly(params, alloc, size) -> list[list[int]]:
    vs, k = _region_vars_and_k(params, alloc, size)
    return _at_least(vs, k) + _at_most(vs, k)