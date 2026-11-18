"""Status, SATStatus, VerdictOutcome.

Owner: TV4 (tạo skeleton, cả nhóm review)
"""

from enum import Enum


class Status(str, Enum):
    CRIMINAL = "CRIMINAL"
    INNOCENT = "INNOCENT"
    UNKNOWN = "UNKNOWN"


class SATStatus(str, Enum):
    SAT = "SAT"
    UNSAT = "UNSAT"


class VerdictOutcome(str, Enum):
    ACCEPTED = "ACCEPTED"
    NOT_PROVABLE = "NOT_PROVABLE"
    CONTRADICTED = "CONTRADICTED"
    INCONSISTENT = "INCONSISTENT"
