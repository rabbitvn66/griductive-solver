"""Tests - owner: TV5"""

import itertools

import pytest

from src.contracts.errors import CNFEncodingError, SchemaValidationError
from src.contracts.models import Clue
from src.verification.semantics import SemanticEvaluator


EVALUATOR = SemanticEvaluator()


def brute_assignments(cells):
    for values in itertools.product((False, True), repeat=len(cells)):
        yield dict(zip(cells, values))


@pytest.mark.parametrize(
    ("clue", "expected"),
    [
        (Clue("C1", "FACT", {"cell": "A1", "status": "CRIMINAL"}), True),
        (Clue("C2", "SAME", {"cells": ["A1", "B1"]}), True),
        (Clue("C3", "DIFFERENT", {"cells": ["A1", "B1"]}), False),
    ],
)
def test_binary_semantics(clue, expected):
    assignment = {"A1": True, "B1": True}
    assert EVALUATOR.evaluate(clue, assignment, 2) is expected


def test_cardinality_semantics_all_assignments():
    clue = Clue("C4", "EXACTLY", {"k": 2, "region": {"type": "ROW", "index": 1}})
    assignments = list(brute_assignments(["A1", "B1"]))
    for assignment in assignments:
        count = sum(assignment.values())
        assert EVALUATOR.evaluate(clue, assignment, 2) == (count == 2)


@pytest.mark.parametrize(
    ("clue_type", "params"),
    [
        ("AT_LEAST", {"k": 1, "region": {"type": "NEIGHBORS", "cell": "B2"}}),
        ("AT_MOST", {"k": 2, "region": {"type": "EXPLICIT", "cells": ["A1", "B2"]}}),
        ("PARITY", {"parity": "EVEN", "region": {"type": "ROW", "index": 1}}),
        (
            "COUNT_COMPARE",
            {
                "left_region": {"type": "ROW", "index": 1},
                "operator": "GE",
                "right_region": {"type": "ROW", "index": 2},
            },
        ),
    ],
)
def test_extension_and_cardinality_return_boolean(clue_type, params):
    assignment = {
        cell: True
        for row in range(1, 3)
        for column, cell in enumerate([f"{chr(64 + col)}{row}" for col in range(1, 3)], 1)
    }
    result = EVALUATOR.evaluate(Clue("CX", clue_type, params), assignment, 2)
    assert isinstance(result, bool)


def test_region_neighbors_excludes_center_and_is_sorted():
    region = EVALUATOR.resolve_region({"type": "NEIGHBORS", "cell": "B2"}, 3)
    assert region == ["A1", "B1", "C1", "A2", "C2", "A3", "B3", "C3"]


def test_invalid_assignment_or_region_raises_schema_error():
    clue = Clue("C", "FACT", {"cell": "A1", "status": "CRIMINAL"})
    with pytest.raises(SchemaValidationError):
        EVALUATOR.evaluate(clue, {}, 2)
    with pytest.raises(SchemaValidationError):
        EVALUATOR.resolve_region({"type": "ROW", "index": 3}, 2)


@pytest.mark.parametrize("cell", ["a1", "A0", "AA1", "A01"])
def test_tv2_loader_rejects_invalid_cell_format(cell):
    clue = Clue("C", "FACT", {"cell": cell, "status": "CRIMINAL"})
    with pytest.raises(SchemaValidationError):
        EVALUATOR.evaluate(clue, {cell: True}, 3)


def test_flavor_is_non_logical_like_tv2_loader():
    clue = Clue("FL", "FLAVOR", {"text": "Alice is mysterious"})
    with pytest.raises(CNFEncodingError):
        EVALUATOR.evaluate(clue, {}, 3)


def test_flavor_requires_nonempty_text():
    clue = Clue("FL", "FLAVOR", {"text": "   "})
    with pytest.raises(SchemaValidationError):
        EVALUATOR.evaluate(clue, {}, 3)
