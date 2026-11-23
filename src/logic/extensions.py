from itertools import product
from src.logic.regions import resolve_region
from operator import eq, ge, gt, le, lt
from src.contracts.errors import SchemaValidationError

def encode_parity(params, alloc, size) -> list[list[int]]:
    """Encode whether a region has an even or odd number of criminals."""

    if not isinstance(params, dict) or params.get("parity") not in ("ODD", "EVEN"):
        raise SchemaValidationError("PARITY requires parity EVEN or ODD")
    cells = resolve_region(params.get("region"), size)
    variables = [alloc.primary(cell) for cell in cells]
    target = 1 if params["parity"] == "ODD" else 0

    clauses = []

    for values in product((False, True), repeat=len(variables)):
        # True represents CRIMINAL, so sum(values) counts criminals.
        if sum(values) % 2 == target:
            continue

        # Block exactly this assignment by negating each of its literals.
        clause = [
            -var if value else var
            for var, value in zip(variables, values)
        ]

        clauses.append(clause)

    return clauses

def encode_count_compare(params, alloc, size) -> list[list[int]]:
    if not isinstance(params, dict) or params.get("operator") not in ("EQ", "LT", "LE", "GT", "GE"):
        raise SchemaValidationError("COUNT_COMPARE requires EQ, LT, LE, GT or GE")
    left_cells = resolve_region(params.get("left_region"), size)
    right_cells = resolve_region(params.get("right_region"), size)

    left_vars = [alloc.primary(cell) for cell in left_cells]
    right_vars = [alloc.primary(cell) for cell in right_cells]

    # Assign each variable once, even if it appears in both regions.
    variables = sorted(set(left_vars + right_vars))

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

        # Keep assignments that satisfy the comparison.
        if compare(left_count, right_count):
            continue

        # Block this assignment, using the same rule as in PARITY.
        clause = [
            -var if value else var
            for var, value in zip(variables, values)
        ]

        clauses.append(clause)

    return clauses
