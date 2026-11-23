"""Tests - owner: TV3. GUI chạy offscreen trên MockBackend."""
import json
import os
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from src.contracts.enums import SATStatus, Status, VerdictOutcome  # noqa: E402
from src.contracts.errors import InvalidActionError, PuzzleValidationError, SchemaValidationError  # noqa: E402
from src.contracts.models import Clue, SolverStats  # noqa: E402
from src.gui.backend import AutoStatus, Check, QueryRow  # noqa: E402
from src.gui.clue_text import clue_focus, clue_text, region_cells  # noqa: E402
from src.gui.explain import conclusion_for  # noqa: E402
from src.mock.mock_backend import DEFAULT_DIR, MockBackend  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"  # puzzle demo cho MockBackend; data/puzzles chỉ giữ bộ puzzle thật của TV2
P = {n: str(FIXTURES / f"{n}.json") for n in ("demo_3x3", "demo_4x4", "demo_stuck_3x3")}
ROW1 = {"type": "ROW", "index": 1}


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path, monkeypatch):
    """Cài đặt người chơi ghi vào file ini tạm (không đụng cài đặt thật) và tắt âm thanh cho mọi test."""
    from PySide6.QtCore import QSettings
    from src.gui import settings, sound
    monkeypatch.setattr(settings, "_store", QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat))
    settings.set("sound", False)

    class Mute:  # test bật âm thanh cũng không được tạo QSoundEffect thật: không có thiết bị âm thanh thì event loop chạy tiếp sẽ abort tiến trình
        def setVolume(self, v): pass
        def play(self): pass
    monkeypatch.setattr(sound, "_make", lambda name: Mute())
    monkeypatch.setattr(sound, "_fx", {})


# --- clue_text ---------------------------------------------------------------------------------
CLUES = [
    ("FACT", {"cell": "B1", "status": "CRIMINAL"}, "B1 là Tội phạm"),
    ("SAME", {"cells": ["A1", "B2"]}, "A1 và B2 cùng trạng thái"),
    ("DIFFERENT", {"cells": ["A1", "B2"]}, "A1 và B2 khác trạng thái"),
    ("EXACTLY", {"k": 1, "region": ROW1}, "Hàng 1 có đúng 1 tội phạm"),
    ("AT_LEAST", {"k": 2, "region": {"type": "COLUMN", "index": "C"}}, "Cột C có ít nhất 2 tội phạm"),
    ("AT_MOST", {"k": 0, "region": {"type": "NEIGHBORS", "cell": "B2"}}, "Các ô quanh B2 có nhiều nhất 0 tội phạm"),
    ("PARITY", {"parity": "ODD", "region": {"type": "EXPLICIT", "cells": ["A1", "C3"]}}, "Số tội phạm ở nhóm A1, C3 là số lẻ"),
    ("COUNT_COMPARE", {"left_region": ROW1, "operator": "GE", "right_region": {"type": "COLUMN", "index": "A"}},
     "Số tội phạm ở hàng 1 không ít hơn số tội phạm ở cột A"),
    ("FLAVOR", {"text": "Mochi thích trà"}, "Mochi thích trà"),
]


@pytest.mark.parametrize("typ,params,text", CLUES)
def test_clue_text_covers_every_clue_type(typ, params, text):
    assert clue_text(Clue("CL01", typ, params)) == text


def test_region_cells_row_major_and_focus():
    assert region_cells({"type": "NEIGHBORS", "cell": "A1"}, 3) == ["B1", "A2", "B2"]
    f = clue_focus(Clue("C", "COUNT_COMPARE", CLUES[7][1]), 3)
    assert f.cells_a == {"A1", "B1", "C1"} and f.cells_b == {"A1", "A2", "A3"}
    assert f.rows_a == {1} and f.cols_b == {"A"}


def test_conclusion_for_each_outcome():
    s = SolverStats()
    kb = QueryRow(None, None, SATStatus.SAT, s)
    row = lambda assume, res: QueryRow("B1", assume, res, s)  # noqa: E731
    crim = conclusion_for(Check("B1", (kb, row(Status.INNOCENT, SATStatus.UNSAT))))
    assert "KB ∧ ¬B1 = UNSAT" in crim and "Tội phạm" in crim
    inno = conclusion_for(Check("B1", (kb, row(Status.INNOCENT, SATStatus.SAT), row(Status.CRIMINAL, SATStatus.UNSAT))))
    assert "KB ∧ B1 = UNSAT" in inno and "Vô tội" in inno
    both = conclusion_for(Check("B1", (kb, row(Status.INNOCENT, SATStatus.SAT), row(Status.CRIMINAL, SATStatus.SAT))))
    assert "NOT_PROVABLE" in both
    bad = conclusion_for(Check("B1", (QueryRow(None, None, SATStatus.UNSAT, s),)))
    assert "INCONSISTENT" in bad


# --- MockBackend -------------------------------------------------------------------------------
def run_auto(b):
    while (r := b.auto_step()).status == AutoStatus.RUNNING:
        pass
    return r


def test_public_state_hides_unrevealed_cells():
    st = MockBackend().load(P["demo_4x4"])
    assert len(st.characters) == 16 and st.step == 0
    for c in st.characters:
        assert c.revealed == (c.status != Status.UNKNOWN) == (c.clue is not None)
    assert len(st.revealed_clues) == sum(c.revealed for c in st.characters) == 2


@pytest.mark.parametrize("name,final", [("demo_3x3", AutoStatus.SOLVED), ("demo_4x4", AutoStatus.SOLVED),
                                        ("demo_stuck_3x3", AutoStatus.STUCK)])
def test_auto_solve_reaches_expected_end_state(name, final):
    b = MockBackend()
    b.load(P[name])
    r = run_auto(b)
    assert r.status == final
    assert (all(c.revealed for c in r.state.characters)) == (final == AutoStatus.SOLVED)
    assert len(b.trace()) == r.state.step


def test_rejected_verdicts_do_not_change_state():
    b = MockBackend()
    b.load(P["demo_stuck_3x3"])
    run_auto(b)
    before = b.hint(), b.kb_stats(), b.auto_step().state
    cell = next(c.cell_id for c in before[2].characters if not c.revealed)
    for v in (Status.INNOCENT, Status.CRIMINAL):
        r = b.submit_verdict(cell, v)
        assert r.outcome == VerdictOutcome.NOT_PROVABLE and r.state == before[2]
    assert before[0] is None


def test_contradicted_and_invalid_actions():
    b = MockBackend()
    st = b.load(P["demo_3x3"])
    h = b.hint()
    wrong = Status.INNOCENT if h.verdict == Status.CRIMINAL else Status.CRIMINAL
    r = b.submit_verdict(h.cell_id, wrong)
    assert r.outcome == VerdictOutcome.CONTRADICTED and r.state == st and r.revealed_clue is None
    ok = b.submit_verdict(h.cell_id, h.verdict)
    assert ok.outcome == VerdictOutcome.ACCEPTED and ok.revealed_clue and ok.state.step == 1
    with pytest.raises(InvalidActionError):
        b.submit_verdict(h.cell_id, h.verdict)  # đã lật
    with pytest.raises(InvalidActionError):
        b.submit_verdict("Z9", Status.INNOCENT)


def test_restart_restores_initial_state():
    b = MockBackend()
    st = b.load(P["demo_3x3"])
    run_auto(b)
    assert b.restart() == st and b.trace() == []


def test_load_rejects_bad_files(tmp_path):
    good = json.loads(Path(P["demo_3x3"]).read_text(encoding="utf-8"))
    b = MockBackend(tmp_path)
    cases = {
        "not_json.json": ("{oops", SchemaValidationError),
        "missing.json": (json.dumps({k: v for k, v in good.items() if k != "clues"}), SchemaValidationError),
        "dup_cell.json": (json.dumps({**good, "characters": good["characters"][:-1] + [good["characters"][0]]}), SchemaValidationError),
        "ambiguous.json": (json.dumps({**good, "clues": [dict(c, type="FLAVOR", text="x") for c in good["clues"]]}), PuzzleValidationError),
    }
    for name, (text, exc) in cases.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
        with pytest.raises(exc):
            b.load(str(tmp_path / name))
    infos = {Path(i.path).name: i for i in b.puzzles()}
    assert infos["not_json.json"].error and infos["missing.json"].error


# --- GUI ---------------------------------------------------------------------------------------
@pytest.fixture
def window(monkeypatch):
    from src.gui import app as app_mod
    from src.gui.screens import game as game_page

    qapp = app_mod.create_app()
    monkeypatch.setattr(app_mod.T, "reduced_motion", lambda: True)  # mặc định bỏ animation cho test xác định; test chuyển động tự bật lại
    seen = {"result": [], "error": []}
    monkeypatch.setattr(game_page, "show_result", lambda parent, s: seen["result"].append(s) or "close")
    monkeypatch.setattr(game_page, "confirm", lambda *a, **k: True)
    seen["pause"] = []

    def fake_pause(*a, on_home=None):
        seen["pause"].append(a)
        choice = seen.get("pause_choice", "resume")
        if choice == "home" and on_home:
            on_home()
        return choice
    monkeypatch.setattr(game_page, "show_pause", fake_pause)
    monkeypatch.setattr(app_mod, "show_error", lambda parent, exc, title="": seen["error"].append(exc))
    w = app_mod.MainWindow(MockBackend())
    w.seen = seen
    w.show()
    qapp.processEvents()
    yield w
    w.close()


def test_pages_and_navigation(window, monkeypatch):
    from src.gui import app as app_mod
    s = window.stack
    assert s.currentWidget() is window.home and not window.home.resume_btn.isVisible()
    shown = []
    monkeypatch.setattr(app_mod, "show_rules", lambda parent: shown.append("rules"))
    window.home.rules.emit()
    assert shown == ["rules"] and s.currentWidget() is window.home  # Cách chơi là hộp nổi, không đổi trang
    monkeypatch.setattr(app_mod, "pick_puzzle", lambda parent, backend: P["demo_4x4"])
    window.home.play.emit()
    assert s.currentWidget() is window.game
    window.game.goHome.emit()
    assert window.home.resume_btn.isVisible()  # có ván đang chơi -> hiện Tiếp tục
    monkeypatch.setattr(app_mod, "pick_puzzle", lambda parent, backend: None)
    window.game.goPicker.emit()  # hủy hộp Mở puzzle: không đổi gì
    assert s.currentWidget() is window.home


def test_open_puzzle_dialog_lists_files_with_checks_and_disables_bad(window, tmp_path):
    from src.gui.screens.picker import OpenPuzzleDialog, checks_for
    (tmp_path / "broken.json").write_text("{", encoding="utf-8")
    be = MockBackend(tmp_path)
    for name in ("demo_3x3", "demo_4x4"):
        (tmp_path / f"{name}.json").write_text((FIXTURES / f"{name}.json").read_text(encoding="utf-8"), encoding="utf-8")
    d = OpenPuzzleDialog(window, be)
    assert [Path(i.path).name for i in d.infos] == ["broken.json", "demo_3x3.json", "demo_4x4.json"]
    assert d.index == 1 and d.open_btn.isEnabled()           # chọn sẵn file hợp lệ đầu tiên
    assert d.infos[1].clues == 9
    d.select(0)
    assert not d.open_btn.isEnabled()                        # file lỗi: không cho mở
    checks = checks_for(d.infos[0])
    assert checks[0][2] is False and checks[0][0] == "SchemaValidationError" and checks[1][2] is None
    d.select(2)
    d._open()
    assert d.path == d.infos[2].path


def test_rules_dialog_builds(window):
    from src.gui.screens.rules import RulesDialog
    d = RulesDialog(window)
    assert d.findChildren(type(d.panel))  # dựng được, có thẻ chính


def test_bad_puzzle_shows_error_and_stays_put(window):
    window.open_puzzle(str(DEFAULT_DIR / "missing.json"))
    assert isinstance(window.seen["error"][0], SchemaValidationError)
    assert window.stack.currentWidget() is window.home


def test_manual_flow_hint_verdict_and_rejection(window):
    window.open_puzzle(P["demo_3x3"])
    g = window.game
    g.do_hint()
    g.do_hint()  # Hint có hai bước: lần đầu khoanh manh mối, lần hai mới chỉ ô
    h = g.backend.hint()
    assert g.board.hint[0] == h.cell_id and g.status == AutoStatus.IDLE
    g.select(h.cell_id)
    wrong = Status.INNOCENT if h.verdict == Status.CRIMINAL else Status.CRIMINAL
    g.submit(wrong)
    assert g.bar.chip.text() == "CONTRADICTED" and g.state.step == 0
    g.submit(h.verdict)
    assert g.bar.chip.text() == "ACCEPTED" and g.state.step == 1 and g.hud.step_label.text() == "Bước 1"
    g.select(None)  # sau ACCEPTED thẻ vừa lật vẫn đang chọn; bấm lại sẽ bỏ chọn, nên bỏ chọn trước rồi chọn thẻ đã lật
    g.select(next(c.cell_id for c in g.state.characters if c.revealed))
    assert g.dock.pages.currentIndex() == 2 and g.focus_ids  # ô đã lật: hiện manh mối + tô vùng


def test_real_team_backend_manual_and_auto_flow(window):
    """TV5: exercise the actual GUI with the team's Engine/Agent/DPLL."""
    from tests.test_adapter import make_adapter, DATA

    backend = make_adapter()
    assert backend.is_mock is False
    window.backend = window.game.backend = backend
    window.open_puzzle(str(DATA / "puzzle_01.json"))
    game = window.game
    hint = backend.hint()
    assert hint is not None
    game.do_hint()
    game.do_hint()
    game.select(hint.cell_id)
    before = game.state
    opposite = Status.INNOCENT if hint.verdict == Status.CRIMINAL else Status.CRIMINAL
    game.submit(opposite)
    assert game.bar.chip.text() == "CONTRADICTED"
    assert game.state == before
    game.submit(hint.verdict)
    assert game.bar.chip.text() == "ACCEPTED" and game.state.step == 1
    game.toggle_auto()
    game.timer.stop()
    for _ in range(game.state.size ** 2):
        if game.status != AutoStatus.RUNNING:
            break
        game._auto_tick()
    assert game.status == AutoStatus.SOLVED
    assert all(c.revealed for c in game.state.characters)
    assert backend.trace()


def test_auto_solve_to_solved_shows_result(window):
    window.open_puzzle(P["demo_3x3"])
    g = window.game
    g.toggle_auto()
    assert g.status in (AutoStatus.RUNNING, AutoStatus.SOLVED) and g.notes.isVisible()
    for _ in range(20):
        if g.status != AutoStatus.RUNNING:
            break
        g._auto_tick()
    assert g.status == AutoStatus.SOLVED and g.bar.chip.text() == "SOLVED"
    g._show_result()
    s = window.seen["result"][0]
    assert s.steps == 7 and s.queries >= s.steps and not g.actions.hint_btn.isEnabled()


def test_auto_solve_stuck_and_stop(window):
    window.open_puzzle(P["demo_stuck_3x3"])
    g = window.game
    g.toggle_auto()
    for _ in range(20):
        if g.status != AutoStatus.RUNNING:
            break
        g._auto_tick()
    assert g.status == AutoStatus.STUCK and g.bar.chip.text() == "STUCK" and not g.timer.isActive()
    assert g._revealed() < len(g.state.characters)
    g.restart()
    assert g.state.step == 0 and g.status == AutoStatus.IDLE


def test_board_scales_to_grid_size_and_handles_click(window):
    window.open_puzzle(P["demo_4x4"])
    g = window.game
    window.resize(1440, 900)
    g.board.resize(700, 700)
    clicked = []
    g.board.cellClicked.connect(clicked.append)
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    r = g.board._card_rect(5)
    QTest.mouseClick(g.board, Qt.MouseButton.LeftButton, pos=QPoint(int(r.center().x()), int(r.center().y())))
    assert clicked == ["B2"]
    assert g.board._scale()[0] <= 1.2


def test_design_geometry_feedback_bar_card_strip_and_hint_pulse(window):
    window.open_puzzle(P["demo_4x4"])
    g = window.game
    assert g.bar.height() == 52 and g.bar.maximumWidth() == 540  # design: 540 x 52
    c = g.board.cards[0]
    from src.gui.components.board import _status_colors
    assert _status_colors(c)[2:] == ("Chưa lật", "Manh mối đang ẩn")
    rev = next(x for x in g.board.cards if x.revealed)
    assert _status_colors(rev)[3] == next(p.clue.type for p in g.state.characters if p.cell_id == rev.cell_id)
    g.board._reduce_motion = False
    g.board.set_hint("A2", "Gợi ý: Vô tội")
    assert g.board._pulse_anim.state() == g.board._pulse_anim.State.Running
    g.board.set_hint(None)
    assert g.board._pulse_anim.state() != g.board._pulse_anim.State.Running and g.board._pulse == 1.0


def test_escape_deselects_then_opens_pause_menu(window):
    window.open_puzzle(P["demo_3x3"])
    g = window.game
    g.select("A1")
    g._escape()
    assert g.selected is None and not window.seen["pause"]
    g._escape()
    assert len(window.seen["pause"]) == 1
    window.seen["pause_choice"] = "home"
    got = []
    g.goHome.connect(lambda: got.append(1))
    g.open_pause()
    assert got == [1]


def test_notes_toggle_resizes_right_slot_so_board_recentres(window):
    window.open_puzzle(P["demo_4x4"])
    g = window.game
    assert g.slot.width() == 264
    g.toggle_notes()
    assert g.slot.width() == 380 and g.notes.isVisible()


def test_clicking_selected_card_again_undoes_selection_and_highlights(window):
    window.open_puzzle(P["demo_4x4"])
    g = window.game
    cell = next(c.cell_id for c in g.state.characters if c.revealed)
    g.select(cell)
    assert g.selected == cell and g.focus_ids
    g.select(cell)                                   # bấm lại cùng thẻ (thẻ đã lật, có manh mối)
    assert g.selected is None and not g.focus_ids and not g.board.selected
    hidden = next(c.cell_id for c in g.state.characters if not c.revealed)
    g.select(hidden); g.select(hidden)               # thẻ chưa lật cũng bỏ chọn được
    assert g.selected is None


def test_notes_queries_have_one_conclusion_and_rules_accordion_starts_closed(window):
    from PySide6.QtWidgets import QLabel
    window.open_puzzle(P["demo_4x4"])
    g = window.game
    g.toggle_notes()
    g.notes.show_tab("queries")
    g.do_hint()
    g.do_hint()  # truy vấn của Hint chỉ ghi vào Sổ suy luận ở bước 2
    from PySide6.QtTest import QTest
    QTest.qWait(50)  # widget con mới chỉ hiện sau khi layout chạy ở vòng sự kiện kế tiếp
    texts = lambda: [lb.text() for lb in g.notes.content.findChildren(QLabel) if not lb.isHidden() and lb.isVisibleTo(g.notes.content)]  # noqa: E731  (bỏ widget cũ đã hide, chờ deleteLater)
    assert not any("Kết luận:" in t for t in texts())            # không còn dòng kết luận lặp ở đầu
    assert sum("⇒" in t for t in texts()) == 1                   # đúng một thẻ kết luận
    assert not any("C1 = True" in t for t in texts())            # quy tắc đóng mặc định
    g.notes._toggle_rules()
    QTest.qWait(50)
    assert any("C1 = True" in t for t in texts())


def test_snapshot_is_transparent_and_notes_toggle_freezes_board_then_restores(animated):
    from PySide6.QtTest import QTest
    from src.gui import motion
    from src.gui.components.dialogs import Modal
    d = Modal(animated, 300)
    d.resize(600, 400)
    assert motion.snapshot(d.stage).toImage().pixelColor(2, 2).alpha() == 0  # grab() sẽ cho nền kem đục (gây nháy trắng)
    animated.open_puzzle(P["demo_4x4"])
    g = animated.game
    g.toggle_notes()
    assert g.board._frozen is not None and g.notes.graphicsEffect() is None  # đang chạy: bàn dán ảnh, bỏ bóng
    QTest.qWait(500)
    assert g.board._frozen is None and g.notes.graphicsEffect() is not None  # xong: vẽ thật, bóng trở lại


def test_pill_buttons_paint_full_pill_and_home_menu_keys(window, monkeypatch):
    from PySide6.QtGui import QImage
    from src.gui.components import button
    b = button("Hint", "amber", "bulb")
    b.resize(160, 56)
    img = QImage(160, 56, QImage.Format.Format_ARGB32)
    b.render(img)  # nền là màu cửa sổ (cream)
    assert img.pixelColor(80, 20).name() == "#e8a93b"      # mặt nút
    assert img.pixelColor(80, 54).name() == "#a8731a"      # gờ dưới, đủ viên thuốc
    assert img.pixelColor(1, 1).name() == "#fff8e8" and img.pixelColor(1, 54).name() == "#fff8e8"  # góc ngoài không bị tô
    h = window.home
    assert [x.isVisibleTo(h) for x in h.buttons] == [False, True, True, True, True]
    window.open_puzzle(P["demo_4x4"])
    window.show_home()
    assert h.resume_btn.isVisibleTo(h) and "demo_4x4" in h.status.text() and "2/16" in h.status.text()
    monkeypatch.setattr("src.gui.app.show_quit", lambda parent, game: False)
    h.quit.emit()
    assert window.isVisible()  # "Ở lại"


def test_selecting_cards_never_creates_top_level_windows(window):
    """Lỗi cũ: clear() gọi setParent(None) nên mỗi widget bị gỡ thành cửa sổ native thoáng qua (nhấp nháy trên Windows)."""
    from PySide6.QtCore import QEvent, QObject
    from PySide6.QtWidgets import QApplication

    window.open_puzzle(P["demo_4x4"])
    g = window.game
    g.toggle_notes()
    popped = []

    class Spy(QObject):
        def eventFilter(self, obj, ev):
            if ev.type() == QEvent.Type.Show and getattr(obj, "isWindow", lambda: False)() and obj is not window:
                popped.append(type(obj).__name__)
            return False

    spy = Spy()
    QApplication.instance().installEventFilter(spy)
    try:
        for c in g.state.characters:
            g.select(c.cell_id)
        g.do_hint()
        g.select(None)
        QApplication.processEvents()
    finally:
        QApplication.instance().removeEventFilter(spy)
    assert popped == []
    assert all(w.parent() is not None for w in g.clue_panel.findChildren(type(g.clue_panel.rows.itemAt(0).widget())))


def test_clue_list_not_rebuilt_when_only_selection_changes(window):
    window.open_puzzle(P["demo_4x4"])
    g = window.game
    first = g.clue_panel.rows.itemAt(0).widget()
    g.select(next(c.cell_id for c in g.state.characters if c.revealed))
    assert g.clue_panel.rows.itemAt(0).widget() is first


def test_modal_paints_dim_over_whole_window(window):
    from src.gui.components.dialogs import Modal
    d = Modal(window, 300)
    d.resize(600, 400)
    img = d.grab().toImage()
    c = img.pixelColor(5, 5)
    assert c.green() < 160      # nền tối phủ góc ngoài thẻ (cream gốc có green 248)
    assert img.pixelColor(300, 200).name() != c.name()  # thẻ ở giữa khác nền tối


def test_segmented_tabs_switch_without_child_buttons(window, monkeypatch):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from src.gui import motion
    monkeypatch.setattr(motion.T, "reduced_motion", lambda: True)  # nhảy thẳng tới đích, test không phụ thuộc thời gian
    window.open_puzzle(P["demo_4x4"])
    g = window.game
    g.toggle_notes()
    tabs = g.notes.tabs
    assert not tabs.findChildren(type(g.actions.hint_btn))   # một widget tự vẽ, không có nút con sát nhau
    w = tabs._seg_w() + tabs.GAP
    QTest.mouseClick(tabs, Qt.MouseButton.LeftButton, pos=QPoint(int(tabs.PAD + w * 2 + 10), 20))
    assert g.notes.tab == "trace" and tabs.current == 2 and tabs._pos == 2   # thứ tự theo luồng dữ liệu: KB, Truy vấn SAT, Trace
    g.notes.show_tab("kb")
    assert tabs.current == 0 and g.notes.tab == "kb"


def test_tween_respects_reduced_motion(window, monkeypatch):
    from src.gui import motion
    got = []
    monkeypatch.setattr(motion.T, "reduced_motion", lambda: True)
    assert motion.tween(window, 0, 1, 100, got.append, lambda: got.append("done")) is None
    assert got == [1.0, "done"]


@pytest.fixture
def animated(window, monkeypatch):
    from src.gui import motion
    monkeypatch.setattr(motion.T, "reduced_motion", lambda: False)
    return window


def test_crossfade_leaves_ghost_then_removes_it(animated):
    from PySide6.QtTest import QTest
    from src.gui import motion
    animated.open_puzzle(P["demo_3x3"])
    ghosts = lambda: animated.stack.findChildren(motion._Ghost)
    assert animated.stack.currentWidget() is animated.game and len(ghosts()) == 1  # đã ở trang mới, ảnh cũ đang mờ
    QTest.qWait(motion.DUR_SLOW + 150)
    assert not ghosts()


def test_modal_is_in_window_overlay_and_fades(animated):
    from PySide6.QtCore import QTimer
    from PySide6.QtTest import QTest
    from src.gui import motion
    from src.gui.components.dialogs import Modal
    d = Modal(animated, 300)
    assert d.parent() is animated and not d.windowHandle()  # lớp phủ trong cửa sổ, không có cửa sổ cấp cao riêng
    seen = {}

    def mid_open():
        seen["t_open"] = d._t
        d.accept()
        seen["visible_after_accept"] = d.isVisible()  # đang mờ ra, chưa đóng
    QTimer.singleShot(70, mid_open)
    assert d.exec() == QDialog.DialogCode.Accepted
    assert seen["t_open"] < 1 and seen["visible_after_accept"] and not d.isVisible()


def test_modal_blocks_underlying_shortcuts(window):
    from PySide6.QtCore import QTimer
    from PySide6.QtTest import QTest
    from src.gui.components.dialogs import Modal
    window.open_puzzle(P["demo_3x3"])
    d = Modal(window, 300)
    QTimer.singleShot(50, lambda: (QTest.keyClick(window.game, Qt.Key.Key_N), d.reject()))
    d.exec()
    assert not window.game._notes_on  # phím N của màn game bị chặn khi hộp mở


def test_pause_home_switches_page_while_dialog_still_shown(animated):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QPushButton
    from src.gui.components.dialogs import Modal, show_pause
    animated.open_puzzle(P["demo_3x3"])
    order = []
    def click_home():
        dlg = next(w for w in animated.findChildren(Modal) if w.isVisible())
        dlg.finished.connect(lambda _: order.append("closed"))
        next(b for b in dlg.findChildren(QPushButton) if b.text() == "Về menu chính").click()
    QTimer.singleShot(400, click_home)
    show_pause(animated, "demo", 1, 1, 9, on_home=lambda: order.append("home"))
    assert order == ["home", "closed"]


def test_card_flip_runs_only_for_newly_revealed(animated):
    from PySide6.QtTest import QTest
    animated.open_puzzle(P["demo_3x3"])
    b = animated.game.board
    b._reduce_motion = False  # Board đọc cài đặt hệ điều hành lúc khởi tạo
    assert all(c.flip == 1.0 for c in b.cards)  # ván mới nạp: không lật các thẻ mở sẵn
    from dataclasses import replace
    people = list(animated.game.state.characters)
    k = next(i for i, c in enumerate(people) if not c.revealed)
    people[k] = replace(people[k], revealed=True, status=Status.INNOCENT)
    b.update_people(people)
    card = b.cards[k]
    assert card.flip < 1.0
    animation = card.anims["flip"]
    animation.setCurrentTime(animation.duration())
    assert card.flip == 1.0


def test_selecting_revealed_card_shrinks_it_and_dims_unrelated(window):
    window.open_puzzle(P["demo_4x4"])
    g, b = window.game, window.game.board
    cell = next(c.cell_id for c in g.state.characters if c.revealed and c.clue)
    g.select(cell)
    sel = next(c for c in b.cards if c.cell_id == cell)
    rel = b._related()
    assert sel.zoom == 1.0 and sel.dim == 0.0 and sel.lift == 0.0   # thu nhỏ, không nhấc lên, không phủ mờ
    assert any(c.dim == 1.0 for c in b.cards) and all(c.dim == 0.0 for c in b.cards if c.cell_id in rel)
    g.select(None)
    assert all(c.dim == 0.0 and c.zoom == 0.0 for c in b.cards)


def test_motion_is_on_unless_env_opts_out(monkeypatch):
    from src.gui import theme as T
    monkeypatch.delenv("GRIDUCTIVE_REDUCE_MOTION", raising=False)
    assert not T.reduced_motion()   # không đọc cài đặt hiệu ứng của Windows
    monkeypatch.setenv("GRIDUCTIVE_REDUCE_MOTION", "1")
    assert T.reduced_motion()


def test_hover_after_animation_finished_does_not_raise(animated):
    """Lỗi thật: animation hover chạy xong bị Qt xóa, lần rê chuột sau gọi stop() lên đối tượng đã xóa và làm
    Modal.exec() dở dang (lớp phủ vô hình chặn mọi click)."""
    from PySide6.QtTest import QTest
    btn = animated.home.buttons[1]
    btn._hover_to(1.0)
    QTest.qWait(250)
    btn._hover_to(0.0)
    QTest.qWait(250)
    btn._hover_to(1.0)
    assert btn._h >= 0


def test_modal_exec_failure_leaves_no_invisible_overlay(window, monkeypatch):
    from src.gui.components.dialogs import Modal
    d = Modal(window, 300)
    monkeypatch.setattr(d, "_play", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    with pytest.raises(RuntimeError):
        d.exec()
    assert not d.isVisible()


# --- Cài đặt, âm thanh, icon, toàn màn hình ------------------------------------------------------
def test_settings_defaults_types_persist_and_reset(tmp_path):
    from PySide6.QtCore import QSettings
    from src.gui import settings
    assert settings.get("volume") == 70 and settings.get("sound") is False  # fixture tắt âm; mặc định thật là True (DEFAULTS)
    assert settings.DEFAULTS["sound"] is True
    settings.set("volume", 25)
    settings.set("fullscreen", True)
    again = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)  # file ini lưu chữ: đọc lại phải ép đúng kiểu
    settings._store = again
    assert settings.get("volume") == 25 and settings.get("fullscreen") is True
    settings.reset()
    assert settings.get("volume") == 70 and settings.get("fullscreen") is False and settings.get("sound") is True


def test_reduce_motion_setting_turns_off_animations_live(monkeypatch):
    from src.gui import settings, theme as T
    monkeypatch.delenv("GRIDUCTIVE_REDUCE_MOTION", raising=False)
    assert not T.reduced_motion()
    settings.set("reduce_motion", True)
    assert T.reduced_motion()


def test_toggle_widget_click_key_and_silent_setchecked():
    from PySide6.QtTest import QTest
    from src.gui.components import Toggle
    t = Toggle(False)
    got = []
    t.toggled.connect(got.append)
    QTest.mouseClick(t, Qt.MouseButton.LeftButton)
    QTest.keyClick(t, Qt.Key.Key_Space)
    assert got == [True, False]
    t.setChecked(True)                      # từ code: không phát tín hiệu
    assert t.isChecked() and got == [True, False]
    t.setEnabled(False)
    QTest.mouseClick(t, Qt.MouseButton.LeftButton)
    assert t.isChecked() and got == [True, False]  # bị khóa thì bấm không đổi


def test_app_icon_has_many_sizes_and_is_applied(window):
    from src.gui.components.hud import app_icon
    ic = app_icon()
    assert not ic.isNull() and {16, 32, 256} <= {s.width() for s in ic.availableSizes()}
    assert ic.pixmap(32).toImage().pixelColor(16, 16).alpha() > 0 and ic.pixmap(32).toImage().pixelColor(0, 0).alpha() == 0  # đĩa tròn, góc trong suốt
    assert not window.windowIcon().isNull()


def test_fullscreen_toggle_is_remembered(window):
    from src.gui import settings
    window.set_fullscreen(True)
    assert window.isFullScreen() and settings.get("fullscreen") is True
    window.set_fullscreen(False)
    assert not window.isFullScreen() and settings.get("fullscreen") is False


def test_settings_dialog_applies_and_saves_each_change_and_reset(window):
    from src.gui import settings
    from src.gui.screens.settings import SettingsDialog
    window.open_puzzle(P["demo_3x3"])
    d = SettingsDialog(window)
    assert d.volume.value() == 70 and not d.sound.isChecked()  # theo cài đặt hiện tại (fixture tắt âm)
    assert not d.volume.isEnabled()                            # tắt âm thì thanh âm lượng bị khóa
    d.sound.setChecked(True); d.sound.toggled.emit(True)
    assert settings.get("sound") is True and d.volume.isEnabled()
    d.volume.setValue(30)
    assert settings.get("volume") == 30
    d.fullscreen.setChecked(True); d.fullscreen.toggled.emit(True)
    assert window.isFullScreen()
    d.speed.changed.emit("2")
    assert settings.get("auto_speed") == 2 and window.game.timer.interval() == 400 and window.game.actions.speed_btn.text() == "Tốc độ 2×"
    d._reset()
    assert settings.get("volume") == 70 and not window.isFullScreen() and window.game.actions.speed_btn.text() == "Tốc độ 1×"
    assert d.sound.isChecked() and d.volume.isEnabled()


def test_auto_speed_is_remembered_across_new_action_bars(window):
    from src.gui.components import ActionBar
    window.game.actions.set_speed(0)
    assert ActionBar().speed_btn.text() == "Tốc độ 0.5×"


def test_auto_solve_respects_auto_open_notes_setting(window):
    from src.gui import settings
    settings.set("auto_open_notes", False)
    window.open_puzzle(P["demo_3x3"])
    g = window.game
    g.toggle_auto()
    assert not g._notes_on
    g.toggle_auto()  # dừng
    settings.set("auto_open_notes", True)
    g.toggle_auto()
    assert g._notes_on


def test_sound_play_is_gated_by_setting_and_volume(monkeypatch):
    from src.gui import settings, sound
    played = []

    class Fake:
        def setVolume(self, v): played.append(("vol", v))
        def play(self): played.append("play")
    monkeypatch.setattr(sound, "_make", lambda name: Fake())
    monkeypatch.setattr(sound, "_fx", {})
    sound.play("select")
    assert played == []                      # fixture: âm thanh đang tắt
    settings.set("sound", True)
    settings.set("volume", 40)
    sound.play("select")
    assert played == [("vol", 0.4), "play"]
    assert all((sound.DIR / f"{n}.wav").is_file() for n in sound.NAMES)  # đủ file WAV đi kèm


def test_game_plays_sounds_for_select_reject_flip(window, monkeypatch):
    from src.gui import sound
    heard = []
    monkeypatch.setattr(sound, "play", heard.append)
    window.open_puzzle(P["demo_3x3"])
    g = window.game
    h = g.backend.hint()
    g.do_hint()
    g.select(h.cell_id)
    wrong = Status.INNOCENT if h.verdict == Status.CRIMINAL else Status.CRIMINAL
    g.submit(wrong)
    g.submit(h.verdict)
    assert heard == ["hint", "select", "reject", "flip"]
    g.select(g.selected)                     # bấm lại thẻ đang chọn = bỏ chọn, không có tiếng
    assert heard[-1] == "flip"


def test_pause_menu_settings_row_reopens_pause_afterwards(window, monkeypatch):
    from src.gui.screens import game as game_page
    window.open_puzzle(P["demo_3x3"])
    opened = []

    def fake_settings(parent):
        opened.append(parent)
        window.seen["pause_choice"] = "resume"   # thoát vòng lặp ở lần mở menu Tạm dừng kế tiếp
    monkeypatch.setattr(game_page, "show_settings", fake_settings)
    window.seen["pause_choice"] = "settings"
    window.game.open_pause()
    assert len(opened) == 1 and len(window.seen["pause"]) == 2  # Tạm dừng -> Cài đặt -> Tạm dừng lại


def test_home_settings_button_opens_settings_dialog(window, monkeypatch):
    from src.gui import app as app_mod
    shown = []
    monkeypatch.setattr(app_mod, "show_settings", lambda parent: shown.append(parent))
    window.home.settings_btn.click()
    assert shown == [window]


# --- Vai trò trong manh mối (theo game gốc): ô gốc, vùng được nhắc, vế so sánh --------------------
NEIGH = {"type": "NEIGHBORS", "cell": "C1"}


def test_clue_parts_roles_and_html_colors_match_plain_text():
    from src.gui.clue_text import clue_html, clue_parts
    clue = Clue("CL05", "EXACTLY", {"k": 3, "region": NEIGH})
    assert clue_parts(clue) == [("Các ô quanh ", "main"), ("C1", "origin"), (" có đúng 3 tội phạm", "")]
    assert clue_text(clue) == "Các ô quanh C1 có đúng 3 tội phạm"
    colors = {"origin": "#111111", "main": "#222222", "other": "#333333"}
    html = clue_html(clue, colors)
    assert 'color:#111111; font-weight:800;">C1</span>' in html and 'color:#222222' in html and html.endswith("có đúng 3 tội phạm")
    cmp_ = Clue("X", "COUNT_COMPARE", {"left_region": ROW1, "right_region": NEIGH, "operator": "GT"})
    roles = [r for _, r in clue_parts(cmp_)]
    assert roles.count("other") == 1 and roles.count("origin") == 1  # vế phải là "other", tâm của NEIGHBORS luôn là "origin"
    assert "&lt;b&gt;" in clue_html(Clue("F", "FLAVOR", {"text": "<b>"}), colors)  # lời kể không được chèn HTML


def test_focus_origin_is_center_cell_and_not_in_its_own_region():
    f = clue_focus(Clue("CL05", "EXACTLY", {"k": 3, "region": NEIGH}), 4)
    assert f.origin == {"C1"} and "C1" not in f.cells_a and f.cells_a == {"B1", "D1", "B2", "C2", "D2"}
    assert clue_focus(Clue("X", "EXACTLY", {"k": 1, "region": ROW1}), 4).origin == frozenset()
    both = clue_focus(Clue("X", "COUNT_COMPARE", {"left_region": NEIGH, "right_region": {"type": "NEIGHBORS", "cell": "A4"}, "operator": "GT"}), 4)
    assert both.origin == {"C1", "A4"}
    from src.gui.clue_text import clue_mentions, merge_focus
    assert clue_mentions(Clue("CL05", "EXACTLY", {"k": 3, "region": NEIGH}), "C1", 4)  # ô gốc cũng là ô mà clue nhắc tới
    assert merge_focus([f, both]).origin == {"C1", "A4"}


def test_clue_row_color_codes_words_only_while_active(window):
    from src.gui.components.clue_list import ClueRow
    row = ClueRow(Clue("CL05", "EXACTLY", {"k": 3, "region": NEIGH}), False)
    assert "<span" not in row._text.text()
    row.set_active(True)
    assert "<span" in row._text.text() and "C1" in row._text.text()
    row.set_active(False)
    assert "<span" not in row._text.text()


def test_board_marks_origin_cell_blue_and_selected_card_gets_lens_badge(window):
    from PySide6.QtGui import QColor
    from src.gui import theme as T
    from src.gui.clue_text import Focus
    window.open_puzzle(P["demo_4x4"])
    g = window.game
    b = g.board
    b.resize(760, 640)
    window.stack.setCurrentWidget(window.game)
    idx = next(i for i, c in enumerate(b.cards) if c.cell_id == "C1")
    b.set_focus(Focus(cells_a=frozenset({"B1"}), origin=frozenset({"C1"})), set())
    img = b.grab().toImage()
    s, _, _ = b._scale()
    r = b._card_rect(idx)
    px = QColor(img.pixelColor(int(r.left() + 1.5 * s), int(r.center().y())))
    assert px.blue() > px.red() + 40, px.name()         # viền trong 3px của ô gốc là xanh (SKY), không phải amber
    assert T.SKY.lower() == "#3b87c9"
    # huy hiệu kính lúp chỉ có trên thẻ đã lật đang được chọn
    k = next(i for i, c in enumerate(g.state.characters) if c.revealed)
    cell = g.state.characters[k].cell_id
    b.set_focus(Focus(), set())

    def dark_pixels() -> int:
        im = b.grab().toImage()
        rr = b._card_rect(k)
        return sum(1 for x in range(int(rr.right()) - 22, int(rr.right()) + 14) for y in range(int(rr.top()) - 14, int(rr.top()) + 22)
                   if 0 <= x < im.width() and 0 <= y < im.height() and (c := im.pixelColor(x, y)).alpha() > 200 and c.lightness() < 70)
    before = dark_pixels()
    g.select(cell)
    assert dark_pixels() > before + 100


def test_rules_dialog_has_reading_tab_that_fits_small_windows(window):
    from src.gui.screens.rules import RulesDialog
    d = RulesDialog(window)
    d.tabs.changed.emit("read")
    assert d.pages.currentIndex() == 1 and d.tabs.current == 1
    d.layout().activate()
    assert d.panel.sizeHint().height() <= 700            # cửa sổ nhỏ nhất là 780
    d.tabs.changed.emit("play")
    assert d.pages.currentIndex() == 0


def test_hint_has_two_stages_and_runs_the_backend_once(window, monkeypatch):
    window.open_puzzle(P["demo_4x4"])
    g = window.game
    calls = []
    real = g.backend.hint
    monkeypatch.setattr(g.backend, "hint", lambda: calls.append(1) or real())
    h = real()
    # bước 1: khoanh manh mối cần đọc, chưa lộ ô, chưa ghi vào Sổ suy luận
    g.do_hint()
    assert g.bar.chip.text() == "GỢI Ý 1/2" and g.focus_ids == list(h.related_clue_ids)
    assert g.board.hint is None and g.notes.check is None and len(calls) == 1
    assert h.cell_id not in g.bar.title._full                       # chữ ở thanh phản hồi không nêu tên ô
    # bước 2: chỉ ô + verdict, ghi truy vấn; không chạy lại backend
    g.do_hint()
    assert g.bar.chip.text() == "GỢI Ý 2/2" and g.board.hint[0] == h.cell_id and g.notes.check is not None
    g.do_hint()
    assert len(calls) == 1 and g.board.hint[0] == h.cell_id         # bấm thêm: vẽ lại, không truy vấn lại
    # làm việc khác (chọn thẻ) thì Hint bắt đầu lại từ bước 1
    g.select(h.cell_id)
    g.do_hint()
    assert len(calls) == 2 and g.bar.chip.text() == "GỢI Ý 1/2" and g.board.hint is None


def test_escape_during_hint_stage_one_clears_it_and_hint_restarts(window):
    window.open_puzzle(P["demo_4x4"])
    g = window.game
    g.do_hint()
    assert g.focus_ids and g._hint is not None
    g._escape()
    assert not g.focus_ids and g._hint is None
    g.do_hint()
    assert g.bar.chip.text() == "GỢI Ý 1/2"


def test_clue_panel_scrolls_to_the_ringed_clue(window):
    from PySide6.QtWidgets import QApplication
    window.open_puzzle(P["demo_4x4"])
    g = window.game
    g.do_hint()
    QApplication.processEvents()
    QApplication.processEvents()
    from src.gui.components import ClueRow
    lay = g.clue_panel.rows
    first = next(w for w in (lay.itemAt(i).widget() for i in range(lay.count())) if isinstance(w, ClueRow) and w.clue_id in g.focus_ids)
    sa = g.clue_panel._scroll
    top = first.mapTo(sa.viewport(), first.rect().topLeft()).y()
    assert 0 <= top < sa.viewport().height()                        # dòng được khoanh nằm trong vùng nhìn thấy



def _ring_board(window):
    from src.gui.clue_text import Focus
    window.open_puzzle(P["demo_4x4"])
    b = window.game.board
    b.resize(760, 640)
    window.stack.setCurrentWidget(window.game)
    r = b._card_rect(next(i for i, c in enumerate(b.cards) if c.cell_id == "B1"))
    return b, r, b._scale()[0], Focus


def test_card_with_two_roles_has_one_inner_ring_split_into_arcs(window):
    from PySide6.QtGui import QColor
    b, r, s, Focus = _ring_board(window)
    b.set_focus(Focus(cells_a=frozenset({"B1"}), origin=frozenset({"B1"})), set())
    img = b.grab().toImage()
    y = int(r.center().y())
    left = QColor(img.pixelColor(int(r.left() + 2 * s), y))
    right = QColor(img.pixelColor(int(r.right() - 2 * s), y))
    assert left.blue() > left.red() + 40, left.name()      # nửa đầu: ô gốc (xanh)
    assert right.red() > right.blue() + 40, right.name()   # nửa sau: vùng đếm (vàng)
    assert QColor(img.pixelColor(int(r.center().x()), int(r.top() + 20 * s))).lightness() > 200   # không tô nền thẻ


def test_hint_target_has_solid_violet_inner_ring_and_no_outer_ring(window):
    from PySide6.QtGui import QColor
    b, r, s, Focus = _ring_board(window)
    b.set_focus(Focus(cells_a=frozenset({"B1"})), {"B1"})   # vừa trong vùng đếm, vừa giữ manh mối: ô Hint chỉ thắng
    b.set_hint("B1", "Gợi ý")
    img = b.grab().toImage()
    y = int(r.center().y())
    inner = QColor(img.pixelColor(int(r.left() + 2 * s), y))
    assert inner.green() < 110 and inner.blue() > 150, inner.name()   # VIOLET #7B5EA7
    outer = QColor(img.pixelColor(int(r.left() - 3 * s), y))
    assert not (outer.green() < 110 and outer.blue() > 150), outer.name()   # không còn vòng ngoài
    b.set_hint(None)
    dashed = QColor(b.grab().toImage().pixelColor(int(r.left() + 2 * s), int(r.top() + r.height() * .5)))
    assert dashed.blue() > dashed.green() + 30 or dashed.lightness() > 150    # vòng đứt chàm hoặc kẽ hở, không phải viền vàng



def test_result_timer_is_cancelled_when_restart_or_window_closes(window):
    window.open_puzzle(P["demo_3x3"])
    game = window.game
    game.toggle_auto()
    game.timer.stop()
    while game.status == AutoStatus.RUNNING:
        game._auto_tick()
    assert game.result_timer.isActive()
    game._fresh(game.backend.restart())
    assert not game.result_timer.isActive()
    game._maybe_finished()  # Not solved; cannot schedule a result.
    assert not game.result_timer.isActive()
    game.toggle_auto()
    game.timer.stop()
    while game.status == AutoStatus.RUNNING:
        game._auto_tick()
    assert game.result_timer.isActive()
    window.hide()
    assert not game.result_timer.isActive()
