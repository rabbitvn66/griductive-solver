"""Mã hóa các manh mối PARITY và COUNT_COMPARE bằng liệt kê gán."""

from itertools import product
from operator import eq, ge, gt, le, lt

from src.contracts.errors import SchemaValidationError
from src.logic.regions import resolve_region

_MAX_ENUMERATED_VARS = 20


def _block(variables, values) -> list[int]:
    """Tạo mệnh đề loại đúng phép gán đã cho."""
    return [-v if val else v for v, val in zip(variables, values)]


def encode_parity(params, alloc, size) -> list[list[int]]:
    """Mã hóa điều kiện số tội phạm trong một vùng là chẵn hoặc lẻ."""
    if not isinstance(params, dict) or params.get("parity") not in ("ODD", "EVEN"):
        raise SchemaValidationError("PARITY requires parity EVEN or ODD")
    cells = resolve_region(params.get("region"), size)
    variables = [alloc.primary(cell) for cell in cells]
    if len(variables) > _MAX_ENUMERATED_VARS:
        raise SchemaValidationError(f"PARITY chỉ hỗ trợ tối đa {_MAX_ENUMERATED_VARS} biến")
    target = 1 if params["parity"] == "ODD" else 0

    clauses = []
    for values in product((False, True), repeat=len(variables)):
        # True ứng với CRIMINAL, nên tổng các giá trị là số tội phạm.
        if sum(values) % 2 == target:
            continue
        clauses.append(_block(variables, values))

    return clauses


def encode_count_compare(params, alloc, size) -> list[list[int]]:
    """Mã hóa phép so sánh số tội phạm giữa hai vùng."""
    if not isinstance(params, dict) or params.get("operator") not in ("EQ", "LT", "LE", "GT", "GE"):
        raise SchemaValidationError("COUNT_COMPARE requires EQ, LT, LE, GT or GE")
    left_cells = resolve_region(params.get("left_region"), size)
    right_cells = resolve_region(params.get("right_region"), size)

    left_vars = [alloc.primary(cell) for cell in left_cells]
    right_vars = [alloc.primary(cell) for cell in right_cells]

    # Mỗi biến chỉ được gán một lần, kể cả khi thuộc cả hai vùng.
    variables = sorted(set(left_vars + right_vars))
    if len(variables) > _MAX_ENUMERATED_VARS:
        raise SchemaValidationError(f"COUNT_COMPARE chỉ hỗ trợ tối đa {_MAX_ENUMERATED_VARS} biến")

    compare = {
        "EQ": eq,
        "LT": lt,
        "LE": le,
        "GT": gt,
        "GE": ge,
    }[params["operator"]]

    clauses = []
    for values in product((True, False), repeat=len(variables)):
        assignment = dict(zip(variables, values))

        left_count = sum(assignment[var] for var in left_vars)
        right_count = sum(assignment[var] for var in right_vars)

        if compare(left_count, right_count):
            continue
        clauses.append(_block(variables, values))

    return clauses
