import json
from types import SimpleNamespace

import pytest

from src.contracts.enums import VerdictOutcome
from src.contracts.errors import PuzzleValidationError, SchemaValidationError
from src.game.loader import load_puzzle
from src.game.validator import validate_puzzle


CELLS = tuple(f"{col}{row}" for row in range(1, 4) for col in "ABC")


@pytest.fixture
def puzzle_data():
    """Build a 3x3 puzzle with a chain of FACT clues."""
    statuses = {
        cell: "CRIMINAL" if i % 2 == 0 else "INNOCENT"
        for i, cell in enumerate(CELLS)
    }
    characters = []
    clues = []

    for i, cell in enumerate(CELLS):
        # Each card's clue identifies the next cell's status.
        # The final card points back to A1.
        target = CELLS[(i + 1) % len(CELLS)]
        clue_id = f"CL_{cell}"

        characters.append({
            "cell_id": cell,
            "name": f"Person {i + 1:02d}",
            "profession": "Student",
            "status": statuses[cell],
            "clue_id": clue_id,
        })
        clues.append({
            "clue_id": clue_id,
            "type": "FACT",
            "cell": target,
            "status": statuses[target],
        })

    return {
        "puzzle_id": "chain_3x3",
        "size": 3,
        "characters": characters,
        "clues": clues,
        "initial_revealed": ["A1"],
    }


def load_test_puzzle(tmp_path, data):
    """Write a real JSON file and load it through the production loader."""
    path = tmp_path / "puzzle.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return load_puzzle(str(path))


class FactEvaluatorStub:
    """Evaluate only the FACT clues used by these tests."""

    def evaluate(self, clue, assignment, size):
        assert clue.type == "FACT"
        expected = clue.params["status"] == "CRIMINAL"
        return assignment[clue.params["cell"]] == expected


class AgentStub:
    def __init__(self, unique=True):
        self.unique = unique

    def check_uniqueness(self, full_clues, size):
        # Verify what the validator passes in; do not run a SAT solver.
        assert size == 3
        assert len(full_clues) == len(CELLS)
        assert {clue.clue_id for clue in full_clues} == {
            f"CL_{cell}" for cell in CELLS
        }
        return self.unique

    def next_forced_verdict(self, state):
        # Read only the clues present in the public state.
        for clue in state.revealed_clues:
            target = clue.params["cell"]
            if target not in state.revealed_cells:
                return target, clue.params["status"]

        return None


class EngineStub:
    def __init__(self, puzzle):
        self.puzzle_id = puzzle["puzzle_id"]
        self.characters = {
            character["cell_id"]: character
            for character in puzzle["characters"]
        }
        self.revealed = set(puzzle["initial_revealed"])
        self.submitted = []

    def is_solved(self):
        return len(self.revealed) == len(self.characters)

    def get_public_state(self):
        # Unrevealed clues and hidden statuses are not exposed to the agent.
        return SimpleNamespace(
            puzzle_id=self.puzzle_id,
            revealed_cells=frozenset(self.revealed),
            revealed_clues=tuple(
                self.characters[cell]["clue"]
                for cell in CELLS
                if cell in self.revealed
            ),
        )

    def submit_verdict(self, cell_id, status):
        assert cell_id not in self.revealed
        assert status == self.characters[cell_id]["status"]

        self.submitted.append(cell_id)
        self.revealed.add(cell_id)
        return SimpleNamespace(outcome=VerdictOutcome.ACCEPTED)


def test_loader_and_validator_accept_valid_puzzle(tmp_path, puzzle_data):
    puzzle = load_test_puzzle(tmp_path, puzzle_data)

    assert puzzle["initial_revealed"] == ("A1",)
    assert puzzle["characters"][0]["clue"] is puzzle["clues_by_id"]["CL_A1"]

    engine = EngineStub(puzzle)
    validate_puzzle(puzzle, FactEvaluatorStub(), AgentStub(), engine)

    assert engine.is_solved()
    assert engine.submitted == list(CELLS[1:])


def test_loader_rejects_unknown_clue_id(tmp_path, puzzle_data):
    puzzle_data["characters"][0]["clue_id"] = "CL_MISSING"

    with pytest.raises(SchemaValidationError, match="unknown clue_id"):
        load_test_puzzle(tmp_path, puzzle_data)


def test_validator_rejects_false_hidden_clue(tmp_path, puzzle_data):
    # CL_C3 is initially hidden and points to A1, which is CRIMINAL.
    # The edited clue is valid JSON but false under the stored solution.
    puzzle_data["clues"][-1]["status"] = "INNOCENT"
    puzzle = load_test_puzzle(tmp_path, puzzle_data)
    engine = EngineStub(puzzle)

    with pytest.raises(PuzzleValidationError, match="CL_C3"):
        validate_puzzle(puzzle, FactEvaluatorStub(), AgentStub(), engine)

    assert engine.submitted == []


def test_validator_rejects_failed_uniqueness_check(tmp_path, puzzle_data):
    puzzle = load_test_puzzle(tmp_path, puzzle_data)
    engine = EngineStub(puzzle)

    # Simulate a failed uniqueness check without running the real solver.
    with pytest.raises(PuzzleValidationError, match="exactly one solution"):
        validate_puzzle(
            puzzle, FactEvaluatorStub(), AgentStub(unique=False), engine
        )

    assert engine.submitted == []


def test_validator_rejects_stuck_puzzle(tmp_path, puzzle_data):
    # Swap the targets of CL_A1 and CL_C3. The full clue set still fixes
    # every cell, but the only public clue now points to A1 itself.
    puzzle_data["clues"][0].update(cell="A1", status="CRIMINAL")
    puzzle_data["clues"][-1].update(cell="B1", status="INNOCENT")

    puzzle = load_test_puzzle(tmp_path, puzzle_data)
    engine = EngineStub(puzzle)

    with pytest.raises(PuzzleValidationError, match="is stuck"):
        validate_puzzle(puzzle, FactEvaluatorStub(), AgentStub(), engine)

    assert engine.submitted == []