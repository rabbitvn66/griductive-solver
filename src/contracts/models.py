"""Clue, PublicState, CNFFormula, SolverStats, SATResult, DeductionStep...

Owner: TV4 (tạo skeleton, cả nhóm review)
"""

from dataclasses import dataclass, field
from typing import Any

from .enums import Status, SATStatus


@dataclass(frozen=True)
class Clue:
    clue_id: str
    type: str
    params: dict[str, Any] = field(default_factory=dict)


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
