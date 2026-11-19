"""Application Controller: Auto Solve loop, trace.

Owner: TV4

AutoSolveController điều phối Game Engine và Logic Agent (contract mục 16):
    PublicState -> Agent tìm verdict bị ép -> Engine kiểm chứng + lật -> ghi trace
cho đến SOLVED / STUCK / INCONSISTENT / ERROR. STUCK không phải đã giải xong.

Controller chỉ biết Engine qua Protocol hai method (get_public_state,
submit_verdict) nên không thấy dữ liệu ẩn; Agent chỉ nhận PublicState.

Hai chế độ:
  "step"  mỗi vòng chứng minh và nộp ĐÚNG MỘT verdict (ô bị ép đầu tiên, row-major).
  "wave"  mỗi vòng (wave) phân loại mọi ô trên cùng một KB, rồi nộp tất cả verdict
          bị ép theo row-major. Verdict thứ hai trở đi vẫn hợp lệ vì KB chỉ lớn
          dần (đơn điệu); Engine vẫn kiểm chứng từng verdict trên KB hiện tại.

Vị trí của SAT query trong trace:
  mode step: nằm trong DeductionStep.queries của chính bước đó.
  mode wave: truy vấn dùng chung cho cả wave nên nằm ở WaveRecord.queries, còn
             DeductionStep.queries của các bước trong wave để rỗng.
  Query của lượt cuối không tìm ra verdict (STUCK/lỗi) nằm ở final_queries.
Mọi query của Agent đều được tính một lần trong metrics.agent.
"""
import json
import time
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Protocol

from src.agent.deduction import LogicAgent
from src.contracts.enums import Status, VerdictOutcome
from src.contracts.errors import InconsistentKBError
from src.contracts.models import DeductionStep, PublicState, SATQueryTrace, VerdictResult


class AutoSolveStatus(str, Enum):
    SOLVED = "SOLVED"
    STUCK = "STUCK"
    INCONSISTENT = "INCONSISTENT"
    ERROR = "ERROR"


class GameEngineProtocol(Protocol):
    def get_public_state(self) -> PublicState: ...

    def submit_verdict(self, cell_id: str, verdict: Status) -> VerdictResult: ...


@dataclass
class QueryTotals:
    sat_calls: int = 0
    decisions: int = 0
    propagations: int = 0
    backtracks: int = 0
    solver_ms: float = 0.0

    @classmethod
    def from_queries(cls, queries: list[SATQueryTrace]) -> "QueryTotals":
        return cls(
            sat_calls=len(queries),
            decisions=sum(q.stats.decisions for q in queries),
            propagations=sum(q.stats.propagations for q in queries),
            backtracks=sum(q.stats.backtracks for q in queries),
            solver_ms=sum(q.stats.runtime_ms for q in queries),
        )


@dataclass
class WaveRecord:
    wave: int
    step_numbers: list[int] = field(default_factory=list)
    queries: list[SATQueryTrace] = field(default_factory=list)


@dataclass
class AutoSolveMetrics:
    agent: QueryTotals        # SAT call của Logic Agent (suy luận)
    verifier: QueryTotals     # SAT call của verifier bên trong Engine (kiểm chứng)
    steps: int
    waves: int
    runtime_ms: float         # wall clock của run(), perf_counter


@dataclass
class AutoSolveResult:
    puzzle_id: str
    mode: str
    status: AutoSolveStatus
    steps: list[DeductionStep]
    waves: list[WaveRecord]
    final_queries: list[SATQueryTrace]
    metrics: AutoSolveMetrics
    final_state: PublicState
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Trace dạng dict thuần JSON (enum -> chuỗi). Không chứa dữ liệu ẩn:
        chỉ có những gì đã đi qua PublicState."""
        state = self.final_state
        return _plain({
            "puzzle_id": self.puzzle_id,
            "mode": self.mode,
            "status": self.status,
            "error": self.error,
            "solved_cells": sum(c.revealed for c in state.characters),
            "total_cells": len(state.characters),
            "steps": [asdict(s) for s in self.steps],
            "waves": [asdict(w) for w in self.waves],
            "final_queries": [asdict(q) for q in self.final_queries],
            "metrics": asdict(self.metrics),
        })

    def to_json(self, indent: int | None = 2) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=indent)

    def write_json(self, path: str | Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.to_json(), encoding="utf-8")


def _plain(obj: Any) -> Any:
    if isinstance(obj, Enum):
        return obj.value
    if isinstance(obj, dict):
        return {k: _plain(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_plain(v) for v in obj]
    return obj


class AutoSolveController:
    def __init__(
        self,
        engine: GameEngineProtocol,
        agent: LogicAgent,
        mode: str = "step",
        verifier: Any = None,
    ):
        """verifier: tùy chọn, object có take_trace() (ví dụ EntailmentVerdictVerifier
        đã gắn vào Engine) để metrics tính cả SAT call kiểm chứng của Engine."""
        if mode not in ("step", "wave"):
            raise ValueError(f"mode phải là 'step' hoặc 'wave', nhận {mode!r}")
        self._engine = engine
        self._agent = agent
        self._mode = mode
        self._verifier = verifier

    # ---------- tìm verdict ----------
    def _find_verdicts(self, state: PublicState) -> list[tuple[str, Status]]:
        if self._mode == "step":
            forced = self._agent.next_forced_verdict(state)
            return [] if forced is None else [forced]
        classified = self._agent.classify_all(state)          # row-major
        return [(c, s) for c, s in classified.items() if s != Status.UNKNOWN]

    @staticmethod
    def _solved(state: PublicState) -> bool:
        return all(c.revealed for c in state.characters)

    # ---------- vòng lặp ----------
    def run(self) -> AutoSolveResult:
        """Chạy tới khi SOLVED / STUCK / INCONSISTENT / ERROR. Số liệu chỉ tính
        từ lúc run() bắt đầu."""
        started = time.perf_counter()
        self._agent.take_trace()                      # bỏ query của các lần trước
        if self._verifier is not None:
            self._verifier.take_trace()

        steps: list[DeductionStep] = []
        waves: list[WaveRecord] = []
        agent_queries: list[SATQueryTrace] = []
        final_queries: list[SATQueryTrace] = []
        error: str | None = None

        state = self._engine.get_public_state()
        puzzle_id = state.puzzle_id
        max_steps = state.size * state.size           # chặn vòng lặp vô hạn
        status = AutoSolveStatus.ERROR

        try:
            while True:
                if self._solved(state):
                    status = AutoSolveStatus.SOLVED
                    break
                if len(steps) >= max_steps:
                    raise RuntimeError(
                        f"Vượt {max_steps} bước mà chưa SOLVED: Engine không tiến triển"
                    )

                verdicts = self._find_verdicts(state)
                queries = self._agent.take_trace()
                agent_queries.extend(queries)
                if not verdicts:
                    final_queries = list(queries)
                    status = AutoSolveStatus.STUCK    # còn ô chưa giải, không có verdict bị ép
                    break

                wave = WaveRecord(wave=len(waves) + 1)
                if self._mode == "wave":
                    wave.queries = list(queries)
                waves.append(wave)
                active = [c.clue_id for c in state.revealed_clues]

                for cell_id, verdict in verdicts:
                    result = self._engine.submit_verdict(cell_id, verdict)
                    if result.outcome == VerdictOutcome.INCONSISTENT:
                        status = AutoSolveStatus.INCONSISTENT
                        error = "Engine báo KB từ PublicState không nhất quán"
                        raise _Stop
                    if result.outcome != VerdictOutcome.ACCEPTED:
                        # Verdict do chính Agent chứng minh mà Engine không nhận:
                        # lỗi triển khai, không được coi là STUCK.
                        raise RuntimeError(
                            f"Engine trả {result.outcome.value} cho verdict bị ép "
                            f"{cell_id}={verdict.value}"
                        )
                    revealed = result.revealed_clue
                    steps.append(DeductionStep(
                        step=len(steps) + 1,
                        active_clue_ids=list(active),
                        cell_id=cell_id,
                        verdict=verdict,
                        queries=list(queries) if self._mode == "step" else [],
                        newly_revealed_clue_id=revealed.clue_id if revealed else None,
                    ))
                    wave.step_numbers.append(steps[-1].step)
                state = self._engine.get_public_state()
        except _Stop:
            pass
        except InconsistentKBError as exc:
            status = AutoSolveStatus.INCONSISTENT
            error = f"{type(exc).__name__}: {exc}"
        except Exception as exc:                      # noqa: BLE001
            # Lỗi dữ liệu / triển khai: báo ERROR kèm loại và thông điệp, không
            # biến thành UNKNOWN hay STUCK.
            status = AutoSolveStatus.ERROR
            error = f"{type(exc).__name__}: {exc}"

        tail = self._agent.take_trace()               # query dở dang khi gặp lỗi
        agent_queries.extend(tail)
        final_queries.extend(tail)
        verifier_queries = self._verifier.take_trace() if self._verifier else []
        try:
            state = self._engine.get_public_state()
        except Exception:                             # noqa: BLE001
            pass                                      # giữ state gần nhất

        return AutoSolveResult(
            puzzle_id=puzzle_id,
            mode=self._mode,
            status=status,
            steps=steps,
            waves=waves,
            final_queries=final_queries,
            metrics=AutoSolveMetrics(
                agent=QueryTotals.from_queries(agent_queries),
                verifier=QueryTotals.from_queries(verifier_queries),
                steps=len(steps),
                waves=len(waves),
                runtime_ms=(time.perf_counter() - started) * 1000.0,
            ),
            final_state=state,
            error=error,
        )


class _Stop(Exception):
    """Thoát vòng lặp trong có chủ đích (trạng thái đã được đặt)."""
