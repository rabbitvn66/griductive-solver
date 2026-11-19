"""Công tắc bật/tắt tự vẽ (cùng ngôn ngữ với SegmentedTabs: một widget, núm trượt bằng `motion.tween`)."""
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from .. import motion
from .. import theme as T


def _mix(a: str, b: str, t: float) -> QColor:
    ca, cb = QColor(a), QColor(b)
    return QColor(*(round(x + (y - x) * t) for x, y in zip(ca.getRgb()[:3], cb.getRgb()[:3])))


class Toggle(QWidget):
    toggled = Signal(bool)  # chỉ phát khi người dùng bấm, không phát khi setChecked từ code
    W, H = 54, 30

    def __init__(self, on: bool = False):
        super().__init__()
        self._on, self._pos, self._anim = on, 1.0 if on else 0.0, None
        self.setFixedSize(self.W, self.H)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def isChecked(self) -> bool:
        return self._on

    def setChecked(self, on: bool) -> None:
        if on == self._on:
            return
        self._on = on
        motion.stop(self._anim)
        self._anim = motion.tween(self, self._pos, 1.0 if on else 0.0, motion.DUR_FAST, self._set_pos, self._done)

    def _done(self) -> None:
        self._anim = None

    def _set_pos(self, v: float) -> None:
        self._pos = v
        self.update()

    def _flip(self) -> None:
        if self.isEnabled():
            self.setChecked(not self._on)
            self.toggled.emit(self._on)

    def mouseReleaseEvent(self, e):
        if self.rect().contains(e.position().toPoint()):
            self._flip()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._flip()
        else:
            super().keyPressEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing)
        p.setOpacity(1.0 if self.isEnabled() else 0.5)
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_mix(T.SAND_DEEP, T.TEAL, self._pos))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        d = r.height() - 6
        x = r.left() + 3 + (r.width() - d - 6) * self._pos
        p.setBrush(T.qc("#183028", .25))
        p.drawEllipse(QRectF(x, r.top() + 4, d, d))  # bóng dưới núm
        p.setBrush(QColor(T.CREAM))
        p.drawEllipse(QRectF(x, r.top() + 3, d, d))
        if self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(T.AMBER), 2))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), self.H / 2, self.H / 2)
