"""Hai puzzle 3x3 nhỏ và cầu nối FullPuzzle -> PublicState cho test.

FullPuzzle chưa có trong src/contracts, nên khai báo cục bộ ở đây (chỉ dùng
trong test). make_public_state là chỗ DUY NHẤT đọc dữ liệu ẩn: nó chỉ đưa ra
những gì Engine được phép công khai, đúng bất biến PublicState.

Cả hai puzzle đã được kiểm bằng brute force:
  - bộ clue đầy đủ có đúng 1 nghiệm (clue cuối ghim trạng thái A1, vì trạng
    thái ô lật sẵn không do clue nào ràng buộc);
  - giải được tuần tự không đoán (SEQUENTIALLY_SOLVABLE).

Bố cục:      A  B  C
        1:  A1 B1 C1
        2:  A2 B2 C2
        3:  A3 B3 C3
"""
from dataclasses import dataclass

from src.contracts.enums import Status
from src.contracts.models import CharacterPublic, Clue, PublicState

CELLS_3X3 = [f"{c}{r}" for r in range(1, 4) for c in "ABC"]   # row-major


@dataclass(frozen=True)
class FullPuzzle:
    puzzle_id: str
    size: int
    solution: dict[str, Status]       # hidden
    clue_of: dict[str, Clue]          # clue giữ bởi mỗi nhân vật (hidden tới khi lật)
    initial_revealed: tuple[str, ...]

    def all_clues(self) -> list[Clue]:
        return [self.clue_of[c] for c in CELLS_3X3]


def _sol(pattern: str) -> dict[str, Status]:
    """'CIC' 'ICI' 'CIC' viết liền, row-major; C=CRIMINAL, I=INNOCENT."""
    return {
        cell: Status.CRIMINAL if ch == "C" else Status.INNOCENT
        for cell, ch in zip(CELLS_3X3, pattern)
    }


def _row(i: int) -> dict:
    return {"type": "ROW", "index": i}


def _col(letter: str) -> dict:
    return {"type": "COLUMN", "index": letter}


def _clues(spec: dict[str, tuple[str, dict]]) -> dict[str, Clue]:
    return {cell: Clue(f"CL_{cell}", t, p) for cell, (t, p) in spec.items()}


def _same(a: str, b: str) -> tuple[str, dict]:
    return "SAME", {"cells": [a, b]}


def _diff(a: str, b: str) -> tuple[str, dict]:
    return "DIFFERENT", {"cells": [a, b]}


def _exactly(k: int, region: dict) -> tuple[str, dict]:
    return "EXACTLY", {"k": k, "region": region}


def _fact(cell: str, status: str) -> tuple[str, dict]:
    return "FACT", {"cell": cell, "status": status}


# Puzzle A: chuỗi tuần tự, mỗi bước đúng 1 ô bị ép.
#   Nghiệm: C I C / I C I / C I C. Ô lật sẵn: A1.
PUZZLE_A = FullPuzzle(
    puzzle_id="tiny_a",
    size=3,
    solution=_sol("CIC" "ICI" "CIC"),
    clue_of=_clues({
        "A1": _diff("A1", "B1"),
        "B1": _exactly(2, _row(1)),
        "C1": _same("C1", "A3"),
        "A2": _diff("A2", "B2"),
        "B2": _exactly(1, _row(2)),
        "C2": _same("C2", "B3"),
        "A3": _exactly(2, _col("A")),
        "B3": _exactly(2, _row(3)),
        "C3": _fact("A1", "CRIMINAL"),
    }),
    initial_revealed=("A1",),
)
# Thứ tự (row-major, đúng 1 ứng viên mỗi bước) khi giải PUZZLE_A.
ORDER_A = [
    ("B1", Status.INNOCENT), ("C1", Status.CRIMINAL), ("A3", Status.CRIMINAL),
    ("A2", Status.INNOCENT), ("B2", Status.CRIMINAL), ("C2", Status.INNOCENT),
    ("B3", Status.INNOCENT), ("C3", Status.CRIMINAL),
]

# Puzzle B: nhiều ô bị ép cùng lúc (test tie-break row-major) và còn nhiều ô
#   UNKNOWN ở đầu. Nghiệm: C I I / C I C / I I I. Ô lật sẵn: A1, C3.
#   Ban đầu bị ép: B1, C1, B3. UNKNOWN: A2, B2, C2, A3.
PUZZLE_B = FullPuzzle(
    puzzle_id="tiny_b",
    size=3,
    solution=_sol("CII" "CIC" "III"),
    clue_of=_clues({
        "A1": _exactly(1, _row(1)),
        "B1": _diff("B1", "A2"),
        "C1": _exactly(1, _col("C")),
        "A2": _diff("A2", "B2"),
        "B2": _exactly(2, _row(2)),
        "C2": _fact("A1", "CRIMINAL"),
        "A3": _same("A3", "B3"),
        "B3": _exactly(0, _row(3)),
        "C3": _same("C3", "B3"),
    }),
    initial_revealed=("A1", "C3"),
)
# Thứ tự khi giải PUZZLE_B, luôn chọn ô bị ép đầu tiên theo row-major.
ORDER_B = [
    ("B1", Status.INNOCENT), ("C1", Status.INNOCENT), ("A2", Status.CRIMINAL),
    ("B2", Status.INNOCENT), ("C2", Status.CRIMINAL), ("B3", Status.INNOCENT),
    ("A3", Status.INNOCENT),
]
# Tập ô bị ép ở trạng thái ban đầu của PUZZLE_B.
INITIAL_FORCED_B = {
    "B1": Status.INNOCENT, "C1": Status.INNOCENT, "B3": Status.INNOCENT,
}


# Puzzle bị kẹt: A1 lật sẵn cho B1 (DIFFERENT), nhưng clue của B1 và mọi ô còn
#   lại đều là FLAVOR (không mang thông tin logic). Auto Solve giải B1 rồi kẹt,
#   còn 7 ô chưa giải. Cố ý KHÔNG có nghiệm duy nhất; chỉ dùng cho test STUCK.
PUZZLE_STUCK = FullPuzzle(
    puzzle_id="tiny_stuck",
    size=3,
    solution=_sol("CIC" "ICI" "CIC"),
    clue_of={
        cell: (Clue(f"CL_{cell}", "DIFFERENT", {"cells": ["A1", "B1"]})
               if cell == "A1"
               else Clue(f"CL_{cell}", "FLAVOR", {"text": f"chuyện phiếm {cell}"}))
        for cell in CELLS_3X3
    },
    initial_revealed=("A1",),
)


# Puzzle có nghiệm DUY NHẤT nhưng KẸT giữa chừng. Nghiệm: C I C / I C I / C I C.
#   Ô lật sẵn A1 cho B1 (DIFFERENT) nên giải được B1. Clue của B1 chỉ nhắc lại A1
#   (đã biết) nên không cho thêm gì; clue của 7 ô còn lại thì chỉ lộ ra sau khi giải
#   chính ô đó. Bộ clue đầy đủ ghim mọi ô bằng FACT, nhưng chơi tuần tự thì kẹt sau B1.
PUZZLE_UNIQUE_STUCK = FullPuzzle(
    puzzle_id="tiny_unique_stuck",
    size=3,
    solution=_sol("CIC" "ICI" "CIC"),
    clue_of=_clues({
        "A1": _diff("A1", "B1"),
        "B1": _fact("A1", "CRIMINAL"),
        "C1": _fact("C1", "CRIMINAL"),
        "A2": _fact("A2", "INNOCENT"),
        "B2": _fact("B2", "CRIMINAL"),
        "C2": _fact("C2", "INNOCENT"),
        "A3": _fact("A3", "CRIMINAL"),
        "B3": _fact("B3", "INNOCENT"),
        "C3": _fact("C3", "CRIMINAL"),
    }),
    initial_revealed=("A1",),
)


def puzzle_to_json_dict(full: FullPuzzle) -> dict:
    """FullPuzzle -> dict đúng schema file puzzle JSON (cho loader/engine thật)."""
    return {
        "puzzle_id": full.puzzle_id,
        "size": full.size,
        "characters": [
            {
                "cell_id": cell,
                "name": f"P{cell}",
                "profession": "Tester",
                "status": full.solution[cell].value,
                "clue_id": full.clue_of[cell].clue_id,
            }
            for cell in CELLS_3X3
        ],
        "clues": [
            {"clue_id": c.clue_id, "type": c.type, **c.params}
            for c in (full.clue_of[cell] for cell in CELLS_3X3)
        ],
        "initial_revealed": list(full.initial_revealed),
    }


def write_puzzle(full: FullPuzzle, path) -> str:
    """Ghi puzzle ra file JSON, trả đường dẫn (str) để GameEngine.load()."""
    import json
    from pathlib import Path

    path = Path(path)
    path.write_text(json.dumps(puzzle_to_json_dict(full)), encoding="utf-8")
    return str(path)


def make_public_state(
    full: FullPuzzle,
    revealed: list[str] | tuple[str, ...] | None = None,
    proved: dict[str, Status] | None = None,
) -> PublicState:
    """PublicState cho `full` khi các ô trong `revealed` (theo thứ tự lật) đã lật.

    revealed=None nghĩa là trạng thái ban đầu. `proved` là các verdict đã được
    chấp nhận trong lúc chơi (không gồm ô lật sẵn). Ô chưa lật có status
    UNKNOWN và clue None.
    """
    order = list(full.initial_revealed if revealed is None else revealed)
    proved = dict(proved or {})
    shown = set(order)
    characters = tuple(
        CharacterPublic(
            cell_id=cell,
            name=f"P{cell}",
            profession="Tester",
            status=full.solution[cell] if cell in shown else Status.UNKNOWN,
            revealed=cell in shown,
            clue=full.clue_of[cell] if cell in shown else None,
        )
        for cell in CELLS_3X3
    )
    return PublicState(
        puzzle_id=full.puzzle_id,
        size=full.size,
        characters=characters,
        revealed_clues=tuple(full.clue_of[c] for c in order),
        proved_verdicts=proved,
        step=len(proved),
    )


def states_along(full: FullPuzzle, order: list[tuple[str, Status]]) -> list[PublicState]:
    """Chuỗi PublicState: trạng thái đầu rồi sau mỗi verdict trong `order`."""
    revealed = list(full.initial_revealed)
    proved: dict[str, Status] = {}
    states = [make_public_state(full, revealed, proved)]
    for cell, status in order:
        revealed.append(cell)
        proved[cell] = status
        states.append(make_public_state(full, revealed, proved))
    return states
