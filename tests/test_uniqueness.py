"""Tests PuzzleValidator (uniqueness + sequentially solvable) - owner: TV4.

Solver là BruteForceSolver, encoder là fake; Engine/loader/validator là code thật
của TV1, TV2 (chỉ ở các test tích hợp). Không dùng DPLL thật.
"""
import copy
from dataclasses import replace
from itertools import product

import pytest

from src.agent.deduction import LogicAgent
from src.agent.uniqueness import PuzzleValidator
from src.agent.verifier import EntailmentVerdictVerifier
from src.contracts.enums import SATStatus
from src.contracts.errors import PuzzleValidationError
from src.contracts.models import CNFFormula, Clue
from src.controller.controller import AutoSolveController, AutoSolveStatus
from src.game.engine import GameEngine
from src.game.loader import load_puzzle
from src.game.validator import validate_puzzle
from src.verification.semantics import SemanticEvaluator
from tests.fakes import (
    PUZZLE_A, PUZZLE_B, PUZZLE_STUCK, PUZZLE_UNIQUE_STUCK,
    AuxFakeEncoder, BruteForceSolver, FakeEncoder, write_puzzle,
)

CELLS = ["A1", "B1", "C1", "A2", "B2", "C2", "A3", "B3", "C3"]


def validator(encoder=FakeEncoder, solver=None, factory=None):
    return PuzzleValidator(encoder, solver or BruteForceSolver(), factory)


def puzzle_a_without_pin():
    """PUZZLE_A bỏ clue FACT ghim A1: còn đúng 2 nghiệm (khối 2x2 A1,B1,A2,B2 lật cùng lúc)."""
    harmless = Clue("CL_C3", "SAME", {"cells": ["C1", "A3"]})       # vẫn đúng với nghiệm
    return replace(PUZZLE_A, clue_of={**PUZZLE_A.clue_of, "C3": harmless})


# ================================================================ uniqueness
@pytest.mark.parametrize("puzzle", [PUZZLE_A, PUZZLE_B, PUZZLE_UNIQUE_STUCK], ids=lambda p: p.puzzle_id)
def test_unique_puzzles_are_unique(puzzle):
    solver = BruteForceSolver()
    assert validator(solver=solver).check_uniqueness(puzzle.all_clues(), 3) is True
    assert solver.call_count == 2                       # một lần lấy model, một lần sau khi chặn


def test_puzzle_with_two_solutions_is_not_unique():
    clues = puzzle_a_without_pin().all_clues()
    v = validator()
    assert v.check_uniqueness(clues, 3) is False
    models = BruteForceSolver().enumerate_models(v.build_formula(clues, 3))
    assert len(models) == 2                             # đối chứng độc lập bằng brute force


def test_loosely_constrained_puzzle_is_not_unique():
    assert validator().check_uniqueness(PUZZLE_STUCK.all_clues(), 3) is False


def test_clues_with_no_solution_are_not_unique_and_stop_after_one_call():
    solver = BruteForceSolver()
    contradictory = [Clue("X1", "FACT", {"cell": "A1", "status": "CRIMINAL"}),
                     Clue("X2", "FACT", {"cell": "A1", "status": "INNOCENT"})]
    assert validator(solver=solver).check_uniqueness(contradictory, 3) is False
    assert solver.call_count == 1


def test_result_does_not_depend_on_clue_order_and_input_is_not_mutated():
    for puzzle, expected in ((PUZZLE_A, True), (puzzle_a_without_pin(), False)):
        clues = puzzle.all_clues()
        snapshot = copy.deepcopy(clues)
        assert validator().check_uniqueness(clues, 3) is expected
        assert validator().check_uniqueness(list(reversed(clues)), 3) is expected
        assert clues == snapshot


def test_build_formula_matches_semantics_and_has_no_unit_for_hidden_status():
    kb = validator().build_formula(PUZZLE_A.all_clues(), 3)
    assert (kb.num_primary_vars, kb.num_aux_vars, kb.num_vars) == (9, 0, 9)
    assert kb.primary_var_map == {c: i + 1 for i, c in enumerate(CELLS)}
    models = BruteForceSolver().enumerate_models(kb)
    assert len(models) == 1
    for cell, status in PUZZLE_A.solution.items():
        assert models[0][kb.primary_var_map[cell]] == (status.value == "CRIMINAL")


def test_flavor_clues_are_ignored():
    clues = PUZZLE_A.all_clues() + [Clue("FL", "FLAVOR", {"text": "chuyện phiếm"})]
    assert validator().check_uniqueness(clues, 3) is True


# ---------------------------------------- biến phụ: chỉ chặn biến chính
def aux_clues(drop=()):
    """9 clue FACT ghim mọi ô (nghiệm C I I / C I C / I C I) + AT_MOST 2 của hàng 1
    bằng bộ đếm có biến phụ. Hàng 1 chỉ có 1 Criminal < 2 nên biến phụ còn tự do."""
    pattern = dict(zip(CELLS, "CII" "CIC" "ICI"))
    clues = [Clue(f"F_{c}", "FACT", {"cell": c, "status": "CRIMINAL" if s == "C" else "INNOCENT"})
             for c, s in pattern.items() if c not in drop]
    clues.append(Clue("M1", "AT_MOST", {"k": 2, "region": {"type": "ROW", "index": 1}}))
    return clues


@pytest.mark.parametrize("k", [0, 1, 2])
def test_aux_encoder_is_a_correct_at_most_encoding(k):
    """clue(x) <=> tồn tại gán biến phụ a sao cho CNF(x, a)  (contract §10)."""
    clue = Clue("M", "AT_MOST", {"k": k, "region": {"type": "ROW", "index": 1}})
    kb = validator(AuxFakeEncoder).build_formula([clue], 3)
    assert kb.num_aux_vars > 0 or k == 0
    solver = BruteForceSolver()
    for values in product((False, True), repeat=3):
        assumptions = [v if val else -v for v, val in zip((1, 2, 3), values)]
        sat = solver.solve(kb, assumptions).status == SATStatus.SAT
        assert sat == (sum(values) <= k)


def test_aux_encoding_leaves_auxiliary_variables_free_for_a_unique_solution():
    kb = validator(AuxFakeEncoder).build_formula(aux_clues(), 3)
    assert kb.num_aux_vars == 4 and kb.num_vars == 13
    models = BruteForceSolver().enumerate_models(kb)
    primary_part = {tuple(m[v] for v in range(1, 10)) for m in models}
    assert len(primary_part) == 1          # đúng một nghiệm trên biến chính ...
    assert len(models) > 1                 # ... nhưng nhiều model vì biến phụ tự do


def naive_check_blocking_all_variables(v: PuzzleValidator, solver, clues, size) -> bool:
    """Cách làm SAI: blocking clause trên mọi biến, kể cả biến phụ."""
    kb = v.build_formula(clues, size)
    first = solver.solve(kb)
    block = [-i if first.assignment[i] else i for i in range(1, kb.num_vars + 1)]
    blocked = CNFFormula(kb.clauses + [block], kb.primary_var_map,
                         kb.num_primary_vars, kb.num_aux_vars, kb.num_vars)
    return solver.solve(blocked).status == SATStatus.UNSAT


def test_blocking_auxiliary_variables_gives_a_wrong_answer_but_validator_is_right():
    clues = aux_clues()
    v = validator(AuxFakeEncoder)
    # Puzzle này có duy nhất một nghiệm.
    assert v.check_uniqueness(clues, 3) is True
    # Chặn cả biến phụ thì tìm được model chỉ khác ở biến phụ => kết luận sai.
    assert naive_check_blocking_all_variables(v, BruteForceSolver(), clues, 3) is False


def test_validator_blocks_only_primary_variables():
    class Recording(BruteForceSolver):
        def __init__(self):
            super().__init__()
            self.formulas = []

        def solve(self, formula, assumptions=None):
            self.formulas.append(copy.deepcopy(formula))
            return super().solve(formula, assumptions)

    solver = Recording()
    validator(AuxFakeEncoder, solver).check_uniqueness(aux_clues(), 3)
    first, second = solver.formulas
    assert first.num_vars == 13 and first.num_primary_vars == 9
    blocking = second.clauses[-1]
    assert len(blocking) == 9 and all(abs(lit) <= 9 for lit in blocking)
    assert second.clauses[:-1] == first.clauses         # KB gốc không bị sửa
    model = BruteForceSolver().solve(first).assignment
    assert blocking == [-i if model[i] else i for i in range(1, 10)]


def test_aux_encoding_with_two_primary_solutions_is_not_unique():
    clues = aux_clues(drop={"A3"})                      # A3 tự do => 2 nghiệm
    v = validator(AuxFakeEncoder)
    assert v.check_uniqueness(clues, 3) is False
    kb = v.build_formula(clues, 3)
    primary_part = {tuple(m[i] for i in range(1, 10)) for m in BruteForceSolver().enumerate_models(kb)}
    assert len(primary_part) == 2


# ============================================================ delegation
def test_logic_agent_check_uniqueness_delegates_and_traces_the_queries():
    solver = BruteForceSolver()
    agent = LogicAgent(FakeEncoder, solver)
    assert agent.check_uniqueness(PUZZLE_A.all_clues(), 3) is True
    assert agent.check_uniqueness(puzzle_a_without_pin().all_clues(), 3) is False
    assert agent.total_sat_calls == solver.call_count == 4
    assert len(agent.take_trace()) == 4


# ================================================ sequentially solvable
def auto_solver_factory(tmp_path, mode="step"):
    def make(full_puzzle):
        verifier = EntailmentVerdictVerifier(FakeEncoder, BruteForceSolver())
        engine = GameEngine(verifier)
        engine.load(write_puzzle(full_puzzle, tmp_path / f"{full_puzzle.puzzle_id}.json"))
        agent = LogicAgent(FakeEncoder, BruteForceSolver())
        return AutoSolveController(engine, agent, mode, verifier=verifier)
    return make


@pytest.mark.parametrize("puzzle", [PUZZLE_A, PUZZLE_B], ids=lambda p: p.puzzle_id)
@pytest.mark.parametrize("mode", ["step", "wave"])
def test_solvable_puzzles_are_sequentially_solvable(tmp_path, puzzle, mode):
    v = validator(factory=auto_solver_factory(tmp_path, mode))
    ok, result = v.check_sequentially_solvable(puzzle)
    assert ok is True
    assert result.status == AutoSolveStatus.SOLVED
    assert len(result.steps) == 9 - len(puzzle.initial_revealed)


def test_unique_but_stuck_puzzle_is_unique_yet_not_sequentially_solvable(tmp_path):
    puzzle = PUZZLE_UNIQUE_STUCK
    v = validator(factory=auto_solver_factory(tmp_path))
    assert v.check_uniqueness(puzzle.all_clues(), 3) is True
    ok, result = v.check_sequentially_solvable(puzzle)
    assert ok is False
    assert result.status == AutoSolveStatus.STUCK       # không phải SOLVED
    assert [s.cell_id for s in result.steps] == ["B1"]  # tiến 1 bước rồi kẹt
    assert sum(c.revealed for c in result.final_state.characters) == 2


def test_two_solution_puzzle_can_still_be_sequentially_solvable(tmp_path):
    """Hai thuộc tính độc lập: ở đây nghiệm không duy nhất theo bộ clue, nhưng vì
    ô lật sẵn A1 cố định ngay từ đầu nên chơi tuần tự vẫn giải được."""
    puzzle = puzzle_a_without_pin()
    v = validator(factory=auto_solver_factory(tmp_path))
    assert v.check_uniqueness(puzzle.all_clues(), 3) is False
    assert v.check_sequentially_solvable(puzzle)[0] is True


def test_sequential_check_requires_an_auto_solver_factory():
    with pytest.raises(RuntimeError):
        validator().check_sequentially_solvable(PUZZLE_A)


def test_validator_never_reads_puzzle_data_itself():
    class Opaque:
        """Không có thuộc tính nào: validator mà đụng vào sẽ lỗi."""

    seen = []

    class Result:
        status = "STUCK"
        steps = []

    class Runner:
        def run(self):
            return Result()

    def factory(full_puzzle):
        seen.append(full_puzzle)
        return Runner()

    probe = Opaque()
    ok, result = validator(factory=factory).check_sequentially_solvable(probe)
    assert (ok, seen) == (False, [probe]) and result.status == "STUCK"


# ======================= tích hợp với validate_puzzle của TV2 (agent thật)
def run_validate_puzzle(tmp_path, full):
    path = write_puzzle(full, tmp_path / "p.json")
    puzzle = load_puzzle(path)
    verifier = EntailmentVerdictVerifier(FakeEncoder, BruteForceSolver())
    engine = GameEngine(verifier)
    engine.load(path)
    agent = LogicAgent(FakeEncoder, BruteForceSolver())
    validate_puzzle(puzzle, SemanticEvaluator(), agent, engine)


@pytest.mark.parametrize("puzzle", [PUZZLE_A, PUZZLE_B], ids=lambda p: p.puzzle_id)
def test_validate_puzzle_accepts_good_puzzles(tmp_path, puzzle):
    run_validate_puzzle(tmp_path, puzzle)               # không ném lỗi


def test_validate_puzzle_rejects_non_unique_puzzle(tmp_path):
    with pytest.raises(PuzzleValidationError, match="exactly one solution"):
        run_validate_puzzle(tmp_path, puzzle_a_without_pin())


def test_validate_puzzle_rejects_unique_but_stuck_puzzle(tmp_path):
    with pytest.raises(PuzzleValidationError, match="stuck"):
        run_validate_puzzle(tmp_path, PUZZLE_UNIQUE_STUCK)
