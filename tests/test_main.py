"""Tests entry point CLI (src/main.py) - owner: TV4.

Solver được tiêm là BruteForceSolver vì DPLL của TV3 chưa có; encoder là fake hoặc
CNFEncoder thật của TV1 tùy test.
"""
import io
import json
import pathlib
from dataclasses import replace

import pytest

import src.main as main_module
from src.contracts.enums import Status
from src.contracts.models import Clue
from src.main import EXIT_SETUP_ERROR, run
from tests.fakes import (
    PUZZLE_A, PUZZLE_B, PUZZLE_STUCK, PUZZLE_UNIQUE_STUCK,
    BruteForceSolver, FakeEncoder, write_puzzle,
)

REAL_PUZZLE = pathlib.Path(__file__).resolve().parents[1] / "data" / "puzzles" / "puzzle_01.json"


def cli(argv, encoder=FakeEncoder, solver=BruteForceSolver):
    out = io.StringIO()
    code = run(argv, solver_factory=solver, encoder_factory=encoder, out=out)
    return code, out.getvalue()


def test_solves_a_puzzle_and_exits_zero(tmp_path):
    path = write_puzzle(PUZZLE_A, tmp_path / "a.json")
    code, text = cli([path])
    assert code == 0
    assert "tiny_a (3x3)  mode=step" in text and "SOLVED (9/9" in text
    assert " 1. B1 = INNOCENT  (mở CL_B1)" in text
    assert text.count(" = ") == 8                        # 8 verdict, không có ô nào bị bỏ sót


def test_agent_and_verifier_get_separate_solvers_so_metrics_do_not_mix(tmp_path):
    created = []

    def factory():
        created.append(BruteForceSolver())
        return created[-1]

    out = io.StringIO()
    code = run([write_puzzle(PUZZLE_A, tmp_path / "a.json")],
               solver_factory=factory, encoder_factory=FakeEncoder, out=out)
    verifier_solver, agent_solver, validation_solver = created
    assert validation_solver.call_count == 2
    assert code == 0 and verifier_solver is not agent_solver
    assert verifier_solver.call_count > 0 and agent_solver.call_count > 0
    assert (f"SAT call agent={agent_solver.call_count} "
            f"verifier={verifier_solver.call_count}") in out.getvalue()


def test_works_with_real_encoder_and_real_puzzle_file():
    assert REAL_PUZZLE.exists()
    code, text = cli([str(REAL_PUZZLE)], encoder=main_module.CNFEncoder)
    assert code == 0 and "puzzle_01" in text and "SOLVED" in text


@pytest.mark.parametrize("mode", ["step", "wave"])
def test_both_modes_solve_and_report_their_mode(tmp_path, mode):
    path = write_puzzle(PUZZLE_B, tmp_path / "b.json")
    code, text = cli([path, "--mode", mode])
    assert code == 0 and f"mode={mode}" in text
    if mode == "wave":
        assert "3 wave" in text


def test_nonunique_puzzle_is_rejected_without_check_flag(tmp_path):
    code, text = cli([write_puzzle(PUZZLE_STUCK, tmp_path / "s.json")])
    assert code == EXIT_SETUP_ERROR
    assert "exactly one solution" in text and "STUCK" not in text


def test_false_initial_clue_is_rejected_before_solving(tmp_path):
    bad = Clue("CL_A1", "FACT", {"cell": "A1", "status": "INNOCENT"})   # A1 lật sẵn là CRIMINAL
    puzzle = replace(PUZZLE_A, puzzle_id="bad", clue_of={**PUZZLE_A.clue_of, "A1": bad})
    code, text = cli([write_puzzle(puzzle, tmp_path / "bad.json")])
    assert code == 5 and "PuzzleValidationError" in text


def test_false_hidden_solution_is_rejected_before_solving(tmp_path):
    sol = {**PUZZLE_A.solution, "B1": Status.CRIMINAL}                 # clue chứng minh B1 INNOCENT
    puzzle = replace(PUZZLE_A, puzzle_id="bad_hidden", solution=sol)
    code, text = cli([write_puzzle(puzzle, tmp_path / "h.json")])
    assert code == 5 and "PuzzleValidationError" in text


def test_trace_file_is_written_as_valid_json(tmp_path):
    path = write_puzzle(PUZZLE_A, tmp_path / "a.json")
    trace = tmp_path / "out" / "trace.json"
    code, text = cli([path, "--trace", str(trace)])
    data = json.loads(trace.read_text(encoding="utf-8"))
    assert code == 0 and data["status"] == "SOLVED" and len(data["steps"]) == 8
    assert f"Đã ghi trace: {trace}" in text


def test_check_reports_unique_and_sequential_from_one_run(tmp_path, monkeypatch):
    from unittest.mock import Mock

    check = Mock(side_effect=main_module.PuzzleValidator.check_uniqueness)
    solve = Mock(side_effect=main_module.AutoSolveController.run)
    monkeypatch.setattr(main_module.PuzzleValidator, "check_uniqueness", lambda self, *args: check(self, *args))
    monkeypatch.setattr(main_module.AutoSolveController, "run", lambda self: solve(self))
    trace = tmp_path / "trace.json"
    code, text = cli([write_puzzle(PUZZLE_A, tmp_path / "a.json"), "--check", "--trace", str(trace)])
    assert code == 0
    assert "Kiểm định: unique=True sequentially_solvable=True" in text
    assert check.call_count == solve.call_count == 1
    assert json.loads(trace.read_text(encoding="utf-8"))["status"] == "SOLVED"


def test_check_flags_unique_but_stuck_puzzle(tmp_path):
    code, text = cli([write_puzzle(PUZZLE_UNIQUE_STUCK, tmp_path / "u.json"), "--check"])
    assert "unique=True sequentially_solvable=False" in text
    assert code == 1                                    # rồi giải thật cũng kẹt


# ------------------------------------------------------------ lỗi cài đặt
def test_missing_puzzle_file_is_a_setup_error(tmp_path):
    code, text = cli([str(tmp_path / "khong_co.json")])
    assert code == EXIT_SETUP_ERROR and "Lỗi puzzle" in text and "SchemaValidationError" in text


def test_no_puzzle_argument_opens_the_gui(monkeypatch):
    seen = {}
    monkeypatch.setattr(main_module, "launch_gui", lambda solver, encoder: seen.update(solver=solver, encoder=encoder) or 0)
    code, _ = cli([])
    assert code == 0 and seen == {"solver": BruteForceSolver, "encoder": FakeEncoder}


def test_invalid_mode_is_rejected_by_argparse():
    with pytest.raises(SystemExit) as exc:
        cli(["x.json", "--mode", "burst"])
    assert exc.value.code == 2


def test_missing_dpll_is_reported_clearly_and_not_replaced_by_another_solver(monkeypatch, tmp_path):
    def import_without_dpll(name):
        class Empty:                                    # module src.sat.dpll nhưng chưa có DPLLSolver
            pass
        return Empty

    monkeypatch.setattr(main_module.importlib, "import_module", import_without_dpll)
    out = io.StringIO()
    code = run([write_puzzle(PUZZLE_A, tmp_path / "a.json")], encoder_factory=FakeEncoder, out=out)
    assert code == EXIT_SETUP_ERROR
    assert "DPLLSolver" in out.getvalue() and "TV3" in out.getvalue()


def test_default_solver_is_loaded_from_src_sat_dpll(monkeypatch):
    class FakeDPLL:
        pass

    class Module:
        DPLLSolver = FakeDPLL

    monkeypatch.setattr(main_module.importlib, "import_module",
                        lambda name: Module if name == "src.sat.dpll" else None)
    assert isinstance(main_module.load_default_solver(), FakeDPLL)


def test_main_exits_with_the_code_returned_by_run(monkeypatch):
    monkeypatch.setattr(main_module, "run", lambda: 7)
    with pytest.raises(SystemExit) as exc:
        main_module.main()
    assert exc.value.code == 7


def test_production_code_does_not_import_test_fakes():
    source = pathlib.Path(main_module.__file__).read_text(encoding="utf-8")
    assert "tests" not in [line.split()[1].split(".")[0] for line in source.splitlines()
                           if line.startswith(("import ", "from "))]
