"""GameEngine: submit_verdict, reveal protocol.

Owner: TV1
Engine giữ hidden solution và clue chưa lật; chỉ PublicState được đưa ra ngoài.
"""
from copy import deepcopy

from src.contracts.enums import Status, VerdictOutcome
from src.contracts.errors import InvalidActionError, PuzzleValidationError
from src.contracts.models import CharacterPublic, PublicState, VerdictResult
from src.game.loader import load_puzzle
from src.logic.regions import parse_cell
from src.game.validator import validate_clue_truth, validate_unique_solution
from src.verification.semantics import SemanticEvaluator


class GameEngine:
    def __init__(self, verifier=None, check_uniqueness=None):
        """Inject the offline checker from the composition root.

        The optional form supports isolated engine tests without a SAT backend;
        production sessions always supply a dedicated uniqueness checker.
        """
        self._verifier = verifier
        self._check_uniqueness = check_uniqueness
        self._puzzle = None
        self._by_cell: dict = {}
        self._reveal_order: list[str] = []
        self._proved: dict[str, Status] = {}
        self._step = 0

    def set_verifier(self, verifier) -> None:
        self._verifier = verifier

    # ---------- vòng đời ----------
    def load(self, puzzle_path: str) -> PublicState:
        return self._load_parsed_puzzle(load_puzzle(puzzle_path))

    def _load_parsed_puzzle(self, puzzle: dict) -> PublicState:
        """Validate a schema-checked puzzle before replacing the current game."""
        validate_clue_truth(puzzle, SemanticEvaluator())
        if self._check_uniqueness is not None:
            validate_unique_solution(puzzle, self._check_uniqueness)
        self._puzzle = puzzle
        self._by_cell = {c["cell_id"]: c for c in self._puzzle["characters"]}
        return self.restart()

    def restart(self) -> PublicState:
        self._require_loaded()
        self._reveal_order = list(self._puzzle["initial_revealed"])
        self._proved = {}
        self._step = 0
        return self.get_public_state()

    # ---------- public state ----------
    def get_public_state(self) -> PublicState:
        self._require_loaded()
        size = self._puzzle["size"]
        revealed = set(self._reveal_order)
        chars = []
        for cid in sorted(self._by_cell, key=lambda c: parse_cell(c, size)):
            raw = self._by_cell[cid]
            if cid in revealed:
                chars.append(CharacterPublic(
                    cid, raw["name"], raw["profession"],
                    Status(raw["status"]), True, raw["clue"]))
            else:
                chars.append(CharacterPublic(
                    cid, raw["name"], raw["profession"],
                    Status.UNKNOWN, False, None))
        return deepcopy(PublicState(
            puzzle_id=self._puzzle["puzzle_id"],
            size=size,
            characters=tuple(chars),
            revealed_clues=tuple(self._by_cell[c]["clue"] for c in self._reveal_order),
            proved_verdicts=dict(self._proved),
            step=self._step,
        ))

    def is_solved(self) -> bool:
        self._require_loaded()
        return len(self._reveal_order) == len(self._by_cell)

    # ---------- verdict ----------
    def submit_verdict(self, cell_id: str, verdict: Status) -> VerdictResult:
        self._require_loaded()
        try:
            verdict = Status(verdict)
        except ValueError:
            raise InvalidActionError(f"Verdict không hợp lệ: {verdict!r}") from None
        if verdict == Status.UNKNOWN:
            raise InvalidActionError("Verdict phải là CRIMINAL hoặc INNOCENT")
        if cell_id not in self._by_cell:
            raise InvalidActionError(f"Cell không tồn tại: {cell_id!r}")
        if cell_id in self._reveal_order:
            raise InvalidActionError(f"{cell_id} đã được giải")
        if self._verifier is None:
            raise RuntimeError("Chưa gắn verifier cho GameEngine")

        state = self.get_public_state()
        outcome = self._verifier.check(state, cell_id, verdict)
        if outcome != VerdictOutcome.ACCEPTED:
            # NOT_PROVABLE / CONTRADICTED / INCONSISTENT: state giữ nguyên.
            return VerdictResult(outcome, state, None)

        # Verdict đã được chứng minh; đối chiếu hidden solution như một sanity check.
        if self._by_cell[cell_id]["status"] != verdict.value:
            raise PuzzleValidationError(
                f"Verdict {verdict.value} cho {cell_id} được chứng minh "
                "nhưng trái hidden solution: puzzle hoặc encoder có lỗi"
            )

        self._reveal_order.append(cell_id)
        self._proved[cell_id] = verdict
        self._step += 1
        return VerdictResult(
            VerdictOutcome.ACCEPTED,
            self.get_public_state(),
            deepcopy(self._by_cell[cell_id]["clue"]),
        )

    def _require_loaded(self) -> None:
        if self._puzzle is None:
            raise InvalidActionError("Chưa load puzzle")
