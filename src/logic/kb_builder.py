"""encode_clue dispatcher, build_kb, đếm biến/clause.

Owner: TV1
"""
from typing import Callable

from src.contracts.enums import Status
from src.contracts.errors import CNFEncodingError, SchemaValidationError
from src.contracts.models import CNFFormula, Clue, PublicState
from src.logic.basic_encoder import (
    encode_at_least,
    encode_at_most,
    encode_different,
    encode_exactly,
    encode_fact,
    encode_same,
)
from src.logic.extensions import encode_count_compare, encode_parity
from src.logic.variables import VarAllocator

ENCODERS: dict[str, Callable] = {
    "FACT": encode_fact,
    "SAME": encode_same,
    "DIFFERENT": encode_different,
    "EXACTLY": encode_exactly,
    "AT_LEAST": encode_at_least,
    "AT_MOST": encode_at_most,
    "PARITY": encode_parity,
    "COUNT_COMPARE": encode_count_compare,
}

# Clue chỉ để hiển thị, không mang thông tin logic.
NON_LOGICAL_TYPES = {"FLAVOR"}


class CNFEncoder:
    def __init__(self, size: int):
        self.size = size
        self.alloc = VarAllocator(size)

    def get_variable(self, cell_id: str) -> int:
        return self.alloc.primary(cell_id)

    def encode_clue(self, clue: Clue) -> list[list[int]]:
        if clue.type in NON_LOGICAL_TYPES:
            return []
        fn = ENCODERS.get(clue.type)
        if fn is None:
            raise CNFEncodingError(f"Clue type không được hỗ trợ: {clue.type!r}")
        return fn(clue.params, self.alloc, self.size)

    def build_kb(self, state: PublicState) -> CNFFormula:
        """KB_t = CNF(revealed clues) + unit clauses cho verdict đã biết.

        Chỉ đọc PublicState: không có hidden solution hay clue chưa lật.
        """
        if state.size != self.size:
            raise SchemaValidationError(
                f"State size {state.size} khác encoder size {self.size}"
            )
        self.alloc.reset()
        clauses: list[list[int]] = []

        # 1. Unit clause cho mọi nhân vật đã biết status (kể cả lá lật sẵn), row-major.
        for ch in sorted(state.characters, key=lambda c: self.alloc.primary(c.cell_id)):
            if ch.status == Status.CRIMINAL:
                clauses.append([self.alloc.primary(ch.cell_id)])
            elif ch.status == Status.INNOCENT:
                clauses.append([-self.alloc.primary(ch.cell_id)])

        # 2. Clause của từng clue đã lộ, theo clue_id tăng dần.
        for clue in sorted(state.revealed_clues, key=lambda c: c.clue_id):
            clauses.extend(self.encode_clue(clue))

        return CNFFormula(
            clauses=clauses,
            primary_var_map=self.alloc.primary_var_map(),
            num_primary_vars=self.alloc.num_primary,
            num_aux_vars=self.alloc.num_aux,
            num_vars=self.alloc.num_primary + self.alloc.num_aux,
        )


def kb_stats(formula: CNFFormula) -> dict[str, int]:
    """Số liệu cho experiments/report: biến chính, biến phụ, clause."""
    return {
        "primary_vars": formula.num_primary_vars,
        "aux_vars": formula.num_aux_vars,
        "clauses": len(formula.clauses),
    }