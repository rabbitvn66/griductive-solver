from PySide6.QtCore import Qt
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFrame
from PySide6.QtWidgets import QHBoxLayout
from PySide6.QtWidgets import QLabel
from PySide6.QtWidgets import QStackedWidget
from PySide6.QtWidgets import QVBoxLayout
from PySide6.QtWidgets import QWidget
from ...contracts.enums import Status
from ...contracts.models import PublicState
from .. import theme as T
from ..clue_text import STATUS_VN
from .clue_list import clue_rich
from .buttons import button
from .primitives import Panel, label


class Dock(Panel):
    """Ô đang chọn: chưa chọn / chưa lật (kết luận) / đã lật (xem manh mối)."""
    verdict = Signal(object)

    def __init__(self):
        super().__init__(pad=(20, 18, 20, 18), gap=10)
        self.setMinimumHeight(236)
        self.pages = QStackedWidget()
        self.box.addWidget(self.pages)
        # 0: chưa chọn
        none = QWidget()
        c = QVBoxLayout(none)
        c.setContentsMargins(0, 0, 0, 0)
        c.setSpacing(8)
        c.addWidget(label("Chưa chọn ô", "caption", T.INK_SOFT))
        c.addWidget(label("Chọn một ô trên bàn để kết luận hoặc xem manh mối.", "subtitle", T.INK, wrap=True))
        c.addStretch(1)
        self.pages.addWidget(none)
        # 1: chưa lật
        hidden = QWidget()
        h = QVBoxLayout(hidden)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)
        self.h_head = self._head()
        h.addLayout(self.h_head[0])
        h.addWidget(label("Chỉ kết luận được khi DPLL chứng minh từ các manh mối đã lật.", "caption", T.INK_SOFT, wrap=True))
        h.addStretch(1)
        row = QHBoxLayout()
        row.setSpacing(10)
        inn, cri = button("Vô tội", "primary"), button("Tội phạm", "danger")
        for b, st in ((inn, Status.INNOCENT), (cri, Status.CRIMINAL)):
            b.setMinimumHeight(56)
            b.setFont(T.font("label", 1.15))
            b.clicked.connect(lambda _=False, s=st: self.verdict.emit(s))
            row.addWidget(b, 1)
        self.verdict_buttons = (inn, cri)
        h.addLayout(row)
        self.pages.addWidget(hidden)
        # 2: đã lật
        shown = QWidget()
        s = QVBoxLayout(shown)
        s.setContentsMargins(0, 0, 0, 0)
        s.setSpacing(8)
        self.s_head = self._head()
        s.addLayout(self.s_head[0])
        self.s_status = QLabel()
        self.s_status.setFont(T.font("label"))
        s.addWidget(self.s_status, 0, Qt.AlignmentFlag.AlignLeft)
        box = QFrame()
        box.setStyleSheet(f"QFrame#clueBox {{ background:{T.SAND}; border-radius:14px; }}")
        box.setObjectName("clueBox")
        bx = QVBoxLayout(box)
        bx.setContentsMargins(12, 10, 12, 10)
        bx.setSpacing(2)
        self.s_meta = label("", "caption", T.INK_SOFT)
        self.s_text = label("", "body", T.INK, wrap=True)
        bx.addWidget(self.s_meta)
        bx.addWidget(self.s_text)
        s.addWidget(box)
        s.addStretch(1)
        self.pages.addWidget(shown)

    @staticmethod
    def _head():
        row = QHBoxLayout()
        row.setSpacing(12)
        cid = label("", "display")
        cid.setFont(T.font("title", 1.5))
        col = QVBoxLayout()
        col.setSpacing(0)
        name, job = label("", "label"), label("", "caption", T.INK_SOFT)
        col.addWidget(name)
        col.addWidget(job)
        row.addWidget(cid)
        row.addLayout(col, 1)
        return row, cid, name, job

    def show_none(self) -> None:
        self.pages.setCurrentIndex(0)

    def show_cell(self, ch, state: PublicState) -> None:
        page = 2 if ch.revealed else 1
        _, cid, name, job = self.s_head if ch.revealed else self.h_head
        cid.setText(ch.cell_id)
        name.setText(ch.name)
        job.setText(ch.profession + ("" if ch.revealed else " · chưa lật"))
        if ch.revealed:
            crim = ch.status == Status.CRIMINAL
            self.s_status.setText(STATUS_VN[ch.status.value])
            self.s_status.setStyleSheet(f"background:{T.BERRY if crim else T.TEAL}; color:{'#FFFFFF' if crim else T.CREAM};"
                                        "border-radius:13px; padding:3px 14px;")
            self.s_meta.setText(f"{ch.clue.clue_id} · {ch.clue.type}")
            self.s_text.setText(clue_rich(ch.clue))  # ô đang xem manh mối: chữ tô màu theo vai trò
        self.pages.setCurrentIndex(page)

    def set_enabled_verdicts(self, on: bool) -> None:
        for b in self.verdict_buttons:
            b.setEnabled(on)
