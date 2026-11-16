"""Tests - owner: TV1"""

import json
from itertools import product

import pytest

from src.contracts.enums import SATStatus, Status, VerdictOutcome
from src.contracts.errors import InvalidActionError
from src.contracts.models import SATResult, SolverStats
from src.game.engine import GameEngine
from src.game.verifier import SATVerdictVerifier


class BruteForceSolver:
    """Solver giả cho test (chỉ dùng cho CNF nhỏ), cùng interface với DPLLSolver."""

    def solve(self, formula, assumptions=None):
        clauses = list(formula.clauses) + [[a] for a in (assumptions or [])]
        n = formula.num_vars
        for vals in product([False, True], repeat=n):
            asg = {i + 1: v for i, v in enumerate(vals)}
            if all(any(asg[abs(l)] == (l > 0) for l in c) for c in clauses):
                return SATResult(SATStatus.SAT, asg, SolverStats())
        return SATResult(SATStatus.UNSAT, None, SolverStats())


PUZZLE = {
    "puzzle_id": "tiny_2x2",
    "size": 2,
    "characters": [
        {"cell_id": "A1", "name": "Alice", "profession": "Doctor", "status": "CRIMINAL", "clue_id": "CL01"},
        {"cell_id": "B1", "name": "Bob", "profession": "Teacher", "status": "INNOCENT", "clue_id": "CL02"},
        {"cell_id": "A2", "name": "Carl", "profession": "Cook", "status": "INNOCENT", "clue_id": "CL03"},
        {"cell_id": "B2", "name": "Dana", "profession": "Judge", "status": "CRIMINAL", "clue_id": "CL04"},
    ],
    "clues": [
        {"clue_id": "CL01", "type": "DIFFERENT", "cells": ["A1", "B1"]},
        {"clue_id": "CL02", "type": "SAME", "cells": ["B1", "A2"]},
        {"clue_id": "CL03", "type": "EXACTLY", "k": 1, "region": {"type": "ROW", "index": 2}},
        {"clue_id": "CL04", "type": "AT_LEAST", "k": 1, "region": {"type": "COLUMN", "index": "B"}},
    ],
    "initial_revealed": ["A1"],
}


@pytest.fixture
def engine(tmp_path):
    path = tmp_path / "p.json"
    path.write_text(json.dumps(PUZZLE), encoding="utf-8")
    eng = GameEngine(SATVerdictVerifier(BruteForceSolver()))
    eng.load(str(path))
    return eng


def test_initial_state_hides_unrevealed(engine):
    st = engine.get_public_state()
    by = {c.cell_id: c for c in st.characters}
    assert by["A1"].revealed and by["A1"].status == Status.CRIMINAL
    assert by["A1"].clue.clue_id == "CL01"
    for cid in ("B1", "A2", "B2"):
        assert not by[cid].revealed
        assert by[cid].status == Status.UNKNOWN
        assert by[cid].clue is None
    assert [c.clue_id for c in st.revealed_clues] == ["CL01"]
    assert not engine.is_solved()


def test_not_provable_keeps_state(engine):
    before = engine.get_public_state()
    res = engine.submit_verdict("A2", Status.CRIMINAL)
    assert res.outcome == VerdictOutcome.NOT_PROVABLE
    assert res.revealed_clue is None
    assert engine.get_public_state() == before


def test_contradicted_keeps_state(engine):
    before = engine.get_public_state()
    res = engine.submit_verdict("B1", Status.CRIMINAL)
    assert res.outcome == VerdictOutcome.CONTRADICTED
    assert engine.get_public_state() == before


def test_accept_reveals_only_that_clue(engine):
    res = engine.submit_verdict("B1", Status.INNOCENT)
    assert res.outcome == VerdictOutcome.ACCEPTED
    assert res.revealed_clue.clue_id == "CL02"
    st = res.public_state
    assert st.step == 1
    assert st.proved_verdicts == {"B1": Status.INNOCENT}
    assert [c.clue_id for c in st.revealed_clues] == ["CL01", "CL02"]
    by = {c.cell_id: c for c in st.characters}
    assert by["A2"].clue is None and by["B2"].clue is None


def test_full_solve_and_restart(engine):
    initial = engine.get_public_state()
    for cid, v in [("B1", Status.INNOCENT), ("A2", Status.INNOCENT), ("B2", Status.CRIMINAL)]:
        assert engine.submit_verdict(cid, v).outcome == VerdictOutcome.ACCEPTED
    assert engine.is_solved()
    assert engine.restart() == initial
    assert not engine.is_solved()


def test_invalid_actions(engine):
    with pytest.raises(InvalidActionError):
        engine.submit_verdict("A1", Status.CRIMINAL)      # đã giải
    with pytest.raises(InvalidActionError):
        engine.submit_verdict("Z9", Status.CRIMINAL)      # không tồn tại
    with pytest.raises(InvalidActionError):
        engine.submit_verdict("B1", "MAYBE")              # verdict sai
    with pytest.raises(InvalidActionError):
        engine.submit_verdict("B1", Status.UNKNOWN)