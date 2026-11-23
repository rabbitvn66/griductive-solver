"""TV5 acceptance tests against the team's real composition root."""
from copy import deepcopy
from pathlib import Path
from dataclasses import asdict
from src.contracts.enums import Status, VerdictOutcome
from src.main import make_session, load_default_solver
from src.logic.kb_builder import CNFEncoder
from src.sat.dpll import DPLLSolver

FIXTURE = Path(__file__).parent / "fixtures/demo_3x3.json"


def test_public_gameplay_reveals_only_proved_cards_and_restart_restores():
    engine, agent, verifier = make_session(load_default_solver)
    initial = engine.load(str(FIXTURE))
    original = deepcopy(initial)
    assert all(c.status == Status.UNKNOWN and c.clue is None for c in initial.characters if not c.revealed)
    assert set(asdict(initial)) == {"puzzle_id","size","characters","revealed_clues","proved_verdicts","step"}
    classifications = agent.classify_all(initial)
    unknown = next(cell for cell,status in classifications.items() if status == Status.UNKNOWN)
    rejected = engine.submit_verdict(unknown, Status.CRIMINAL)
    assert rejected.outcome == VerdictOutcome.NOT_PROVABLE
    assert rejected.revealed_clue is None
    assert engine.get_public_state() == initial
    forced = agent.next_forced_verdict(initial)
    assert forced is not None
    cell, verdict = forced
    opposite = Status.INNOCENT if verdict == Status.CRIMINAL else Status.CRIMINAL
    assert engine.submit_verdict(cell, opposite).outcome == VerdictOutcome.CONTRADICTED
    assert engine.get_public_state() == initial
    formula = CNFEncoder(initial.size).build_kb(initial)
    v = formula.primary_var_map[cell]
    assert DPLLSolver().solve(formula, [-v if verdict == Status.CRIMINAL else v]).status == "UNSAT"
    accepted = engine.submit_verdict(cell, verdict)
    assert accepted.outcome == VerdictOutcome.ACCEPTED
    assert sum(c.revealed for c in accepted.public_state.characters) == sum(c.revealed for c in initial.characters)+1
    assert set(c.clue_id for c in accepted.public_state.revealed_clues)-set(c.clue_id for c in initial.revealed_clues) == {accepted.revealed_clue.clue_id}
    assert initial == original
    assert engine.restart() == initial


def test_terminal_solver_supports_legacy_windows_output_encoding():
    import os
    import subprocess
    import sys

    result = subprocess.run(
        [sys.executable, "-m", "src.main", str(FIXTURE)],
        env={**os.environ, "PYTHONIOENCODING": "cp1252"},
        capture_output=True,
        timeout=20,
    )
    assert result.returncode == 0, result.stderr.decode("utf-8", errors="replace")
    assert "SOLVED" in result.stdout.decode("utf-8")



def test_engine_clues_and_nested_params_are_defensive_copies():
    engine, agent, _ = make_session(load_default_solver)
    first = engine.load(str(FIXTURE))
    expected = deepcopy(first)
    first.revealed_clues[0].params["review_probe"] = {"nested": [1]}
    next(c for c in first.characters if c.revealed).clue.params.clear()
    assert engine.get_public_state() == expected
    assert engine.restart() == expected
    cell, verdict = agent.next_forced_verdict(engine.get_public_state())
    accepted = engine.submit_verdict(cell, verdict)
    after = engine.get_public_state()
    accepted.revealed_clue.params.clear()
    accepted.public_state.revealed_clues[-1].params.clear()
    assert engine.get_public_state() == after
    assert engine.restart() == expected


def test_false_hidden_label_rejected_on_load_without_changing_current_game(tmp_path):
    import json
    import pytest
    from src.contracts.errors import PuzzleValidationError
    engine, _, _ = make_session(load_default_solver)
    before = engine.load(str(FIXTURE))
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    hidden = next(c for c in data["characters"] if c["cell_id"] not in data["initial_revealed"])
    hidden["status"] = "INNOCENT" if hidden["status"] == "CRIMINAL" else "CRIMINAL"
    path = tmp_path / "false.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(PuzzleValidationError):
        engine.load(str(path))
    assert engine.get_public_state() == before


def test_flavor_does_not_break_offline_truth_validation():
    from src.game.loader import load_puzzle
    from src.game.validator import validate_clue_truth
    from src.verification.semantics import SemanticEvaluator
    path = FIXTURE.parents[1].parent / "data/puzzles/puzzle_01.json"
    puzzle = load_puzzle(str(path))
    assert any(c.type == "FLAVOR" for c in puzzle["clues_by_id"].values())
    validate_clue_truth(puzzle, SemanticEvaluator())
