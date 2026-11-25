"""Tests GameBackendAdapter (src/gui/adapter.py) - owner: TV3.

Engine, Agent, verifier, DPLL và encoder đều là bản thật; không dùng mock. Kiểm tra quan trọng nhất:
Auto Solve từng bước qua adapter cho đúng dãy bước của AutoSolveController.run() trên mọi puzzle.
"""
import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from src.contracts.enums import SATStatus, Status, VerdictOutcome  # noqa: E402
from src.contracts.errors import InvalidActionError, PuzzleValidationError, SchemaValidationError  # noqa: E402
from src.game.loader import load_puzzle  # noqa: E402
from src.gui.adapter import GameBackendAdapter  # noqa: E402
from src.gui.backend import AutoStatus  # noqa: E402
from src.logic.kb_builder import CNFEncoder  # noqa: E402
from src.agent.uniqueness import PuzzleValidator  # noqa: E402
from src.main import load_default_solver, make_controller, make_session  # noqa: E402

DATA = Path(__file__).resolve().parents[1] / "data" / "puzzles"
FIXTURES = Path(__file__).resolve().parent / "fixtures"
SOLVABLE = ["puzzle_01", "puzzle_02", "puzzle_03", "puzzle_04", "puzzle_05", "puzzle_06"]
STUCK = ["puzzle_07_unsolvable"]  # Unique, but not sequentially solvable.
DEMO = ["demo_3x3", "demo_4x4", "demo_stuck_3x3", "gui_5x5_a", "gui_5x5_b"]  # fixtures của GUI (5x5 dự phòng cho bộ của TV2)


def make_adapter(puzzle_dir=DATA, validator=True) -> GameBackendAdapter:
    engine, agent, verifier = make_session(load_default_solver)
    v = PuzzleValidator(CNFEncoder, load_default_solver()) if validator else None
    return GameBackendAdapter(engine, agent, verifier, CNFEncoder, load_puzzle, v, puzzle_dir)


@pytest.mark.parametrize("name,message", [
    ("demo_error_01_multiple_solutions", "exactly one solution"),
    ("demo_error_02_false_clue", "false under the stored solution"),
])
def test_demo_errors_are_listed_but_rejected_without_replacing_game(name, message):
    backend = make_adapter(validator=False)
    infos = backend.puzzles()
    assert len(infos) == 8
    info = next(info for info in infos if info.puzzle_id == name)
    assert not info.error  # Schema passes, so the user can click Open.
    before = backend.load(str(DATA / "puzzle_01.json"))
    with pytest.raises(PuzzleValidationError, match=message):
        backend.load(info.path)
    assert backend._engine.get_public_state() == before


def drive(be: GameBackendAdapter, path: str):
    be.load(path)
    steps, status = [], None
    for _ in range(100):
        r = be.auto_step()
        status = r.status
        if r.step:
            steps.append((r.step.cell_id, r.step.verdict, r.step.new_clue_id))
        if status != AutoStatus.RUNNING:
            return steps, status, r
    raise AssertionError("auto_step không dừng")


@pytest.mark.parametrize("name", SOLVABLE + STUCK + DEMO)
def test_auto_step_matches_controller_run(name):
    path = str((FIXTURES if name in DEMO + STUCK else DATA) / f"{name}.json")
    ref = make_controller(path, "step", load_default_solver).run()
    steps, status, last = drive(make_adapter(validator=False), path)
    assert status.value == ref.status.value
    assert steps == [(s.cell_id, s.verdict, s.newly_revealed_clue_id) for s in ref.steps]
    assert (status == AutoStatus.STUCK) == (ref.status.value == "STUCK")
    if status == AutoStatus.STUCK:
        assert "STUCK" in last.check.conclusion and last.check.rows[0].cell_id is None


def test_trace_accumulates_and_restart_resets():
    be = make_adapter()
    steps, _, _ = drive(be, str(DATA / "puzzle_01.json"))
    assert [(t.cell_id, t.verdict, t.new_clue_id) for t in be.trace()] == steps
    assert be.trace()[0].step == 1 and be.trace()[1].active_clue_ids  # clue đang dùng trước bước đó
    be.restart()
    assert be.trace() == []


def test_hint_and_verdict_outcomes_and_query_rows():
    be = make_adapter()
    be.load(str(DATA / "puzzle_01.json"))
    h = be.hint()
    assert h and h.related_clue_ids and h.check.rows[0].cell_id is None
    # truy vấn quyết định: giả thiết ngược với verdict là UNSAT (assume INNOCENT chứng minh CRIMINAL)
    opposite = Status.INNOCENT if h.verdict == Status.CRIMINAL else Status.CRIMINAL
    assert any(r.cell_id == h.cell_id and r.assume == opposite and r.result == SATStatus.UNSAT for r in h.check.rows)
    before = be.restart()
    wrong = be.submit_verdict(h.cell_id, opposite)
    assert wrong.outcome == VerdictOutcome.CONTRADICTED and wrong.state == before and wrong.revealed_clue is None
    assert be.trace() == []  # verdict bị bác không thành bước
    unknown = next(c.cell_id for c in before.characters if not c.revealed and c.cell_id != h.cell_id
                   and be.submit_verdict(c.cell_id, Status.CRIMINAL).outcome == VerdictOutcome.NOT_PROVABLE)
    assert unknown
    ok = be.submit_verdict(h.cell_id, h.verdict)
    assert ok.outcome == VerdictOutcome.ACCEPTED and ok.revealed_clue and be.trace()[0].cell_id == h.cell_id
    with pytest.raises(InvalidActionError):
        be.submit_verdict(h.cell_id, h.verdict)  # ô đã giải: lỗi, GUI không được gửi


def test_hint_is_none_when_stuck():
    be = make_adapter()
    drive(be, str(FIXTURES / "demo_stuck_3x3.json"))
    assert be.hint() is None


def test_kb_stats_counts_variables_and_clauses():
    be = make_adapter()
    state = be.load(str(DATA / "puzzle_04.json"))
    kb = be.kb_stats()
    assert kb.primary_vars == state.size ** 2 == 16 and kb.aux_vars >= 0 and kb.clauses > 0


def test_puzzles_lists_files_and_load_rejects_bad_or_ambiguous(tmp_path):
    (tmp_path / "bad.json").write_text("{}", encoding="utf-8")
    (tmp_path / "ok.json").write_text((DATA / "puzzle_01.json").read_text(encoding="utf-8"), encoding="utf-8")
    infos = {i.puzzle_id: i for i in make_adapter(tmp_path).puzzles()}
    assert infos["puzzle_01"].size == 3 and infos["puzzle_01"].characters == 9 and not infos["puzzle_01"].error
    assert infos["bad"].error and infos["bad"].error_kind == "SchemaValidationError"
    be = make_adapter()
    with pytest.raises(PuzzleValidationError):
        be.load(str(FIXTURES / "puzzle_08_notunique.json"))
    with pytest.raises(SchemaValidationError):
        be.load(str(tmp_path / "bad.json"))


def test_5x5_fixture_is_unique_solvable_and_fits_the_gui():
    from PySide6.QtWidgets import QApplication

    path = str(FIXTURES / "gui_5x5_a.json")
    be = make_adapter()
    steps, status, _ = drive(be, path)  # load() cũng kiểm duy nhất nghiệm
    assert status == AutoStatus.SOLVED and len(steps) == 25 - 2

    from src.gui.app import MainWindow, create_app
    create_app()
    w = MainWindow(be)
    w.resize(1280, 780)
    w.show()
    w.open_puzzle(path)
    QApplication.processEvents()
    board = w.game.board
    assert board.size_n == 5
    bounds = board.rect()
    assert all(bounds.contains(board._card_rect(i).toRect()) for i in range(25))  # 5x5 vừa cửa sổ tối thiểu
    w.close()


def test_notes_keep_every_query_check_and_trace_links_to_them(monkeypatch):
    from PySide6.QtWidgets import QPushButton
    from src.gui.app import MainWindow, create_app
    import src.gui.screens.game as G

    monkeypatch.setattr(G, "show_result", lambda *a, **k: "close")
    create_app()
    w = MainWindow(make_adapter())
    w.resize(1280, 780)
    w.show()
    w.open_puzzle(str(DATA / "puzzle_04.json"))
    g = w.game
    for _ in range(3):
        g._auto_tick()
    assert [t.split(" · ")[0] for t, _ in g.notes.history] == ["Bước #1", "Bước #2", "Bước #3"]  # không bị ghi đè
    g.notes.setVisible(True)
    g.notes.show_tab("trace")
    links = [b for b in g.notes.findChildren(QPushButton) if b.text().startswith("Xem truy vấn")]
    assert len(links) == 3
    links[0].click()  # bước 1: mở lại các truy vấn của nó
    assert g.notes.tab == "queries" and 0 in g.notes._open
    g._fresh(g.backend.restart())
    assert g.notes.history == [] and g.notes.check is None
    w.close()
