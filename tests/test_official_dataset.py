"""Acceptance checks for the published dataset and load boundary."""
from collections import Counter
from pathlib import Path

import pytest

from src.contracts.errors import PuzzleValidationError
from src.game.loader import load_puzzle
from src.main import load_default_solver, make_session, run

ROOT = Path(__file__).resolve().parents[1]


def test_official_dataset_sizes_ids_and_clue_coverage():
    paths = sorted((ROOT / "data/puzzles").glob("*.json"))
    puzzles = [load_puzzle(str(p)) for p in paths]
    assert len(paths) == 6
    assert Counter(p["size"] for p in puzzles) == {3: 2, 4: 2, 5: 2}
    kinds = {"FACT", "EXACTLY", "AT_LEAST", "AT_MOST", "SAME",
             "DIFFERENT", "PARITY", "COUNT_COMPARE", "FLAVOR"}
    for path, puzzle in zip(paths, puzzles):
        assert puzzle["puzzle_id"] == path.stem
        assert sum(c.type == "FLAVOR" for c in puzzle["clues_by_id"].values()) <= 1
        assert sum(c.type == "FACT" for c in puzzle["clues_by_id"].values()) <= 1
    assert any(p["size"] == 5 and {c.type for c in p["clues_by_id"].values()} == kinds
               for p in puzzles)


def test_engine_rejects_nonunique_load_atomically_without_gameplay_queries():
    engine, agent, verifier = make_session(load_default_solver)
    before = engine.load(str(ROOT / "data/puzzles/puzzle_01.json"))
    with pytest.raises(PuzzleValidationError, match="exactly one solution"):
        engine.load(str(ROOT / "tests/fixtures/puzzle_08_notunique.json"))
    assert engine.get_public_state() == before
    assert agent.take_trace() == []
    assert verifier.take_trace() == []


def test_normal_cli_rejects_review_nonunique_fixture(capsys):
    assert run([str(ROOT / "tests/fixtures/puzzle_08_notunique.json")]) == 5
    output = capsys.readouterr().out
    assert "exactly one solution" in output
    assert "STUCK" not in output
