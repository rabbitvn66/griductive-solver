from PySide6.QtCore import Qt
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFrame
from PySide6.QtWidgets import QGridLayout
from PySide6.QtWidgets import QHBoxLayout
from PySide6.QtWidgets import QVBoxLayout
from PySide6.QtWidgets import QWidget
from .. import theme as T
from ..backend import Check, TraceStep
from ..clue_text import STATUS_VN
from ..explain import conclusion_for, query_label, stats_text
from .buttons import button, icon
from .tabs import SegmentedTabs
from .primitives import chip, clear, fit_height, label, refit_scroll, scroll_area, shadow
from .dialogs import stat_tile


NOTE_CARD_W = 336  # bề rộng thẻ trong ngăn kéo 380, đã trừ thanh cuộn


class NotesDrawer(QFrame):
    """Sổ suy luận (DPLL chỉ là bộ giải bên dưới): KB, truy vấn SAT gần nhất, deduction trace. Thứ tự tab theo luồng dữ liệu."""
    closed = Signal()
    TABS = [("KB", "kb"), ("Truy vấn SAT", "queries"), ("Trace", "trace")]

    def __init__(self):
        super().__init__()
        self.setObjectName("panel")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet("QFrame#panel { border-radius:22px; }")  # design: 22 (Panel mặc định 20 sẽ lộ nền ở góc đầu tím)
        self.setFixedWidth(380)
        self.tab = "queries"
        self.check: tuple[str, Check] | None = None  # lần kiểm tra gần nhất
        self.history: list[tuple[str, Check]] = []  # mọi lần kiểm tra từ lúc mở/Restart puzzle (đề 4.4: trace có SAT queries)
        self._open: set[int] = set()  # chỉ số mục cũ người dùng đã mở ra; mục mới nhất luôn mở
        self.trace: list[TraceStep] = []
        self.kb = None
        self.stuck_note = ""
        self.is_mock = False
        self._rules_open = False  # accordion "Quy tắc suy luận": tĩnh, mặc định đóng cho thoáng
        self._dirty = True
        shadow(self, 34, 16, 0.35)
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        head = QFrame()
        head.setStyleSheet(f"QFrame#head {{ background:{T.PLUM}; border-top-left-radius:22px; border-top-right-radius:22px; }}")
        head.setObjectName("head")
        hr = QHBoxLayout(head)
        hr.setContentsMargins(22, 14, 14, 14)
        title = label("Sổ suy luận", "title", T.CREAM)
        close = button("", "glass")
        close.setIcon(icon("close", T.CREAM))
        close.setFixedSize(44, 44)
        close.setToolTip("Đóng")
        close.clicked.connect(self.closed)
        hr.addWidget(title, 1)
        hr.addWidget(close)
        col.addWidget(head)
        self.tabs = SegmentedTabs(self.TABS)
        self.tabs.changed.connect(self.show_tab)
        wrap = QVBoxLayout()
        wrap.setContentsMargins(14, 12, 14, 0)
        wrap.addWidget(self.tabs)
        col.addLayout(wrap)
        self.content = QWidget()
        self.body = QVBoxLayout(self.content)
        self.body.setContentsMargins(0, 0, 4, 0)
        self.body.setSpacing(10)
        sw = QVBoxLayout()
        sw.setContentsMargins(14, 8, 10, 14)
        sw.addWidget(scroll_area(self.content))
        col.addLayout(sw, 1)
        self.show_tab("queries")

    # -- dữ liệu --
    def set_check(self, title: str, check: Check | None) -> None:
        self.check = (title, check) if check else None
        if check is None:
            self.history, self._open = [], set()
        else:
            self.history.append((title, check))
        self.render()

    def set_trace(self, trace: list[TraceStep], stuck_note: str = "") -> None:
        self.trace, self.stuck_note = trace, stuck_note
        self.render()

    def set_kb(self, kb, active: int, is_mock: bool) -> None:
        self.kb, self.active, self.is_mock = kb, active, is_mock
        self.render()

    def show_tab(self, key: str) -> None:
        self.tab = key
        self.tabs.set_current(key, animate=self.isVisible())
        self.render()

    # -- vẽ nội dung --
    def showEvent(self, e):
        super().showEvent(e)
        if self._dirty:
            self.render()

    def render(self) -> None:
        if not self.isVisible():  # đang đóng thì không dựng; showEvent dựng khi mở
            self._dirty = True
            return
        self._dirty = False
        clear(self.body)
        {"queries": self._queries, "trace": self._trace, "kb": self._kb}[self.tab]()
        for i in range(self.body.count()):
            w = self.body.itemAt(i).widget()
            if w is not None and w.objectName() == "card":
                fit_height(w, NOTE_CARD_W)
        self.body.addStretch(1)
        refit_scroll(self.content)

    def _heading(self, title: str, sub: str) -> None:
        self.body.addWidget(label(title, "subtitle"))
        if sub:
            self.body.addWidget(label(sub, "caption", T.INK_SOFT, wrap=True))

    def _card(self, bg: str = T.SAND) -> tuple[QFrame, QVBoxLayout]:
        f = QFrame()
        f.setObjectName("card")
        f.setStyleSheet(f"QFrame#card {{ background:{bg}; border-radius:14px; }}")
        v = QVBoxLayout(f)
        v.setContentsMargins(14, 11, 14, 11)
        v.setSpacing(4)
        self.body.addWidget(f)
        return f, v

    def _queries(self) -> None:
        if not self.history:
            self._heading("Chưa có truy vấn nào", "Hãy thử một kết luận, Hint hoặc Auto Solve.")
            _, v = self._card()
            v.addWidget(label("Mỗi lần kiểm tra, kết quả SAT/UNSAT và thống kê của DPLL hiện ở đây, và được giữ lại theo thứ tự.", "body", T.INK_SOFT, wrap=True))
            return
        n = len(self.history)
        self._heading(f"Lịch sử truy vấn SAT ({n} lần kiểm tra)", "Mới nhất ở trên; bấm một mục cũ để mở hoặc thu lại.")
        for i in reversed(range(n)):
            title, chk = self.history[i]
            if i == n - 1 or i in self._open:
                self._check_cards(title, chk, i, collapsible=i != n - 1)
            else:
                head = button(f"{title} · {len(chk.rows)} truy vấn", "ghost")
                head.setFixedHeight(40)
                head.clicked.connect(lambda _=False, i=i: self._toggle_entry(i))
                self.body.addWidget(head)
        self._rules()

    def _toggle_entry(self, i: int) -> None:
        self._open ^= {i}
        self.render()

    def _check_cards(self, title: str, chk: Check, i: int, collapsible: bool) -> None:
        if collapsible:
            head = button(title, "sand")
            head.setFixedHeight(40)
            head.clicked.connect(lambda _=False: self._toggle_entry(i))
            self.body.addWidget(head)
        else:
            self._heading(title, chk.context)
        for r in chk.rows:
            _, v = self._card()
            top = QHBoxLayout()
            top.addWidget(label(query_label(r), "label"), 1)
            top.addWidget(chip(r.result.value, T.PLUM if r.result.value == "UNSAT" else T.TEAL, T.CREAM))
            v.addLayout(top)
            v.addWidget(label(stats_text(r.stats), "caption", T.INK_SOFT, wrap=True))
        f, v = self._card(T.PLUM)
        v.addWidget(label(conclusion_for(chk), "body", T.CREAM, wrap=True))

    def _toggle_rules(self) -> None:
        self._rules_open = not self._rules_open
        self.render()

    def _rules(self) -> None:
        head = button("Quy tắc suy luận (Entailment)", "sand" if self._rules_open else "ghost", "info")
        head.setFixedHeight(40)
        head.clicked.connect(self._toggle_rules)
        self.body.addWidget(head)
        if not self._rules_open:
            return
        f, v = self._card(T.CREAM)
        f.setStyleSheet(f"QFrame#card {{ background:{T.CREAM}; border-radius:14px; border:2px solid {T.EDGE}; }}")
        for line in ("C1 = True nghĩa là ô C1 là Tội phạm, False là Vô tội.",
                     "KB ∧ ¬C1 = UNSAT ⇒ C1 là Tội phạm", "KB ∧ C1 = UNSAT ⇒ C1 là Vô tội",
                     "Cả hai SAT ⇒ UNKNOWN (NOT_PROVABLE)", "KB UNSAT ⇒ INCONSISTENT"):
            v.addWidget(label(line, "caption", T.INK_SOFT, wrap=True))

    def _trace(self) -> None:
        self._heading("Deduction trace", f"{len(self.trace)} bước đã chứng minh")
        if not self.trace:
            _, v = self._card()
            v.addWidget(label("Chưa có bước suy luận nào. Kết luận đúng, Hint và Auto Solve sẽ ghi lại từng bước ở đây.", "body", T.INK_SOFT, wrap=True))
        for s in self.trace:
            _, v = self._card()
            top = QHBoxLayout()
            top.addWidget(label(f"Bước {s.step} · {s.cell_id} → {STATUS_VN[s.verdict.value]}", "label"), 1)
            top.addWidget(label(f"{s.queries} truy vấn", "caption", T.INK_SOFT))
            v.addLayout(top)
            v.addWidget(label("Manh mối đang dùng: " + ", ".join(s.active_clue_ids), "caption", T.INK_SOFT, wrap=True))
            if s.new_clue_id:
                v.addWidget(label(f"Lật lá bài, manh mối mới {s.new_clue_id}", "caption", T.TEAL))
            i = next((k for k in reversed(range(len(self.history))) if self.history[k][0].startswith(f"Bước #{s.step} ·")), None)
            if i is not None:  # đề 4.4: trace gắn với SAT queries của bước đó
                go = button("Xem truy vấn SAT của bước này", "ghost")
                go.setFixedHeight(36)
                go.clicked.connect(lambda _=False, i=i: (self._open.add(i), self.show_tab("queries")))
                v.addWidget(go)
        if self.stuck_note:
            _, v = self._card(T.PLUM)
            v.addWidget(label(self.stuck_note, "body", T.CREAM, wrap=True))

    def _kb(self) -> None:
        self._heading("Knowledge base", "CNF hiện tại, không cộng dồn. Mỗi truy vấn SAT có SolverStats riêng.")
        if not self.kb:
            return
        grid = QGridLayout()
        grid.setSpacing(8)
        tiles = [("Biến chính", self.kb.primary_vars), ("Biến phụ", self.kb.aux_vars),
                 ("Mệnh đề (clause)", self.kb.clauses), ("Manh mối đang dùng", self.active)]
        for k, (n, val) in enumerate(tiles):
            grid.addWidget(stat_tile(n, str(val)), k // 2, k % 2)
        self.body.addLayout(grid)
        if self.is_mock:
            self.body.addWidget(label("Đang dùng backend mô phỏng: số liệu CNF và DPLL là giá trị minh họa.", "caption", T.INK_SOFT, wrap=True))
