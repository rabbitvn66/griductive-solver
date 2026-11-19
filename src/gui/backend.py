"""Hợp đồng giữa GUI và phần còn lại của hệ thống.

GUI chỉ biết GameBackend. Controller (TV4) viết adapter implement Protocol này; GUI không
import Engine, Agent hay FullPuzzle (contract §3). Mọi lỗi nghiệp vụ là ProjectError con.
"""
from dataclasses import dataclass
from enum import Enum
from typing import Protocol

from ..contracts.enums import SATStatus, Status, VerdictOutcome
from ..contracts.models import Clue, PublicState, SolverStats


@dataclass(frozen=True)
class PuzzleInfo:
    path: str
    puzzle_id: str
    size: int
    characters: int
    error: str | None = None  # có giá trị nếu file không hợp lệ
    clues: int = 0
    error_kind: str | None = None  # tên lớp lỗi (SchemaValidationError, PuzzleValidationError) để GUI chọn dòng kiểm tra


@dataclass(frozen=True)
class QueryRow:
    """Một truy vấn SAT. cell_id/assume là None cho truy vấn KB nhất quán.

    assume=CRIMINAL nghĩa là KB ∧ cell (cell = True là Tội phạm); INNOCENT là KB ∧ ¬cell.
    """
    cell_id: str | None
    assume: Status | None
    result: SATStatus
    stats: SolverStats


@dataclass(frozen=True)
class Check:
    """Các truy vấn của một lần kiểm tra (verdict, hint hoặc một bước Auto Solve)."""
    cell_id: str | None
    rows: tuple[QueryRow, ...]
    context: str = ""
    conclusion: str | None = None  # None: GUI tự suy từ rows


@dataclass(frozen=True)
class VerdictReply:
    outcome: VerdictOutcome
    state: PublicState
    revealed_clue: Clue | None
    check: Check | None = None


@dataclass(frozen=True)
class HintReply:
    cell_id: str
    verdict: Status
    related_clue_ids: tuple[str, ...]
    check: Check | None = None


@dataclass(frozen=True)
class TraceStep:
    step: int
    cell_id: str
    verdict: Status
    active_clue_ids: tuple[str, ...]
    queries: int
    new_clue_id: str | None


class AutoStatus(str, Enum):
    IDLE = "IDLE"
    RUNNING = "RUNNING"
    SOLVED = "SOLVED"
    STUCK = "STUCK"
    INCONSISTENT = "INCONSISTENT"
    ERROR = "ERROR"


@dataclass(frozen=True)
class AutoReply:
    status: AutoStatus
    state: PublicState
    step: TraceStep | None = None
    check: Check | None = None
    message: str = ""


@dataclass(frozen=True)
class KBStats:
    primary_vars: int
    aux_vars: int
    clauses: int


class GameBackend(Protocol):
    is_mock: bool

    def puzzles(self) -> list[PuzzleInfo]: ...

    def load(self, path: str) -> PublicState: ...

    def restart(self) -> PublicState: ...

    def submit_verdict(self, cell_id: str, verdict: Status) -> VerdictReply: ...

    def hint(self) -> HintReply | None: ...

    def auto_step(self) -> AutoReply: ...

    def kb_stats(self) -> KBStats: ...

    def trace(self) -> list[TraceStep]: ...
