"""Tests Controller Auto Solve + Engine ghép verifier - owner: TV4.

Engine là GameEngine thật của TV1 (qua loader thật, đọc file JSON do fakes ghi ra),
verifier và Agent là của TV4, solver/encoder là fake. Không dùng DPLL thật.
"""
import ast
import dataclasses
import json
import pathlib
from dataclasses import replace

import pytest

from src.agent.deduction import LogicAgent
from src.agent.verifier import EntailmentVerdictVerifier
from src.contracts.enums import SATStatus, Status, VerdictOutcome
from src.contracts.errors import InvalidActionError, PuzzleValidationError
from src.contracts.models import Clue, SATResult, SolverStats, VerdictResult
from src.controller.controller import AutoSolveController, AutoSolveStatus
from src.game.engine import GameEngine
from tests.fakes import (
    ORDER_A, ORDER_B, PUZZLE_A, PUZZLE_B, PUZZLE_STUCK,
    BruteForceSolver, FakeEncoder, make_public_state, write_puzzle,
)

CELLS = ["A1", "B1", "C1", "A2", "B2", "C2", "A3", "B3", "C3"]


class CountingSolver(BruteForceSolver):
    """Mỗi lần gọi báo stats khác 0 để kiểm tra phép cộng metrics."""

    def solve(self, formula, assumptions=None):
        r = super().solve(formula, assumptions)
        return SATResult(
            r.status, r.assignment,
            SolverStats(decisions=2, propagations=3, backtracks=1, runtime_ms=0.5),
        )


def build(tmp_path, puzzle, mode="step", solver_cls=BruteForceSolver):
    """Engine thật + verifier TV4 gắn vào Engine + Agent + Controller."""
    verifier_solver, agent_solver = solver_cls(), solver_cls()
    verifier = EntailmentVerdictVerifier(FakeEncoder, verifier_solver)
    engine = GameEngine(verifier)
    engine.load(write_puzzle(puzzle, tmp_path / f"{puzzle.puzzle_id}.json"))
    agent = LogicAgent(FakeEncoder, agent_solver)
    controller = AutoSolveController(engine, agent, mode=mode, verifier=verifier)
    return engine, controller, agent_solver, verifier_solver


def build_corrupted(tmp_path, puzzle, **kwargs):
    """Deliberately bypass load validation to exercise runtime fault defenses."""
    from unittest.mock import patch
    with patch("src.game.engine.validate_clue_truth"):
        return build(tmp_path, puzzle, **kwargs)


def contradictory_clue_puzzle():
    """A1 (lật sẵn, CRIMINAL) kèm clue nói A1 INNOCENT: KB công khai UNSAT."""
    bad = Clue("CL_A1", "FACT", {"cell": "A1", "status": "INNOCENT"})
    return replace(PUZZLE_A, puzzle_id="bad_kb", clue_of={**PUZZLE_A.clue_of, "A1": bad})


def clue_contradicts_hidden_puzzle():
    """Clue chứng minh B1 INNOCENT nhưng đáp án ẩn nói B1 CRIMINAL."""
    sol = {**PUZZLE_A.solution, "B1": Status.CRIMINAL}
    return replace(PUZZLE_A, puzzle_id="bad_hidden", solution=sol)


# ============================================================ verifier
@pytest.mark.parametrize("cell,verdict,expected", [
    ("B1", Status.INNOCENT, VerdictOutcome.ACCEPTED),
    ("B1", Status.CRIMINAL, VerdictOutcome.CONTRADICTED),
    ("A2", Status.CRIMINAL, VerdictOutcome.NOT_PROVABLE),
    ("A2", Status.INNOCENT, VerdictOutcome.NOT_PROVABLE),
])
def test_verifier_outcomes(cell, verdict, expected):
    v = EntailmentVerdictVerifier(FakeEncoder, BruteForceSolver())
    assert v.check(make_public_state(PUZZLE_A), cell, verdict) == expected


def test_verifier_reports_inconsistent_kb_as_outcome_not_exception():
    v = EntailmentVerdictVerifier(FakeEncoder, BruteForceSolver())
    state = make_public_state(contradictory_clue_puzzle())
    assert v.check(state, "B1", Status.INNOCENT) == VerdictOutcome.INCONSISTENT
    assert v.total_sat_calls == 1                    # trace không mất khi KB UNSAT


def test_verifier_rejects_unknown_verdict_and_counts_calls():
    solver = BruteForceSolver()
    v = EntailmentVerdictVerifier(FakeEncoder, solver)
    with pytest.raises(ValueError):
        v.check(make_public_state(PUZZLE_A), "B1", Status.UNKNOWN)
    v.check(make_public_state(PUZZLE_A), "B1", Status.INNOCENT)
    assert v.total_sat_calls == solver.call_count
    assert len(v.take_trace()) == solver.call_count and v.take_trace() == []


# ============================================= Engine thật + verifier TV4
def test_rejected_verdicts_do_not_change_public_state(tmp_path):
    engine, *_ = build(tmp_path, PUZZLE_A)
    before = engine.get_public_state()
    for cell, verdict, outcome in [
        ("A2", Status.CRIMINAL, VerdictOutcome.NOT_PROVABLE),
        ("A2", Status.INNOCENT, VerdictOutcome.NOT_PROVABLE),
        ("B1", Status.CRIMINAL, VerdictOutcome.CONTRADICTED),
    ]:
        result = engine.submit_verdict(cell, verdict)
        assert result.outcome == outcome
        assert result.revealed_clue is None
        assert result.public_state == before
        assert engine.get_public_state() == before
    assert before.step == 0


def test_accepted_verdict_reveals_only_that_cells_clue(tmp_path):
    engine, *_ = build(tmp_path, PUZZLE_A)
    result = engine.submit_verdict("B1", Status.INNOCENT)
    assert result.outcome == VerdictOutcome.ACCEPTED
    assert result.revealed_clue.clue_id == "CL_B1"
    state = result.public_state
    assert [c.clue_id for c in state.revealed_clues] == ["CL_A1", "CL_B1"]
    assert state.proved_verdicts == {"B1": Status.INNOCENT} and state.step == 1
    for ch in state.characters:
        if ch.cell_id in ("A1", "B1"):
            assert ch.revealed
        else:
            assert not ch.revealed and ch.status == Status.UNKNOWN and ch.clue is None


def test_verdict_proved_but_contradicting_hidden_solution_is_a_hard_error(tmp_path):
    engine, *_ = build_corrupted(tmp_path, clue_contradicts_hidden_puzzle())
    before = engine.get_public_state()
    with pytest.raises(PuzzleValidationError):
        engine.submit_verdict("B1", Status.INNOCENT)
    assert engine.get_public_state() == before       # không âm thầm chấp nhận


def test_invalid_actions_raise_and_leave_state_unchanged(tmp_path):
    engine, *_ = build(tmp_path, PUZZLE_A)
    before = engine.get_public_state()
    for cell, verdict in [("A1", Status.CRIMINAL), ("Z9", Status.CRIMINAL),
                          ("B1", Status.UNKNOWN), ("B1", "MAYBE")]:
        with pytest.raises(InvalidActionError):
            engine.submit_verdict(cell, verdict)
    assert engine.get_public_state() == before


def test_engine_reports_inconsistent_public_state_as_outcome(tmp_path):
    engine, *_ = build_corrupted(tmp_path, contradictory_clue_puzzle())
    before = engine.get_public_state()
    result = engine.submit_verdict("B1", Status.INNOCENT)
    assert result.outcome == VerdictOutcome.INCONSISTENT
    assert engine.get_public_state() == before


def test_restart_restores_exact_initial_state(tmp_path):
    engine, *_ = build(tmp_path, PUZZLE_A)
    initial = engine.get_public_state()
    for cell, verdict in ORDER_A[:3]:
        assert engine.submit_verdict(cell, verdict).outcome == VerdictOutcome.ACCEPTED
    assert engine.get_public_state() != initial
    assert engine.restart() == initial == engine.get_public_state()


def test_verdict_result_exposes_no_hidden_solution(tmp_path):
    engine, *_ = build(tmp_path, PUZZLE_A)
    result = engine.submit_verdict("B1", Status.INNOCENT)
    assert {f.name for f in dataclasses.fields(VerdictResult)} == {
        "outcome", "public_state", "revealed_clue"}
    hidden_revealed = [c for c in result.public_state.characters if not c.revealed]
    assert hidden_revealed and all(
        c.status == Status.UNKNOWN and c.clue is None for c in hidden_revealed)


def test_engine_does_not_import_agent_or_controller():
    game_dir = pathlib.Path(__file__).resolve().parents[1] / "src" / "game"
    for path in game_dir.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""] + [a.name for a in node.names]
            assert not any(n.startswith(("src.agent", "src.controller")) for n in names), path.name


# ============================================================= controller
class OnlyProtocol:
    """Chỉ lộ đúng hai method của Protocol: chứng minh Controller không cần gì hơn."""

    def __init__(self, engine):
        self._engine = engine

    def get_public_state(self):
        return self._engine.get_public_state()

    def submit_verdict(self, cell_id, verdict):
        return self._engine.submit_verdict(cell_id, verdict)


def solved_cells(state):
    return {c.cell_id for c in state.characters if c.revealed}


@pytest.mark.parametrize("puzzle,order", [(PUZZLE_A, ORDER_A), (PUZZLE_B, ORDER_B)], ids="AB")
def test_step_mode_solves_whole_fake_puzzle_in_documented_order(tmp_path, puzzle, order):
    engine, controller, *_ = build(tmp_path, puzzle)
    result = controller.run()
    assert result.status == AutoSolveStatus.SOLVED and result.error is None
    assert [(s.cell_id, s.verdict) for s in result.steps] == order
    assert solved_cells(engine.get_public_state()) == set(CELLS)
    assert result.final_state.proved_verdicts == dict(order)
    for i, step in enumerate(result.steps):
        assert step.step == i + 1
        assert step.newly_revealed_clue_id == f"CL_{step.cell_id}"
        expected_active = [f"CL_{c}" for c in puzzle.initial_revealed] + [
            f"CL_{c}" for c, _ in order[:i]]
        assert step.active_clue_ids == expected_active
        assert step.queries and step.queries[0].assumptions == []   # kiểm tra nhất quán đi đầu
    assert result.final_queries == []                # SOLVED: không còn lượt tìm kiếm thừa


def test_controller_works_through_the_two_method_protocol_only(tmp_path):
    engine, _, *_ = build(tmp_path, PUZZLE_A)
    controller = AutoSolveController(OnlyProtocol(engine), LogicAgent(FakeEncoder, BruteForceSolver()))
    assert controller.run().status == AutoSolveStatus.SOLVED


def test_wave_mode_submits_every_forced_verdict_of_one_kb_together(tmp_path):
    engine, controller, *_ = build(tmp_path, PUZZLE_B, mode="wave")
    result = controller.run()
    assert result.status == AutoSolveStatus.SOLVED
    cells_by_wave = [[result.steps[n - 1].cell_id for n in w.step_numbers] for w in result.waves]
    assert cells_by_wave == [["B1", "C1", "B3"], ["A2", "C2", "A3"], ["B2"]]   # row-major trong wave
    assert result.metrics.waves == 3 and result.metrics.steps == 7
    for step in result.steps:                        # mọi verdict khớp đáp án (chấm test)
        assert step.verdict == PUZZLE_B.solution[step.cell_id]
        assert step.queries == []                    # query của wave nằm ở WaveRecord
    assert all(w.queries for w in result.waves)
    assert solved_cells(engine.get_public_state()) == set(CELLS)


def test_step_and_wave_modes_reach_the_same_solution(tmp_path):
    results = {}
    for mode in ("step", "wave"):
        (tmp_path / mode).mkdir()
        _, controller, *_ = build(tmp_path / mode, PUZZLE_B, mode=mode)
        results[mode] = controller.run()
    step, wave = results["step"], results["wave"]
    assert step.final_state.proved_verdicts == wave.final_state.proved_verdicts
    assert ({c.cell_id: c.status for c in step.final_state.characters}
            == {c.cell_id: c.status for c in wave.final_state.characters})
    assert wave.metrics.waves < step.metrics.waves == step.metrics.steps


@pytest.mark.parametrize("mode", ["step", "wave"])
def test_stuck_puzzle_returns_stuck_not_solved(tmp_path, mode):
    engine, controller, *_ = build(tmp_path, PUZZLE_STUCK, mode=mode)
    result = controller.run()
    assert result.status == AutoSolveStatus.STUCK and result.status != AutoSolveStatus.SOLVED
    assert [s.cell_id for s in result.steps] == ["B1"]            # tiến được 1 bước rồi kẹt
    assert len(solved_cells(result.final_state)) == 2             # A1 + B1, còn 7 ô
    assert solved_cells(engine.get_public_state()) == solved_cells(result.final_state)
    assert result.final_queries                                   # lượt cuối không tìm ra gì
    assert result.error is None


@pytest.mark.parametrize("mode", ["step", "wave"])
def test_inconsistent_kb_returns_inconsistent_and_touches_nothing(tmp_path, mode):
    engine, controller, *_ = build_corrupted(tmp_path, contradictory_clue_puzzle(), mode=mode)
    before = engine.get_public_state()
    result = controller.run()
    assert result.status == AutoSolveStatus.INCONSISTENT
    assert result.steps == [] and result.error.startswith("InconsistentKBError")
    assert engine.get_public_state() == before
    assert result.metrics.agent.sat_calls == 1                    # chỉ kiểm tra nhất quán


class ScriptedEngine(OnlyProtocol):
    def __init__(self, engine, submit):
        super().__init__(engine)
        self._submit = submit

    def submit_verdict(self, cell_id, verdict):
        return self._submit(self._engine, cell_id, verdict)


@pytest.mark.parametrize("outcome", [VerdictOutcome.NOT_PROVABLE, VerdictOutcome.CONTRADICTED])
def test_engine_rejecting_a_forced_verdict_is_error_not_stuck(tmp_path, outcome):
    engine, *_ = build(tmp_path, PUZZLE_A)
    fake = ScriptedEngine(engine, lambda e, c, v: VerdictResult(outcome, e.get_public_state(), None))
    result = AutoSolveController(fake, LogicAgent(FakeEncoder, BruteForceSolver())).run()
    assert result.status == AutoSolveStatus.ERROR and outcome.value in result.error
    assert result.steps == []


def test_engine_reporting_inconsistent_outcome_gives_inconsistent(tmp_path):
    engine, *_ = build(tmp_path, PUZZLE_A)
    fake = ScriptedEngine(engine, lambda e, c, v: VerdictResult(
        VerdictOutcome.INCONSISTENT, e.get_public_state(), None))
    result = AutoSolveController(fake, LogicAgent(FakeEncoder, BruteForceSolver())).run()
    assert result.status == AutoSolveStatus.INCONSISTENT and result.steps == []


def test_programming_or_data_error_in_engine_is_reported_as_error(tmp_path):
    def boom(engine, cell, verdict):
        raise PuzzleValidationError("boom")

    engine, *_ = build(tmp_path, PUZZLE_A)
    result = AutoSolveController(
        ScriptedEngine(engine, boom), LogicAgent(FakeEncoder, BruteForceSolver())).run()
    assert result.status == AutoSolveStatus.ERROR
    assert "PuzzleValidationError" in result.error and "boom" in result.error


def test_hidden_solution_contradiction_surfaces_as_error(tmp_path):
    engine, controller, *_ = build_corrupted(tmp_path, clue_contradicts_hidden_puzzle())
    before = engine.get_public_state()
    result = controller.run()
    assert result.status == AutoSolveStatus.ERROR and "PuzzleValidationError" in result.error
    assert engine.get_public_state() == before


def test_engine_that_never_progresses_is_stopped_by_step_limit(tmp_path):
    engine, *_ = build(tmp_path, PUZZLE_A)
    fake = ScriptedEngine(engine, lambda e, c, v: VerdictResult(
        VerdictOutcome.ACCEPTED, e.get_public_state(), None))
    result = AutoSolveController(fake, LogicAgent(FakeEncoder, BruteForceSolver())).run()
    assert result.status == AutoSolveStatus.ERROR and "Vượt" in result.error
    assert len(result.steps) == 9


def test_invalid_mode_is_rejected(tmp_path):
    engine, *_ = build(tmp_path, PUZZLE_A)
    with pytest.raises(ValueError):
        AutoSolveController(engine, LogicAgent(FakeEncoder, BruteForceSolver()), mode="burst")


# ------------------------------------------------------------------ metrics
@pytest.mark.parametrize("mode", ["step", "wave"])
def test_metrics_add_up_against_the_solvers_real_call_counts(tmp_path, mode):
    engine, controller, agent_solver, verifier_solver = build(
        tmp_path, PUZZLE_B, mode=mode, solver_cls=CountingSolver)
    result = controller.run()
    m = result.metrics
    assert m.agent.sat_calls == agent_solver.call_count > 0
    assert m.verifier.sat_calls == verifier_solver.call_count > 0
    for totals, calls in ((m.agent, agent_solver.call_count),
                          (m.verifier, verifier_solver.call_count)):
        assert totals.decisions == 2 * calls
        assert totals.propagations == 3 * calls
        assert totals.backtracks == 1 * calls
        assert totals.solver_ms == pytest.approx(0.5 * calls)
    in_trace = (sum(len(s.queries) for s in result.steps)
                + sum(len(w.queries) for w in result.waves) + len(result.final_queries))
    assert in_trace == m.agent.sat_calls             # mỗi query được ghi đúng một lần
    assert m.steps == len(result.steps) and m.waves == len(result.waves)
    assert m.runtime_ms >= 0


def test_metrics_cover_only_the_current_run(tmp_path):
    engine, controller, agent_solver, _ = build(tmp_path, PUZZLE_A)
    controller._agent.classify_all(engine.get_public_state())    # query trước run()
    calls_before_run = agent_solver.call_count
    assert calls_before_run > 0
    result = controller.run()
    assert result.metrics.agent.sat_calls == agent_solver.call_count - calls_before_run


# --------------------------------------------------------------------- JSON
def test_trace_json_roundtrip_and_content(tmp_path):
    engine, controller, *_ = build(tmp_path, PUZZLE_A)
    result = controller.run()
    data = json.loads(result.to_json())
    assert data == result.to_dict()
    assert data["status"] == "SOLVED" and data["mode"] == "step"
    assert data["puzzle_id"] == "tiny_a" and data["solved_cells"] == data["total_cells"] == 9
    assert [s["cell_id"] for s in data["steps"]] == [c for c, _ in ORDER_A]
    assert data["steps"][0]["verdict"] == "INNOCENT"
    assert data["steps"][0]["newly_revealed_clue_id"] == "CL_B1"
    queries = [q for s in data["steps"] for q in s["queries"]]
    assert queries and all(q["result"] in ("SAT", "UNSAT") for q in queries)
    assert set(data["metrics"]) == {"agent", "verifier", "steps", "waves", "runtime_ms"}
    assert set(data["metrics"]["agent"]) == {
        "sat_calls", "decisions", "propagations", "backtracks", "solver_ms"}


def test_write_json_creates_file_with_same_content(tmp_path):
    engine, controller, *_ = build(tmp_path, PUZZLE_B, mode="wave")
    result = controller.run()
    out = tmp_path / "traces" / "b.json"
    result.write_json(out)
    assert json.loads(out.read_text(encoding="utf-8")) == result.to_dict()
    assert json.loads(out.read_text(encoding="utf-8"))["waves"][0]["step_numbers"] == [1, 2, 3]
