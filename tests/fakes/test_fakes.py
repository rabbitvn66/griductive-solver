"""Kiểm chứng chính các fake (BruteForceSolver, FakeEncoder, puzzle) - owner: TV4."""
from itertools import product

import pytest

from src.contracts.enums import SATStatus, Status
from src.contracts.errors import CNFEncodingError, SchemaValidationError
from src.contracts.models import CNFFormula, Clue
from tests.fakes import (
    INITIAL_FORCED_B, ORDER_A, ORDER_B, PUZZLE_A, PUZZLE_B,
    BruteForceSolver, FakeEncoder, make_public_state, states_along,
)
from tests.fakes.puzzles import CELLS_3X3


def cnf(clauses, n):
    return CNFFormula(clauses, {}, n, 0, n)


# ---------------------------------------------------------------- solver
def test_empty_cnf_is_sat_with_full_assignment():
    res = BruteForceSolver().solve(cnf([], 3))
    assert res.status == SATStatus.SAT
    assert sorted(res.assignment) == [1, 2, 3]


def test_empty_clause_is_unsat_without_assignment():
    res = BruteForceSolver().solve(cnf([[]], 2))
    assert res.status == SATStatus.UNSAT and res.assignment is None


def test_assumptions_apply_once_and_do_not_mutate_formula():
    f = cnf([[1, 2]], 2)
    s = BruteForceSolver()
    assert s.solve(f, [-1, -2]).status == SATStatus.UNSAT
    assert s.solve(f).status == SATStatus.SAT
    assert f.clauses == [[1, 2]]
    assert s.calls == [(-1, -2), ()]


def test_sat_assignment_satisfies_every_clause():
    f = cnf([[1, -2], [2, 3], [-1, -3]], 3)
    asg = BruteForceSolver().solve(f).assignment
    assert all(any(asg[abs(l)] == (l > 0) for l in c) for c in f.clauses)


def test_deterministic():
    f = cnf([[1, 2], [-1, 3]], 3)
    assert BruteForceSolver().solve(f).assignment == BruteForceSolver().solve(f).assignment


def test_enumerate_models_counts_and_is_not_a_solver_call():
    s = BruteForceSolver()
    assert len(s.enumerate_models(cnf([[1, 2]], 2))) == 3
    assert s.call_count == 0


def test_rejects_more_than_25_vars_and_bad_literals():
    with pytest.raises(ValueError):
        BruteForceSolver().solve(cnf([], 26))
    with pytest.raises(ValueError):
        BruteForceSolver().solve(cnf([[3]], 2))
    with pytest.raises(ValueError):
        BruteForceSolver().solve(cnf([], 2), [0])


# ---------------------------------------------------------------- encoder
def evaluate(clue: Clue, a: dict[str, bool]) -> bool:
    """Evaluator riêng cho test, không gọi encoder."""
    p = clue.params
    if clue.type == "FACT":
        return a[p["cell"]] == (p["status"] == "CRIMINAL")
    if clue.type == "SAME":
        return a[p["cells"][0]] == a[p["cells"][1]]
    if clue.type == "DIFFERENT":
        return a[p["cells"][0]] != a[p["cells"][1]]
    if clue.type == "EXACTLY":
        r = p["region"]
        if r["type"] == "ROW":
            cells = [f"{c}{r['index']}" for c in "ABC"]
        elif r["type"] == "COLUMN":
            cells = [f"{r['index']}{i}" for i in (1, 2, 3)]
        elif r["type"] == "NEIGHBORS":
            cells = {"B2": [c for c in CELLS_3X3 if c != "B2"],
                     "A1": ["B1", "A2", "B2"]}[r["cell"]]
        else:
            cells = r["cells"]
        return sum(a[c] for c in cells) == p["k"]
    raise AssertionError(clue.type)


CLUE_CASES = [
    Clue("c", "FACT", {"cell": "B2", "status": "CRIMINAL"}),
    Clue("c", "FACT", {"cell": "B2", "status": Status.INNOCENT}),
    Clue("c", "SAME", {"cells": ["A1", "C3"]}),
    Clue("c", "DIFFERENT", {"cells": ["A1", "C3"]}),
    Clue("c", "EXACTLY", {"k": 0, "region": {"type": "ROW", "index": 2}}),
    Clue("c", "EXACTLY", {"k": 2, "region": {"type": "COLUMN", "index": "B"}}),
    Clue("c", "EXACTLY", {"k": 3, "region": {"type": "ROW", "index": 1}}),
    Clue("c", "EXACTLY", {"k": 3, "region": {"type": "NEIGHBORS", "cell": "B2"}}),
    Clue("c", "EXACTLY", {"k": 1, "region": {"type": "NEIGHBORS", "cell": "A1"}}),
    Clue("c", "EXACTLY", {"k": 2, "region": {"type": "EXPLICIT", "cells": ["C3", "A1", "B2"]}}),
]


@pytest.mark.parametrize("clue", CLUE_CASES, ids=lambda c: f"{c.type}-{c.params}")
def test_clue_cnf_matches_semantics_on_every_assignment(clue):
    enc = FakeEncoder(3)
    clauses = enc.encode_clue(clue)
    for values in product((False, True), repeat=9):
        by_var = {i + 1: v for i, v in enumerate(values)}
        by_cell = {cell: by_var[enc.get_variable(cell)] for cell in CELLS_3X3}
        cnf_ok = all(any(by_var[abs(l)] == (l > 0) for l in c) for c in clauses)
        assert cnf_ok == evaluate(clue, by_cell)


def test_variables_are_row_major_from_1():
    enc = FakeEncoder(3)
    assert [enc.get_variable(c) for c in CELLS_3X3] == list(range(1, 10))
    with pytest.raises(SchemaValidationError):
        enc.get_variable("D1")


def test_flavor_is_empty_and_unknown_type_raises():
    enc = FakeEncoder(3)
    assert enc.encode_clue(Clue("c", "FLAVOR", {"text": "x"})) == []
    with pytest.raises(CNFEncodingError):
        enc.encode_clue(Clue("c", "PARITY", {"parity": "ODD", "region": {"type": "ROW", "index": 1}}))


def test_invalid_k_and_cells_raise_schema_error():
    enc = FakeEncoder(3)
    with pytest.raises(SchemaValidationError):
        enc.encode_clue(Clue("c", "EXACTLY", {"k": 4, "region": {"type": "ROW", "index": 1}}))
    with pytest.raises(SchemaValidationError):
        enc.encode_clue(Clue("c", "SAME", {"cells": ["A1", "A1"]}))
    with pytest.raises(SchemaValidationError):
        enc.encode_clue(Clue("c", "SAME", {"cells": ["A1", "Z9"]}))


def test_build_kb_has_unit_clauses_for_known_cells_including_initial_flip():
    state = make_public_state(PUZZLE_B)            # A1 (C) và C3 (I) lật sẵn
    kb = FakeEncoder(3).build_kb(state)
    assert kb.clauses[:2] == [[1], [-9]]           # row-major: A1=1, C3=9
    assert (kb.num_primary_vars, kb.num_aux_vars, kb.num_vars) == (9, 0, 9)
    assert kb.primary_var_map["C2"] == 6


def test_build_kb_is_deterministic_and_checks_size():
    state = make_public_state(PUZZLE_A)
    assert FakeEncoder(3).build_kb(state) == FakeEncoder(3).build_kb(state)
    with pytest.raises(SchemaValidationError):
        FakeEncoder(4).build_kb(state)


# ---------------------------------------------------------------- puzzle
@pytest.mark.parametrize("puzzle", [PUZZLE_A, PUZZLE_B], ids=lambda p: p.puzzle_id)
def test_full_clue_set_has_exactly_one_model_equal_to_solution(puzzle):
    enc, solver = FakeEncoder(3), BruteForceSolver()
    clauses = [c for clue in puzzle.all_clues() for c in enc.encode_clue(clue)]
    models = solver.enumerate_models(cnf(clauses, 9))
    assert len(models) == 1
    for cell, status in puzzle.solution.items():
        assert models[0][enc.get_variable(cell)] == (status == Status.CRIMINAL)


@pytest.mark.parametrize("puzzle", [PUZZLE_A, PUZZLE_B], ids=lambda p: p.puzzle_id)
def test_every_clue_is_true_under_solution(puzzle):
    a = {c: s == Status.CRIMINAL for c, s in puzzle.solution.items()}
    assert all(evaluate(clue, a) for clue in puzzle.all_clues())


@pytest.mark.parametrize("puzzle", [PUZZLE_A, PUZZLE_B], ids=lambda p: p.puzzle_id)
def test_public_state_hides_unrevealed(puzzle):
    state = make_public_state(puzzle)
    for ch in state.characters:
        if ch.cell_id in puzzle.initial_revealed:
            assert ch.revealed and ch.status == puzzle.solution[ch.cell_id]
            assert ch.clue is puzzle.clue_of[ch.cell_id]
        else:
            assert not ch.revealed and ch.status == Status.UNKNOWN and ch.clue is None
    assert [c.clue_id for c in state.revealed_clues] == [
        f"CL_{c}" for c in puzzle.initial_revealed
    ]
    assert state.proved_verdicts == {} and state.step == 0


def forced_cells(state):
    """Ô bị ép theo định nghĩa no-guess, dùng fake. Row-major."""
    enc, solver = FakeEncoder(state.size), BruteForceSolver()
    kb = enc.build_kb(state)
    out = {}
    for ch in sorted(state.characters, key=lambda c: enc.get_variable(c.cell_id)):
        if ch.revealed:
            continue
        v = enc.get_variable(ch.cell_id)
        if solver.solve(kb, [-v]).status == SATStatus.UNSAT:
            out[ch.cell_id] = Status.CRIMINAL
        elif solver.solve(kb, [v]).status == SATStatus.UNSAT:
            out[ch.cell_id] = Status.INNOCENT
    return out


@pytest.mark.parametrize(
    "puzzle,order", [(PUZZLE_A, ORDER_A), (PUZZLE_B, ORDER_B)], ids=["A", "B"]
)
def test_sequentially_solvable_in_documented_order(puzzle, order):
    for state, (cell, status) in zip(states_along(puzzle, order), order):
        forced = forced_cells(state)
        assert forced, "bị kẹt: không còn verdict nào được chứng minh"
        assert next(iter(forced.items())) == (cell, status)
        assert puzzle.solution[cell] == status


def test_puzzle_a_forces_exactly_one_cell_each_step():
    for state in states_along(PUZZLE_A, ORDER_A)[:-1]:
        assert len(forced_cells(state)) == 1


def test_puzzle_b_initial_forced_set_and_unknown_cells():
    state = make_public_state(PUZZLE_B)
    assert forced_cells(state) == INITIAL_FORCED_B
    unknown = {c.cell_id for c in state.characters if not c.revealed} - set(INITIAL_FORCED_B)
    assert unknown == {"A2", "B2", "C2", "A3"}      # SAT ở cả hai giả thiết
