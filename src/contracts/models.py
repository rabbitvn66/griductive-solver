"""Clue, PublicState, CNFFormula, SolverStats, SATResult, DeductionStep...

Owner: TV4 (tạo skeleton, cả nhóm review)
"""

from dataclasses import dataclass, field
from typing import Any
from src.contracts.enums import Status, SATStatus

@dataclass(frozen=True)
class Clue:
    clue_id: str
    type: str
    params: dict[str, Any]

@dataclass(frozen=True)
class CharacterPublic:
    cell_id: str
    name: str
    profession: str
    status: Status
    revealed: bool
    clue: Clue | None

@dataclass(frozen=True)
class PublicState:
    puzzle_id: str
    size: int
    characters: tuple[CharacterPublic, ...]
    revealed_clues: tuple[Clue, ...]
    proved_verdicts: dict[str, Status]
    step: int

@dataclass
class CNFFormula:
    clauses: list[list[int]]
    primary_var_map: dict[str, int]
    num_primary_vars: int
    num_aux_vars: int
    num_vars: int

@dataclass
class SolverStats:
    decisions: int = 0
    propagations: int = 0
    backtracks: int = 0
    runtime_ms: float = 0.0

@dataclass
class SATResult:
    status: SATStatus
    assignment: dict[int, bool] | None
    stats: SolverStats

@dataclass
class VerdictResult:
    outcome: Any  # VerdictOutcome
    public_state: PublicState
    revealed_clue: Clue | None