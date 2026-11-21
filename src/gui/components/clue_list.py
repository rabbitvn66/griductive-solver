from PySide6.QtWidgets import QVBoxLayout
from .primitives import Panel, clear, refit_scroll, scroll_area
from PySide6.QtCore import QRectF
from PySide6.QtCore import Qt
from shiboken6 import isValid
from PySide6.QtCore import QTimer
from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtGui import QPainter
from PySide6.QtGui import QPen
from PySide6.QtWidgets import QFrame
from PySide6.QtWidgets import QHBoxLayout
from PySide6.QtWidgets import QWidget
from ...contracts.models import Clue
from .. import theme as T
from ..clue_text import clue_html, clue_text
from .primitives import chip, label


CLUE_ROW_W = 216  # bề rộng dòng trong cột cố định 264 (design), đã trừ thanh cuộn


def clue_rich(clue: Clue) -> str:
    """Câu manh mối tô màu theo vai trò (ô gốc / vùng được nhắc / vế so sánh phải)."""
    return clue_html(clue, T.ROLE_COLORS)


class ClueRow(QFrame):
    clicked = Signal(str)

    def __init__(self, clue: Clue, active: bool):
        super().__init__()
        self.clue_id, self._clue, self._active = clue.clue_id, clue, active
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setObjectName("clue")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setToolTip(clue.type)
        self._style()
        row = QHBoxLayout(self)
        row.setContentsMargins(10, 9, 12, 9)
        row.setSpacing(10)
        self._chip = chip(clue.clue_id, T.PLUM, T.CREAM, 20)
        self._text = label(clue_rich(clue) if active else clue_text(clue), "body", T.INK, wrap=True)
        row.addWidget(self._chip, 0, Qt.AlignmentFlag.AlignTop)
        row.addWidget(self._text, 1)

    def set_active(self, active: bool) -> None:
        if active == self._active:
            return
        self._active = active
        self._style()
        # game gốc: màu trong câu chỉ hiện trên manh mối đang chọn, nên màu nào cũng nghĩa là "nhìn ở đây"
        self._text.setText(clue_rich(self._clue) if active else clue_text(self._clue))
        self.fit(CLUE_ROW_W)  # chữ đậm có thể xuống dòng khác

    def _style(self) -> None:
        active = self._active
        bg = T.AMBER_SOFT if active else T.SAND
        edge = f"2px solid {T.AMBER}" if active else "2px solid transparent"
        self.setStyleSheet(f"QFrame#clue {{ background:{bg}; border-radius:12px; border:{edge}; }}"
                           f"QFrame#clue:focus {{ border:2px solid {T.INK}; }}")

    def fit(self, width: int) -> None:
        """Chiều cao tối thiểu theo bề rộng cột (xem fit_height); layout ngang không báo heightForWidth đúng."""
        text_w = width - 22 - 10 - self._chip.sizeHint().width()
        self.setMinimumHeight(max(20, self._text.heightForWidth(text_w)) + 18)

    def mousePressEvent(self, _):
        self.clicked.emit(self.clue_id)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.clicked.emit(self.clue_id)
        else:
            super().keyPressEvent(e)


class Swatch(QWidget):
    def __init__(self, fill: str, ring: str, alpha: float = 0.3, dashed: bool = False):
        """alpha = 0 là ô chỉ có vòng (vòng ngoài của trạng thái thẻ), dashed là nét đứt."""
        super().__init__()
        self.setFixedSize(14, 14)
        self._fill, self._ring, self._alpha, self._dashed = fill, ring, alpha, dashed

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(T.qc(self._fill, self._alpha))
        pen = QPen(QColor(self._ring), 2 if self._alpha == 0 else 1)
        if self._dashed:
            pen.setStyle(Qt.PenStyle.DashLine)
        p.setPen(pen)
        p.drawRoundedRect(QRectF(1, 1, 12, 12), 4, 4)


class CluePanel(Panel):
    """Danh sách manh mối đã lật + chú thích màu vùng được tô sáng."""
    picked = Signal(str)

    def __init__(self):
        super().__init__(pad=(16, 14, 8, 12), gap=8)
        self._ids: list[str] | None = None
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 8, 0)
        row.addWidget(label("Manh mối đã lật", "subtitle"), 1)
        self.count = label("", "caption", T.INK_SOFT)
        row.addWidget(self.count)
        self.box.addLayout(row)
        self.rows = QVBoxLayout()
        self.rows.setSpacing(6)
        self.rows.setContentsMargins(0, 0, 8, 0)
        self.inner = QWidget()
        self.inner.setLayout(self.rows)
        self._scroll = scroll_area(self.inner)
        self.box.addWidget(self._scroll, 1)
        # chú thích màu (design): hai dòng cố định dưới danh sách, ngăn bằng nét đứt
        self.legend = QFrame()
        self.legend.setObjectName("legend")
        self.legend.setStyleSheet("QFrame#legend { border:0; border-top:1.5px dashed #D9C79F; }")
        lg = QVBoxLayout(self.legend)
        lg.setContentsMargins(0, 8, 4, 0)
        lg.setSpacing(4)
        for swatch, text in ((Swatch(T.AMBER, T.AMBER, 0), "Vàng: vùng được manh mối đếm"),
                             (Swatch(T.SKY, T.SKY, 0), "Xanh: ô gốc, manh mối đo từ ô này"),
                             (Swatch(T.VIOLET, T.VIOLET, 0), "Tím: ô được gọi tên, vế so sánh; Hint chỉ ô nào thì ô đó viền tím"),
                             (Swatch(T.INDIGO, T.INDIGO, 0, dashed=True), "Vòng đứt chàm: manh mối cần đọc (Hint)")):
            row = QHBoxLayout()
            row.setSpacing(8)
            row.addWidget(swatch, 0, Qt.AlignmentFlag.AlignTop)
            row.addWidget(label(text, "caption", T.INK_SOFT, wrap=True), 1)
            lg.addLayout(row)
        self.box.addWidget(self.legend)

    def set_clues(self, clues, active_ids: list[str]) -> None:
        self.count.setText(f"{len(clues)} manh mối")
        ids = [c.clue_id for c in clues]
        if ids == self._ids:  # cùng danh sách: chỉ đổi màu dòng đang chọn, không dựng lại 10+ widget mỗi lần chọn thẻ
            for i in range(self.rows.count()):
                row = self.rows.itemAt(i).widget()
                if isinstance(row, ClueRow):
                    row.set_active(row.clue_id in active_ids)
            self._show_active(active_ids)
            return
        self._ids = ids
        clear(self.rows)
        for c in clues:
            row = ClueRow(c, c.clue_id in active_ids)
            row.fit(CLUE_ROW_W)
            row.clicked.connect(self.picked)
            self.rows.addWidget(row)
        self.rows.addStretch(1)
        refit_scroll(self.inner)
        self._show_active(active_ids)

    def _show_active(self, active_ids: list[str]) -> None:
        """Cuộn tới dòng được khoanh đầu tiên (Hint bước 1 khoanh manh mối, danh sách dài có thể che nó). Đo ở vòng sự kiện kế như refit_scroll."""
        rows = (self.rows.itemAt(i).widget() for i in range(self.rows.count()))  # layout hiện tại, không lẫn widget cũ chờ xóa
        first = next((r for r in rows if isinstance(r, ClueRow) and r.clue_id in active_ids), None)
        if first is not None:
            def go() -> None:  # dòng có thể đã bị dựng lại/xóa trước khi timer chạy
                if isValid(first):
                    self._scroll.ensureWidgetVisible(first)
            QTimer.singleShot(0, self._scroll, go)
