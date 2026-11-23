import runpy
import sys
from itertools import product
from pathlib import Path
from types import ModuleType

import pytest


class FakeAllocator:
    def primary(self, cell_id: str) -> int:
        return {"A1": 1, "B1": 2, "C1": 3}[cell_id]


@pytest.fixture
def encode_count_compare(monkeypatch):
    # Stub the resolver only while loading extensions.py.
    regions = ModuleType("src.logic.regions")

    def fake_resolve_region(region, size):
        return region["cells"]

    regions.resolve_region = fake_resolve_region
    extensions_path = (
        Path(__file__).resolve().parents[1] / "src" / "logic" / "extensions.py"
    )

    with monkeypatch.context() as patch:
        patch.setitem(sys.modules, "src.logic.regions", regions)
        namespace = runpy.run_path(str(extensions_path))

    return namespace["encode_count_compare"]


def satisfies_cnf(clauses, assignment):
    # A clause needs at least one true literal; all clauses must be true.
    return all(
        any(assignment[abs(literal)] == (literal > 0) for literal in clause)
        for clause in clauses
    )


@pytest.mark.parametrize(
    ("operator", "allowed"),
    [
        ("EQ", {(False, False), (True, True)}),
        ("LT", {(False, True)}),
        ("LE", {(False, False), (False, True), (True, True)}),
        ("GT", {(True, False)}),
        ("GE", {(False, False), (True, False), (True, True)}),
    ],
)
def test_count_compare_operators(encode_count_compare, operator, allowed):
    params = {
        "left_region": {"type": "EXPLICIT", "cells": ["A1"]},
        "operator": operator,
        "right_region": {"type": "EXPLICIT", "cells": ["B1"]},
    }

    clauses = encode_count_compare(params, FakeAllocator(), 3)

    for a1, b1 in product((False, True), repeat=2):
        actual = satisfies_cnf(clauses, {1: a1, 2: b1})
        expected = (a1, b1) in allowed
        assert actual == expected, f"{operator}: A1={a1}, B1={b1}"


def test_count_compare_with_overlapping_regions(encode_count_compare):
    params = {
        "left_region": {"type": "EXPLICIT", "cells": ["A1", "B1"]},
        "operator": "GT",
        "right_region": {"type": "EXPLICIT", "cells": ["B1", "C1"]},
    }

    clauses = encode_count_compare(params, FakeAllocator(), 3)

    # B1 is counted on both sides, so only A1 and C1 decide the result.
    for a1, b1, c1 in product((False, True), repeat=3):
        actual = satisfies_cnf(clauses, {1: a1, 2: b1, 3: c1})
        expected = a1 and not c1
        assert actual == expected, f"A1={a1}, B1={b1}, C1={c1}"


@pytest.mark.parametrize("kind,params", [
    ("PARITY", {"parity":"INVALID", "region":{"type":"ROW","index":1}}),
    ("PARITY", {"region":{"type":"ROW","index":1}}),
    ("COUNT_COMPARE", {"operator":"INVALID"}),
    ("COUNT_COMPARE", {"operator":"EQ"}),
])
def test_encoder_extension_api_rejects_invalid_params(kind, params):
    from src.contracts.models import Clue
    from src.contracts.errors import SchemaValidationError
    from src.logic.kb_builder import CNFEncoder
    with pytest.raises(SchemaValidationError):
        CNFEncoder(3).encode_clue(Clue("invalid", kind, params))
