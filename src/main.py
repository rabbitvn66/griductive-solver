"""Entry point. Owner: TV4

Composition root: nơi DUY NHẤT ghép Game Engine, Logic Agent, verifier, encoder và
solver với nhau. Agent không import Engine (bất biến 2); main thì được phép vì nó
chỉ nối dây.

Dùng (từ thư mục gốc của repo):
    python -m src.main                                  (không đối số: mở GUI)
    python -m src.main data/puzzles/puzzle_01.json
    python -m src.main data/puzzles/puzzle_01.json --mode wave --trace out/trace.json
    python -m src.main data/puzzles/puzzle_01.json --check

Mã thoát:
    0 SOLVED   1 STUCK   3 INCONSISTENT   4 ERROR   5 lỗi cài đặt/đầu vào
    (2 dành cho argparse khi sai cú pháp dòng lệnh.)

Không đối số thì mở GUI: main tạo Engine, Agent, verifier rồi đưa vào GameBackendAdapter
(src/gui/adapter.py, TV3); GUI không import Engine/Agent. Xem docs/contract-issues.md mục 21.
"""
import argparse
import importlib
import sys
from typing import Any, Callable, TextIO

from src.agent.deduction import LogicAgent
from src.agent.uniqueness import PuzzleValidator
from src.agent.verifier import EntailmentVerdictVerifier
from src.contracts.errors import ProjectError
from src.controller.controller import AutoSolveController, AutoSolveResult, AutoSolveStatus
from src.game.engine import GameEngine
from src.game.loader import load_puzzle
from src.logic.kb_builder import CNFEncoder

EXIT_CODES = {
    AutoSolveStatus.SOLVED: 0,
    AutoSolveStatus.STUCK: 1,
    AutoSolveStatus.INCONSISTENT: 3,
    AutoSolveStatus.ERROR: 4,
}
EXIT_SETUP_ERROR = 5


class SetupError(Exception):
    """Không khởi động được (thiếu DPLL, file puzzle hỏng, thiếu tham số)."""


def load_default_solver() -> Any:
    """DPLLSolver của TV3. Thiếu thì báo lỗi rõ, KHÔNG lặng lẽ thay bằng solver khác."""
    try:
        module = importlib.import_module("src.sat.dpll")
        return module.DPLLSolver()
    except (ImportError, AttributeError) as exc:
        raise SetupError(
            "Chưa có DPLLSolver (src/sat/dpll.py, phần của TV3), nên chưa giải được. "
            f"Chi tiết: {type(exc).__name__}: {exc}"
        ) from exc


def make_session(
    solver_factory: Callable[[], Any],
    encoder_factory: Callable[[int], Any] = CNFEncoder,
) -> tuple[GameEngine, LogicAgent, EntailmentVerdictVerifier]:
    """Engine (chưa load puzzle) + Agent + verifier. Agent và verifier có solver riêng để
    số liệu SAT của hai bên không lẫn nhau (verifier được tạo trước).
    Solver thứ ba chỉ kiểm định duy nhất nghiệm khi Engine.load, ngoài gameplay."""
    verifier = EntailmentVerdictVerifier(encoder_factory, solver_factory())
    agent = LogicAgent(encoder_factory, solver_factory())
    validator = PuzzleValidator(encoder_factory, solver_factory())
    engine = GameEngine(verifier, check_uniqueness=validator.check_uniqueness)
    return engine, agent, verifier


def make_controller(
    puzzle_path: str,
    mode: str,
    solver_factory: Callable[[], Any],
    encoder_factory: Callable[[int], Any] = CNFEncoder,
) -> AutoSolveController:
    """Engine mới ở trạng thái ban đầu + verifier + Agent + Controller."""
    engine, agent, verifier = make_session(solver_factory, encoder_factory)
    engine.load(puzzle_path)
    return AutoSolveController(engine, agent, mode=mode, verifier=verifier)


def launch_gui(solver_factory: Callable[[], Any], encoder_factory: Callable[[int], Any] = CNFEncoder) -> int:
    """Mở GUI trên backend thật. Import muộn để CLI không cần PySide6."""
    try:
        from src.gui.adapter import GameBackendAdapter
        from src.gui.app import run as run_gui
    except ImportError as exc:
        raise SetupError(
            f"Không mở được GUI (cần PySide6: pip install -r requirements.txt). Chi tiết: {exc}"
        ) from exc
    engine, agent, verifier = make_session(solver_factory, encoder_factory)
    return run_gui(GameBackendAdapter(engine, agent, verifier, encoder_factory, load_puzzle))


def format_summary(result: AutoSolveResult) -> str:
    state = result.final_state
    solved = sum(c.revealed for c in state.characters)
    m = result.metrics
    lines = [
        f"Puzzle: {result.puzzle_id} ({state.size}x{state.size})  mode={result.mode}",
        f"Kết quả: {result.status.value} ({solved}/{len(state.characters)} ô đã giải)",
    ]
    if result.error:
        lines.append(f"Lỗi: {result.error}")
    if result.steps:
        lines.append("Các bước:")
        for s in result.steps:
            lines.append(
                f"  {s.step:>2}. {s.cell_id} = {s.verdict.value}"
                f"  (mở {s.newly_revealed_clue_id})"
            )
    lines.append(
        f"Số liệu: {m.steps} bước, {m.waves} wave | "
        f"SAT call agent={m.agent.sat_calls} verifier={m.verifier.sat_calls} | "
        f"decisions={m.agent.decisions} propagations={m.agent.propagations} "
        f"backtracks={m.agent.backtracks} | {m.runtime_ms:.1f} ms"
    )
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m src.main", description="Griductive Solver: giải puzzle bằng suy luận, không đoán."
    )
    parser.add_argument("puzzle", nargs="?", help="đường dẫn file puzzle JSON (bỏ trống: mở GUI)")
    parser.add_argument("--mode", choices=("step", "wave"), default="step",
                        help="step: mỗi vòng một verdict; wave: mọi verdict bị ép trên cùng KB")
    parser.add_argument("--trace", metavar="FILE", help="ghi deduction trace và metrics ra file JSON")
    parser.add_argument("--check", action="store_true",
                        help="kiểm định puzzle (nghiệm duy nhất, giải được tuần tự) trước khi giải")
    return parser


def run(
    argv: list[str] | None = None,
    solver_factory: Callable[[], Any] | None = None,
    encoder_factory: Callable[[int], Any] = CNFEncoder,
    out: TextIO | None = None,
) -> int:
    """Chạy CLI và trả mã thoát. solver/encoder/out tiêm được để test."""
    out = out or sys.stdout
    args = build_parser().parse_args(argv)
    try:
        if solver_factory is None:
            load_default_solver()                    # fail sớm, trước khi tạo gì khác
            solver_factory = load_default_solver
        if not args.puzzle:
            return launch_gui(solver_factory, encoder_factory)

        if args.check:
            puzzle = load_puzzle(args.puzzle)
            validator = PuzzleValidator(
                encoder_factory,
                solver_factory(),
                auto_solver_factory=lambda path: make_controller(
                    path, args.mode, solver_factory, encoder_factory),
            )
            unique = validator.check_uniqueness(
                list(puzzle["clues_by_id"].values()), puzzle["size"])
            sequential, _ = validator.check_sequentially_solvable(args.puzzle)
            print(f"Kiểm định: unique={unique} sequentially_solvable={sequential}", file=out)

        controller = make_controller(args.puzzle, args.mode, solver_factory, encoder_factory)
    except SetupError as exc:
        print(f"Không chạy được: {exc}", file=out)
        return EXIT_SETUP_ERROR
    except ProjectError as exc:
        print(f"Lỗi puzzle: {type(exc).__name__}: {exc}", file=out)
        return EXIT_SETUP_ERROR

    result = controller.run()
    print(format_summary(result), file=out)
    if args.trace:
        result.write_json(args.trace)
        print(f"Đã ghi trace: {args.trace}", file=out)
    return EXIT_CODES[result.status]


def main() -> None:
    # Windows terminals and redirected output can default to cp1252, which
    # cannot represent Vietnamese summaries and setup errors.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    sys.exit(run())


if __name__ == "__main__":
    main()
