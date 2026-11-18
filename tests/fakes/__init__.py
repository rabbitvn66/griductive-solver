"""Fake dùng chung cho test của Logic Agent (TV4)."""
from .brute_force_solver import BruteForceSolver
from .fake_encoder import FakeEncoder
from .puzzles import (
    INITIAL_FORCED_B,
    ORDER_A,
    ORDER_B,
    PUZZLE_A,
    PUZZLE_B,
    FullPuzzle,
    make_public_state,
    states_along,
)

__all__ = [
    "BruteForceSolver", "FakeEncoder", "FullPuzzle", "PUZZLE_A", "PUZZLE_B",
    "ORDER_A", "ORDER_B", "INITIAL_FORCED_B", "make_public_state", "states_along",
]
