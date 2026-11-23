from PySide6.QtCore import QTimer
from PySide6.QtCore import Signal
from PySide6.QtGui import QKeySequence
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import QHBoxLayout
from PySide6.QtWidgets import QVBoxLayout
from PySide6.QtWidgets import QWidget
from ...contracts.enums import Status, VerdictOutcome
from ...contracts.errors import ProjectError
from ...contracts.models import PublicState
from .. import motion
from .. import theme as T
from ..backend import AutoStatus, Check, GameBackend
from ..clue_text import STATUS_VN, clue_focus, clue_text, merge_focus
from .. import settings, sound
from ..components.primitives import shadow
from .settings import show_settings
from ..components import ActionBar, CluePanel, HudHeader, Board, Dock, FeedbackBar, Felt, NotesDrawer, Summary, button, confirm, set_variant, show_error, show_pause, show_result






class GamePage(Felt):
    goHome = Signal()
    goPicker = Signal()

    def __init__(self, backend: GameBackend):
        super().__init__()
        self.backend = backend
        self.state: PublicState | None = None
        self.selected: str | None = None
        self._slot_anim, self._notes_on = None, False
        self.focus_ids: list[str] = []
        self._hint = None  # HintReply đang dở dang: có giá trị từ khi bấm Hint lần đầu đến khi người chơi làm việc khác
        self.status = AutoStatus.IDLE
        self.totals = Summary(0, 0, 0, 0, 0, 0.0)
        self.timer = QTimer(self)
        self.timer.setInterval(800)
        self.timer.timeout.connect(self._auto_tick)
        self.result_timer = QTimer(self)
        self.result_timer.setSingleShot(True)
        self.result_timer.timeout.connect(self._show_result)
        self._build()
        QShortcut(QKeySequence("H"), self, self.do_hint)
        QShortcut(QKeySequence("Esc"), self, self._escape)
        QShortcut(QKeySequence("N"), self, self.toggle_notes)
        QShortcut(QKeySequence("A"), self, self.toggle_auto)

    # -- dựng giao diện --
    def _build(self) -> None:
        # Bố cục theo design: cột trái 264, bàn ở giữa, khe phải 264 (đóng) hoặc 380 (mở DPLL Notes) để bàn
        # luôn nằm giữa cửa sổ khi đóng và dịch trái 58px khi mở. Toolbar nổi góc trên phải.
        root = QHBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(20)
        left = QVBoxLayout()
        left.setSpacing(12)
        self.hud = HudHeader()
        self.clue_panel = CluePanel()
        self.clue_panel.picked.connect(self.pick_clue)
        self.dock = Dock()
        self.dock.verdict.connect(self.submit)
        left.addWidget(self.hud)
        left.addWidget(self.clue_panel, 1)
        left.addWidget(self.dock)
        leftw = QWidget()
        leftw.setLayout(left)
        leftw.setFixedWidth(264)
        left.setContentsMargins(0, 0, 0, 0)
        # trung tâm
        mid = QVBoxLayout()
        mid.setSpacing(0)
        bar_row = QHBoxLayout()
        self.bar = FeedbackBar()
        bar_row.addStretch(1)
        bar_row.addWidget(self.bar, 1000)
        bar_row.addStretch(1)
        mid.addLayout(bar_row)
        mid.addSpacing(18)
        self.board = Board()
        self.board.cellClicked.connect(self.select)
        mid.addWidget(self.board, 1)
        mid.addSpacing(8)
        self.actions = ActionBar()
        self.actions.hint.connect(self.do_hint)
        self.actions.auto.connect(self.toggle_auto)
        self.actions.speedChanged.connect(self.timer.setInterval)
        mid.addWidget(self.actions)
        # khe phải chứa DPLL Notes, bắt đầu ở y=88 (dưới toolbar)
        self.slot = QWidget()
        self.slot.setFixedWidth(264)
        slot_box = QVBoxLayout(self.slot)
        slot_box.setContentsMargins(0, 0, 0, 0)
        slot_box.addSpacing(68)
        self.notes = NotesDrawer()
        self.notes.closed.connect(self.toggle_notes)
        self.notes.hide()
        slot_box.addWidget(self.notes, 1)
        root.addWidget(leftw)
        root.addLayout(mid, 1)
        root.addWidget(self.slot)
        # toolbar nổi: Menu (mở menu tạm dừng) + DPLL Notes
        self.tools = QWidget(self)
        tools = QHBoxLayout(self.tools)
        tools.setContentsMargins(0, 0, 0, 0)
        tools.setSpacing(10)
        self.menu_btn = button("Menu", "light", "menu", key="Esc")
        self.menu_btn.clicked.connect(self.open_pause)
        self.menu_btn.setFont(T.font("lead"))
        self.notes_btn = button("Sổ suy luận", "light", "book", key="N")
        self.notes_btn.clicked.connect(self.toggle_notes)
        self.notes_btn.setFont(T.font("lead"))
        tools.addWidget(self.menu_btn)
        tools.addWidget(self.notes_btn)
        self._place_tools()
        self._set_pill(AutoStatus.IDLE)

    def _place_tools(self) -> None:
        self.tools.adjustSize()
        self.tools.move(self.width() - 20 - self.tools.width(), 20)
        self.tools.raise_()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._place_tools()

    def showEvent(self, e):
        super().showEvent(e)
        self._place_tools()

    def _escape(self) -> None:
        """Esc: bỏ chọn/bỏ gợi ý nếu đang có, không thì mở menu tạm dừng (design: Menu = Esc)."""
        if self.selected or self.focus_ids or self.board.hint:
            self.select(None)
        else:
            self.open_pause()

    def open_pause(self) -> None:
        if not self.state:
            return
        if self.status == AutoStatus.RUNNING:
            self.toggle_auto()  # modal chạy vòng lặp sự kiện riêng, timer sẽ vẫn tick nếu không dừng
        total = len(self.state.characters)
        while (choice := show_pause(self.window(), self.state.puzzle_id, self.state.step, self._revealed(), total, on_home=self.goHome.emit)) == "settings":
            show_settings(self.window())  # xong thì quay lại menu Tạm dừng
        {"restart": self.restart, "open": self.goPicker.emit}.get(choice, lambda: None)()

    # -- nạp puzzle --
    def open_path(self, path: str) -> None:
        """Ném ProjectError nếu load lỗi; trạng thái cũ giữ nguyên."""
        state = self.backend.load(path)
        self._fresh(state)

    def _fresh(self, state: PublicState) -> None:
        self.timer.stop()
        self.result_timer.stop()
        self.totals = Summary(0, 0, 0, 0, 0, 0.0)
        self.state, self.selected, self.focus_ids, self._hint = state, None, [], None
        self.board.set_puzzle(state.size, state.characters)
        self.hud.set_puzzle(state.puzzle_id, state.size)
        self.notes.set_check("Chưa có truy vấn nào", None)
        self.notes.set_trace([])
        self._set_pill(AutoStatus.IDLE)
        self.bar.set("idle", "Sẵn sàng", "Chọn một ô để kết luận hoặc xem manh mối", "Mỗi kết luận phải được DPLL chứng minh trước khi lá bài được lật")
        self._refresh()

    def restart(self) -> None:
        if not self.state:
            return
        if self.state.step and not confirm(self.window(), "Chơi lại từ đầu?", "Các bước đã chứng minh sẽ bị xóa và bàn trở về trạng thái ban đầu.", "Restart", True):
            return
        try:
            self._fresh(self.backend.restart())
        except ProjectError as e:
            show_error(self.window(), e)

    @property
    def has_game(self) -> bool:
        return self.state is not None

    # -- cập nhật hiển thị --
    def _revealed(self) -> int:
        return sum(c.revealed for c in self.state.characters)

    def _holder(self, clue_id: str) -> str | None:
        return next((c.cell_id for c in self.state.characters if c.clue and c.clue.clue_id == clue_id), None)

    def _refresh(self) -> None:
        s = self.state
        total, done = len(s.characters), self._revealed()
        self.hud.set_progress(s.step, done, total)
        self.board.update_people(s.characters)
        clues = {c.clue_id: c for c in s.revealed_clues}
        focus = merge_focus([clue_focus(clues[i], s.size) for i in self.focus_ids if i in clues])
        sources = {h for i in self.focus_ids if (h := self._holder(i))}
        self.board.set_focus(focus, sources)
        self.clue_panel.set_clues(s.revealed_clues, self.focus_ids)
        self._refresh_dock()
        self.notes.set_trace(self.backend.trace(), self.notes.stuck_note)
        self.notes.set_kb(self.backend.kb_stats(), len(s.revealed_clues), self.backend.is_mock)
        solved = done == total
        busy = self.status == AutoStatus.RUNNING
        self.actions.hint_btn.setEnabled(not solved and not busy)
        self.dock.set_enabled_verdicts(not busy)
        self.actions.auto_btn.setEnabled(not solved)

    def _refresh_dock(self) -> None:
        ch = next((c for c in self.state.characters if c.cell_id == self.selected), None)
        self.board.set_selected(self.selected)
        self.dock.show_cell(ch, self.state) if ch else self.dock.show_none()

    def _set_pill(self, st: AutoStatus) -> None:
        self.status = st
        self.actions.set_status(st)

    def _tally(self, check: Check | None) -> None:
        for r in (check.rows if check else ()):
            t, s = self.totals, r.stats
            t.queries += 1
            t.decisions += s.decisions
            t.propagations += s.propagations
            t.backtracks += s.backtracks
            t.runtime_ms += s.runtime_ms

    # -- tương tác --
    def select(self, cell: str | None) -> None:
        if not self.state or self.status == AutoStatus.RUNNING:
            return
        if cell is not None and cell == self.selected:
            cell = None  # bấm lại ô đang chọn = hoàn tác: bỏ chọn và tắt vùng manh mối liên quan (như game gốc)
        self._hint = None  # làm việc khác thì Hint bắt đầu lại từ bước 1
        self.selected, self.focus_ids = cell, []
        if cell:
            sound.play("select")
        self.board.set_hint(None)
        ch = next((c for c in self.state.characters if c.cell_id == cell), None)
        if ch and ch.revealed:
            self.focus_ids = [ch.clue.clue_id]
            detail = ("Viền xanh là ô gốc, vàng là vùng được đếm, tím là ô được gọi tên hoặc vế so sánh" if clue_focus(ch.clue, self.state.size).origin
                      else "Các ô tô sáng là vùng mà manh mối này nhắc tới")
            self.bar.set("idle", f"Manh mối {ch.clue.clue_id}", clue_text(ch.clue), detail)
        else:
            self.bar.set("idle", "Sẵn sàng", "Chọn một ô để kết luận hoặc xem manh mối", "Mỗi kết luận phải được DPLL chứng minh trước khi lá bài được lật")
        self._refresh()

    def pick_clue(self, clue_id: str) -> None:
        self.select(self._holder(clue_id))

    def submit(self, verdict: Status) -> None:
        if not self.selected or self.status == AutoStatus.RUNNING:
            return
        cell, vn = self.selected, STATUS_VN[verdict.value]
        try:
            r = self.backend.submit_verdict(cell, verdict)
        except ProjectError as e:
            self.bar.set("ERROR", "ERROR", str(e))
            show_error(self.window(), e)
            return
        self._tally(r.check)
        # "Kết luận" chỉ nằm ở thẻ tím cuối danh sách truy vấn; tiêu đề chỉ nói đang kiểm tra gì (verdict người chơi thử có thể bị bác)
        self.notes.set_check(f"Bước #{self.state.step + 1} · Kiểm tra ô {self._cell_label(cell)}", r.check)
        self.notes.stuck_note = ""
        o = VerdictOutcome
        if r.outcome == o.ACCEPTED:
            sound.play("flip")
            self.state, self.focus_ids = r.state, [r.revealed_clue.clue_id]
            self.bar.set("ACCEPTED", "ACCEPTED", f"{cell} là {vn}: đã chứng minh", f"Lá bài được lật. Manh mối mới: {r.revealed_clue.clue_id}")
            self._refresh()
            self._maybe_finished()
            return
        if r.outcome == o.NOT_PROVABLE:
            self.bar.set("NOT_PROVABLE", "NOT_PROVABLE", f"Chưa đủ dữ kiện để kết luận {cell}", f"KB ∧ ¬{cell} và KB ∧ {cell} đều SAT (UNKNOWN). Bàn chơi không đổi")
        elif r.outcome == o.CONTRADICTED:
            self.bar.set("CONTRADICTED", "CONTRADICTED", f"{cell} không thể là {vn}", "Điều ngược lại đã được chứng minh. Bàn chơi không đổi")
        else:
            self.bar.set("INCONSISTENT", "INCONSISTENT", "Các manh mối mâu thuẫn nhau", "KB không có nghiệm nên không thể kết luận")
            self._set_pill(AutoStatus.INCONSISTENT)
        sound.play("reject")
        self.board.shake(cell)
        self.notes.render()

    def do_hint(self) -> None:
        if not self.state or self.status == AutoStatus.RUNNING or not self.actions.hint_btn.isEnabled():
            return
        if self._hint is None:  # bước 1 (như game gốc): chạy truy vấn một lần, chỉ khoanh manh mối cần đọc, chưa lộ ô
            try:
                h = self.backend.hint()
            except ProjectError as e:
                self.bar.set("ERROR", "ERROR", str(e))
                return
            if h is None:
                left = len(self.state.characters) - self._revealed()
                self.bar.set("STUCK", "STUCK", f"Không có forced verdict nào cho {left} ô còn lại", "Hint chỉ gợi ý điều đã được chứng minh. STUCK không có nghĩa là đã giải xong")
                self._set_pill(AutoStatus.STUCK)
                return
            self._tally(h.check)
            self._hint = h
            sound.play("hint")
            self.selected, self.focus_ids = None, list(h.related_clue_ids)
            self.board.set_hint(None)
            self.bar.set("HINT", "Gợi ý 1/2", f"Hãy đọc {', '.join(h.related_clue_ids)}", "Bấm Hint lần nữa để biết ô nào kết luận được")
            self._refresh()
            return
        # bước 2: chỉ ô (và verdict, theo design). Bấm thêm thì chỉ vẽ lại, không chạy lại truy vấn.
        h = self._hint
        sound.play("hint")
        self.selected, self.focus_ids = None, list(h.related_clue_ids)
        vn = STATUS_VN[h.verdict.value]
        self.bar.set("HINT", "Gợi ý 2/2", f"{h.cell_id} là {vn} (suy ra từ {', '.join(h.related_clue_ids)})", "Ô gợi ý có viền tím và nhãn Gợi ý, thẻ viền đứt chàm là manh mối cần đọc")
        self.notes.set_check(f"Hint · Kiểm tra ô {self._cell_label(h.cell_id)}", h.check)  # tiêu đề nêu tên ô nên chỉ ghi ở bước 2
        self._refresh()
        self.board.set_hint(h.cell_id, f"Gợi ý: {vn}")

    def _cell_label(self, cell: str) -> str:
        return next((f"{c.cell_id} ({c.name})" for c in self.state.characters if c.cell_id == cell), cell)

    def toggle_notes(self) -> None:
        on = self._notes_on = not self._notes_on
        motion.stop(self._slot_anim)
        end = 380 if on else 264
        if on:
            self.notes.setVisible(True)
        # Nhẹ khung hình: bàn dán ảnh chụp (không vẽ lại 16 thẻ) và Notes bỏ bóng đổ (~10ms/khung) cho đến khi xong.
        if not T.reduced_motion():
            self.board.freeze(True)
            self.notes.setGraphicsEffect(None)

        def done() -> None:
            self.notes.setVisible(on)
            self.board.freeze(False)
            shadow(self.notes, 34, 16, 0.35)
        # khe phải đổi bề rộng từ từ, bàn dịch theo; đóng thì ẩn Notes sau khi khe đã co lại
        self._slot_anim = motion.tween(self, self.slot.width(), end, motion.DUR_SLOW, lambda v: self.slot.setFixedWidth(round(v)),
                                       done, motion.EASE_IN_OUT)
        set_variant(self.notes_btn, "plum" if on else "light", icon_name="book")

    # -- Auto Solve --
    def toggle_auto(self) -> None:
        if not self.state:
            return
        if self.status == AutoStatus.RUNNING:
            self.timer.stop()
            self._set_pill(AutoStatus.IDLE)
            self.bar.set("idle", "Đã tạm dừng", "Auto Solve đang tạm dừng", "Bấm Auto Solve để chạy tiếp từ bước hiện tại")
            self._refresh()
            return
        self.selected, self.focus_ids, self._hint = None, [], None
        self.board.set_hint(None)
        self.notes.stuck_note = ""
        if settings.get("auto_open_notes") and not self._notes_on:
            self.toggle_notes()
        self.notes.show_tab("trace")
        self._set_pill(AutoStatus.RUNNING)
        self.bar.set("HINT", "RUNNING", "Auto Solve đang chạy", "Mỗi bước: tìm forced verdict đầu tiên, lật bài, đọc manh mối mới")
        self._refresh()
        self._auto_tick()
        if self.status == AutoStatus.RUNNING:
            self.timer.start(self.actions.delay_ms)

    def _auto_tick(self) -> None:
        try:
            r = self.backend.auto_step()
        except ProjectError as e:
            self._auto_end(AutoStatus.ERROR, "ERROR", "Auto Solve gặp lỗi", str(e))
            return
        self.state = r.state
        self._tally(r.check)
        st = r.status
        if r.step:
            vn = STATUS_VN[r.step.verdict.value]
            sound.play("flip")
            self.focus_ids = [r.step.new_clue_id] if r.step.new_clue_id else []
            self.selected = r.step.cell_id
            self.bar.set("ACCEPTED", "ACCEPTED", f"{r.step.cell_id} là {vn}: đã chứng minh", f"Lá bài được lật. Manh mối mới: {r.step.new_clue_id}")
        if r.check:
            title = f"Bước #{r.step.step} · Auto Solve · ô {self._cell_label(r.step.cell_id)}" if r.step else "Auto Solve dừng (STUCK)"
            self.notes.set_check(title, r.check)
        if st == AutoStatus.RUNNING:
            self._refresh()
        elif st == AutoStatus.SOLVED:
            self._auto_end(st, "SOLVED", f"Đã giải xong {len(r.state.characters)} nhân vật", "Mọi verdict đều được DPLL chứng minh, không đoán")
        elif st == AutoStatus.STUCK:
            self.selected, self.focus_ids = None, []
            self.notes.stuck_note = f"Auto Solve dừng ở STUCK: {r.message}, mọi ô đều ra SAT ở cả hai giả thiết."
            left = len(r.state.characters) - sum(c.revealed for c in r.state.characters)
            self._auto_end(st, "STUCK", f"Không có forced verdict nào cho {left} ô còn lại", "STUCK không có nghĩa là đã giải xong. Cần thêm manh mối hoặc dừng ở đây")
        elif st == AutoStatus.INCONSISTENT:
            self._auto_end(st, "INCONSISTENT", "Các manh mối mâu thuẫn nhau", r.message or "KB không có nghiệm")
        else:
            self._auto_end(AutoStatus.ERROR, "ERROR", "Auto Solve gặp lỗi", r.message)

    def _auto_end(self, st: AutoStatus, kind: str, title: str, detail: str) -> None:
        self.timer.stop()
        self._set_pill(st)
        self.bar.set(kind, kind, title, detail)
        self._refresh()
        if st == AutoStatus.SOLVED:
            self._maybe_finished()

    def _maybe_finished(self) -> None:
        if self.state and self._revealed() == len(self.state.characters):
            sound.play("solved")
            self._set_pill(AutoStatus.SOLVED)
            self.bar.set("SOLVED", "SOLVED", f"Đã giải xong {len(self.state.characters)} nhân vật", "Mọi verdict đều được DPLL chứng minh, không đoán")
            self.result_timer.start(450)

    def _show_result(self) -> None:
        self.result_timer.stop()
        if not self.isVisible() or self.status != AutoStatus.SOLVED:
            return
        self.totals.steps = len(self.backend.trace())
        choice = show_result(self.window(), self.totals)
        if choice == "again":
            self._fresh(self.backend.restart())
        elif choice == "other":
            self.goPicker.emit()

    def hideEvent(self, event) -> None:
        self.result_timer.stop()
        super().hideEvent(event)
