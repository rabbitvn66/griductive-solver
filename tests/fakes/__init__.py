"""Fake dùng chung cho test của Logic Agent (TV4)."""
from .aux_encoder import AuxFakeEncoder
from .brute_force_solver import BruteForceSolver
from .fake_encoder import FakeEncoder
from .puzzles import (
    INITIAL_FORCED_B,
    ORDER_A,
    ORDER_B,
    PUZZLE_A,
    PUZZLE_B,
    PUZZLE_STUCK,
    PUZZLE_UNIQUE_STUCK,
    FullPuzzle,
    make_public_state,
    puzzle_to_json_dict,
    states_along,
    write_puzzle,
)

__all__ = [
    "AuxFakeEncoder", "PUZZLE_UNIQUE_STUCK", "BruteForceSolver", "FakeEncoder", "FullPuzzle", "PUZZLE_A", "PUZZLE_B",
    "PUZZLE_STUCK", "ORDER_A", "ORDER_B", "INITIAL_FORCED_B", "make_public_state",
    "states_along", "puzzle_to_json_dict", "write_puzzle",
]
