"""Clue, PublicState, CNFFormula, SolverStats, SATResult, DeductionStep...

Owner: TV4 (tạo skeleton, cả nhóm review)
"""

from dataclasses import dataclass, field
from typing import Any

from .enums import Status, SATStatus, VerdictOutcome


@dataclass(frozen=True)
class Clue:
    clue_id: str
    type: str
    params: dict[str, Any] = field(default_factory=dict)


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
    outcome: VerdictOutcome
    public_state: PublicState
    revealed_clue: Clue | None


@dataclass
class SATQueryTrace:
    assumptions: list[int]
    result: SATStatus
    stats: SolverStats


@dataclass
class DeductionStep:
    step: int
    active_clue_ids: list[str]
    cell_id: str
    verdict: Status
    queries: list[SATQueryTrace]
    newly_revealed_clue_id: str | None


@dataclass
class ExperimentResult:
    puzzle_id: str
    size: int
    primary_vars: int
    auxiliary_vars: int
    cnf_clauses: int
    sat_calls: int
    decisions: int
    propagations: int
    backtracks: int
    deduction_steps: int
    runtime_ms: float
    outcome: str
    variant: str = "shortcut"
    mode: str = "step"
    repeat: int = 1
    error: str | None = None
    agent_sat_calls: int = 0
    verifier_sat_calls: int = 0
    reveal_waves: int = 0
    solve_runtime_ms: float = 0.0
    validation_ms: float = 0.0
