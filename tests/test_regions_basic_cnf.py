"""Tests - owner: TV1"""

from itertools import product

import pytest

from src.contracts.enums import Status
from src.contracts.errors import CNFEncodingError, SchemaValidationError
from src.contracts.models import CharacterPublic, Clue, PublicState
from src.logic.basic_encoder import (
    encode_at_least,
    encode_at_most,
    encode_different,
    encode_exactly,
    encode_fact,
    encode_same,
)
from src.logic.kb_builder import CNFEncoder, kb_stats
from src.logic.regions import all_cells, resolve_region
from src.logic.variables import VarAllocator


# ---------- helpers ----------
def cnf_sat(clauses, assignment):
    """assignment: dict var -> bool."""
    return all(any(assignment[abs(l)] == (l > 0) for l in c) for c in clauses)


def make_state(size, clues, known=None):
    known = known or {}
    chars = tuple(
        CharacterPublic(c, "n", "p", known.get(c, Status.UNKNOWN), c in known, None)
        for c in all_cells(size)
    )
    return PublicState("t", size, chars, tuple(clues), {}, 0)


# ---------- regions ----------
def test_row_and_column():
    assert resolve_region({"type": "ROW", "index": 2}, 3) == ["A2", "B2", "C2"]
    assert resolve_region({"type": "COLUMN", "index": "B"}, 3) == ["B1", "B2", "B3"]


def test_neighbors_interior_edge_corner():
    assert len(resolve_region({"type": "NEIGHBORS", "cell": "B2"}, 3)) == 8
    assert len(resolve_region({"type": "NEIGHBORS", "cell": "B1"}, 3)) == 5
    assert resolve_region({"type": "NEIGHBORS", "cell": "A1"}, 3) == ["B1", "A2", "B2"]
    assert "B2" not in resolve_region({"type": "NEIGHBORS", "cell": "B2"}, 3)


def test_explicit_sorted_row_major():
    r = {"type": "EXPLICIT", "cells": ["C3", "A1", "B2"]}
    assert resolve_region(r, 3) == ["A1", "B2", "C3"]


@pytest.mark.parametrize(
    "region",
    [
        {"type": "ROW", "index": 4},
        {"type": "COLUMN", "index": "D"},
        {"type": "NEIGHBORS", "cell": "D1"},
        {"type": "EXPLICIT", "cells": ["A1", "A1"]},
        {"type": "EXPLICIT", "cells": []},
        {"type": "EXPLICIT", "cells": ["Z9"]},
        {"type": "DIAGONAL"},
    ],
)
def test_invalid_regions(region):
    with pytest.raises(SchemaValidationError):
        resolve_region(region, 3)


# ---------- variables ----------
def test_variable_mapping_row_major():
    a = VarAllocator(3)
    assert [a.primary(c) for c in all_cells(3)] == list(range(1, 10))
    assert a.primary("A2") == 4


def test_aux_allocation_and_reset():
    a = VarAllocator(3)
    assert a.new_aux() == 10
    assert a.new_aux() == 11
    assert a.num_aux == 2
    a.reset()
    assert a.num_aux == 0
    assert a.new_aux() == 10


def test_unknown_cell_rejected():
    with pytest.raises(SchemaValidationError):
        VarAllocator(3).primary("D4")


# ---------- binary clues ----------
def test_fact():
    a = VarAllocator(3)
    assert encode_fact({"cell": "A1", "status": "CRIMINAL"}, a, 3) == [[1]]
    assert encode_fact({"cell": "A1", "status": "INNOCENT"}, a, 3) == [[-1]]


def test_same_and_different_semantics():
    a = VarAllocator(3)
    same = encode_same({"cells": ["A1", "B1"]}, a, 3)
    diff = encode_different({"cells": ["A1", "B1"]}, a, 3)
    for x, y in product([False, True], repeat=2):
        asg = {1: x, 2: y}
        assert cnf_sat(same, asg) == (x == y)
        assert cnf_sat(diff, asg) == (x != y)


def test_binary_needs_two_distinct_cells():
    a = VarAllocator(3)
    with pytest.raises(SchemaValidationError):
        encode_same({"cells": ["A1", "A1"]}, a, 3)
    with pytest.raises(SchemaValidationError):
        encode_different({"cells": ["A1"]}, a, 3)


# ---------- counting clues ----------
REGIONS = [
    {"type": "ROW", "index": 1},
    {"type": "NEIGHBORS", "cell": "B2"},
    {"type": "EXPLICIT", "cells": ["A1", "B2", "C3", "A3"]},
]


@pytest.mark.parametrize("region", REGIONS)
@pytest.mark.parametrize(
    "fn,op",
    [
        (encode_exactly, lambda s, k: s == k),
        (encode_at_least, lambda s, k: s >= k),
        (encode_at_most, lambda s, k: s <= k),
    ],
)
def test_counting_equivalence(region, fn, op):
    size = 3
    cells = resolve_region(region, size)
    a = VarAllocator(size)
    vs = [a.primary(c) for c in cells]
    for k in range(len(cells) + 1):
        clauses = fn({"k": k, "region": region}, a, size)
        for values in product([False, True], repeat=len(vs)):
            asg = dict(zip(vs, values))
            assert cnf_sat(clauses, asg) == op(sum(values), k), (k, values)
    assert a.num_aux == 0


@pytest.mark.parametrize("k", [-1, 4, "1", True, 1.0])
def test_invalid_k(k):
    with pytest.raises(SchemaValidationError):
        encode_exactly({"k": k, "region": {"type": "ROW", "index": 1}}, VarAllocator(3), 3)


# ---------- KB builder ----------
def test_build_kb_units_then_clues_and_stats():
    c1 = Clue("CL01", "DIFFERENT", {"cells": ["A1", "B1"]})
    c2 = Clue("CL02", "EXACTLY", {"k": 1, "region": {"type": "ROW", "index": 1}})
    st = make_state(3, [c2, c1], known={"A1": Status.CRIMINAL, "C3": Status.INNOCENT})
    f = CNFEncoder(3).build_kb(st)
    assert f.clauses[0] == [1]          # A1 criminal
    assert f.clauses[1] == [-9]         # C3 innocent
    assert f.clauses[2:4] == [[1, 2], [-1, -2]]   # CL01 trước CL02
    assert kb_stats(f) == {"primary_vars": 9, "aux_vars": 0, "clauses": len(f.clauses)}


def test_build_kb_deterministic():
    c1 = Clue("CL01", "SAME", {"cells": ["A1", "B2"]})
    st = make_state(3, [c1], known={"A1": Status.INNOCENT})
    enc = CNFEncoder(3)
    f1, f2 = enc.build_kb(st), enc.build_kb(st)
    assert f1.clauses == f2.clauses
    assert f1.primary_var_map == f2.primary_var_map


def test_unknown_clue_type_raises():
    enc = CNFEncoder(3)
    with pytest.raises(CNFEncodingError):
        enc.encode_clue(Clue("CL01", "WEIRD", {}))


def test_flavor_clue_adds_nothing():
    assert CNFEncoder(3).encode_clue(Clue("CL01", "FLAVOR", {"text": "hi"})) == []