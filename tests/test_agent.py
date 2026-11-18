"""Tests - owner: TV4. Dùng BruteForceSolver + FakeEncoder, không phụ thuộc DPLL thật."""
import copy
from dataclasses import replace

import pytest

from src.agent.entailment import EntailmentChecker
from src.contracts.enums import SATStatus, Status
from src.contracts.errors import InconsistentKBError, SchemaValidationError
from src.contracts.models import (
    CNFFormula, CharacterPublic, Clue, PublicState, SATResult, SolverStats,
)
from tests.fakes import (
    INITIAL_FORCED_B, ORDER_A, ORDER_B, PUZZLE_A, PUZZLE_B,
    BruteForceSolver, FakeEncoder, make_public_state, states_along,
)


def checker(solver=None, shortcut=True):
    return EntailmentChecker(FakeEncoder, solver or BruteForceSolver(), shortcut)


# ------------------------------------------------ ví dụ trong đề: (A∨B)∧(¬A∨B)
class ExampleEncoder:
    """Encoder giả trả đúng KB (A∨B)∧(¬A∨B) với A=A1 (biến 1), B=B1 (biến 2)."""

    def __init__(self, size):
        self.size = size

    def get_variable(self, cell_id):
        return {"A1": 1, "B1": 2}[cell_id]

    def build_kb(self, state):
        return CNFFormula([[1, 2], [-1, 2]], {"A1": 1, "B1": 2}, 2, 0, 2)


def example_state():
    chars = tuple(
        CharacterPublic(c, f"P{c}", "Tester", Status.UNKNOWN, False, None)
        for c in ("A1", "B1")
    )
    return PublicState("example", 2, chars, (), {}, 0)


@pytest.mark.parametrize("shortcut", [True, False])
def test_example_from_assignment_b_criminal_a_unknown(shortcut):
    c = EntailmentChecker(ExampleEncoder, BruteForceSolver(), shortcut)
    state = example_state()
    assert c.classify_cell(state, "B1")[0] == Status.CRIMINAL
    assert c.classify_cell(state, "A1")[0] == Status.UNKNOWN


def test_example_traces_with_and_without_shortcut():
    state = example_state()
    on = EntailmentChecker(ExampleEncoder, BruteForceSolver(), True)
    off = EntailmentChecker(ExampleEncoder, BruteForceSolver(), False)
    # Model ban đầu: A=False, B=True.
    assert [t.assumptions for t in on.classify_cell(state, "B1")[1]] == [[], [-2]]
    assert [t.assumptions for t in on.classify_cell(state, "A1")[1]] == [[], [1]]
    assert [t.assumptions for t in off.classify_cell(state, "A1")[1]] == [[], [-1], [1]]


# ------------------------------------------------ KB mâu thuẫn
def inconsistent_state():
    state = make_public_state(PUZZLE_A)      # A1 lật sẵn là CRIMINAL
    bad = Clue("BAD", "FACT", {"cell": "A1", "status": "INNOCENT"})
    return replace(state, revealed_clues=state.revealed_clues + (bad,))


def test_inconsistent_kb_raises_in_check_and_classify():
    state = inconsistent_state()
    with pytest.raises(InconsistentKBError):
        checker().check_consistency(state)
    for cell in ("A1", "B1", "C3"):
        with pytest.raises(InconsistentKBError):
            checker().classify_cell(state, cell)


def test_inconsistent_stops_after_one_sat_call():
    solver = BruteForceSolver()
    with pytest.raises(InconsistentKBError):
        checker(solver).classify_cell(inconsistent_state(), "B1")
    assert solver.call_count == 1


def test_check_consistency_returns_a_model_of_the_kb():
    state = make_public_state(PUZZLE_A)
    model = checker().check_consistency(state)
    kb = FakeEncoder(3).build_kb(state)
    assert sorted(model) == list(range(1, 10))
    assert all(any(model[abs(l)] == (l > 0) for l in c) for c in kb.clauses)


def test_solver_returning_sat_without_assignment_is_a_programming_error():
    class Broken:
        def solve(self, formula, assumptions=None):
            return SATResult(SATStatus.SAT, None, SolverStats())

    with pytest.raises(RuntimeError):
        checker(Broken()).check_consistency(make_public_state(PUZZLE_A))


# ------------------------------------------------ phân loại trên puzzle fake
ALL_STATES = (
    [(PUZZLE_A, s) for s in states_along(PUZZLE_A, ORDER_A)]
    + [(PUZZLE_B, s) for s in states_along(PUZZLE_B, ORDER_B)]
)


def classify_all_cells(c, state):
    return {
        ch.cell_id: c.classify_cell(state, ch.cell_id)
        for ch in state.characters
    }


def test_initial_classification_puzzle_a_only_b1_forced():
    state = make_public_state(PUZZLE_A)
    result = {k: v[0] for k, v in classify_all_cells(checker(), state).items()}
    assert result["A1"] == Status.CRIMINAL            # ô lật sẵn: status công khai
    assert result["B1"] == Status.INNOCENT
    assert all(
        s == Status.UNKNOWN for k, s in result.items() if k not in ("A1", "B1")
    )


def test_initial_classification_puzzle_b():
    state = make_public_state(PUZZLE_B)
    result = {k: v[0] for k, v in classify_all_cells(checker(), state).items()}
    forced = {k: s for k, s in result.items() if s != Status.UNKNOWN
              and k not in PUZZLE_B.initial_revealed}
    assert forced == INITIAL_FORCED_B
    for cell in ("A2", "B2", "C2", "A3"):
        assert result[cell] == Status.UNKNOWN


@pytest.mark.parametrize("puzzle,state", ALL_STATES)
def test_no_guessing_every_decided_cell_matches_hidden_solution(puzzle, state):
    # Hidden solution chỉ dùng để chấm test, Agent không biết.
    for cell, (status, _) in classify_all_cells(checker(), state).items():
        if status != Status.UNKNOWN:
            assert status == puzzle.solution[cell]


@pytest.mark.parametrize("puzzle,state", ALL_STATES)
def test_shortcut_gives_same_classification_with_no_more_sat_calls(puzzle, state):
    on, off = checker(shortcut=True), checker(shortcut=False)
    for cell in (ch.cell_id for ch in state.characters):
        s_on, t_on = on.classify_cell(state, cell)
        s_off, t_off = off.classify_cell(state, cell)
        assert s_on == s_off
        assert len(t_on) <= len(t_off)


def test_shortcut_is_strictly_cheaper_overall():
    def total(shortcut):
        solver = BruteForceSolver()
        c = checker(solver, shortcut)
        for _, state in ALL_STATES:
            classify_all_cells(c, state)
        return solver.call_count

    assert total(True) < total(False)


@pytest.mark.parametrize("shortcut", [True, False])
def test_trace_records_exactly_the_real_sat_calls(shortcut):
    for _, state in ALL_STATES:
        for ch in state.characters:
            solver = BruteForceSolver()
            _, trace = checker(solver, shortcut).classify_cell(state, ch.cell_id)
            assert len(trace) == solver.call_count
            assert [t.assumptions for t in trace] == [list(a) for a in solver.calls]
            assert trace[0].assumptions == [] and trace[0].result == SATStatus.SAT


def test_revealed_cell_costs_only_the_consistency_call():
    state = make_public_state(PUZZLE_B)
    status, trace = checker().classify_cell(state, "C3")
    assert status == Status.INNOCENT
    assert len(trace) == 1


def test_unknown_cell_id_raises_schema_error():
    with pytest.raises(SchemaValidationError):
        checker().classify_cell(make_public_state(PUZZLE_A), "Z9")


# ------------------------------------------------ bất biến
def test_original_cnf_is_never_mutated_and_assumptions_are_units():
    class Recording(BruteForceSolver):
        def solve(self, formula, assumptions=None):
            before = copy.deepcopy(formula.clauses)
            result = super().solve(formula, assumptions)
            assert formula.clauses == before
            return result

    solver = Recording()
    classify_all_cells(checker(solver), make_public_state(PUZZLE_B))
    assert solver.call_count > 0
    for call in solver.calls:
        assert len(call) <= 1                          # [] hoặc một literal


def test_deterministic_same_input_same_output_and_trace():
    state = make_public_state(PUZZLE_B)
    def run():
        out = classify_all_cells(checker(), state)
        return {k: (s, [(t.assumptions, t.result) for t in tr]) for k, (s, tr) in out.items()}
    assert run() == run()


def test_new_encoder_is_created_for_each_kb_build():
    made = []

    def factory(size):
        made.append(size)
        return FakeEncoder(size)

    c = EntailmentChecker(factory, BruteForceSolver())
    state = make_public_state(PUZZLE_A)
    c.check_consistency(state)
    c.classify_cell(state, "B1")
    assert made == [3, 3]
