"""Thanh tab dạng phân đoạn (DPLL Notes). Một widget tự vẽ cả nền, viên chọn và chữ: không có nút con nằm sát nhau
nên không bị cặn vẽ (vạch mỏng) khi đổi tab. Viên chọn trượt bằng `motion.tween`."""
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from .. import motion
from .. import theme as T


class SegmentedTabs(QWidget):
    changed = Signal(str)
    PAD, GAP, H = 4, 4, 44  # design: khung đệm 4, tab cao 44, bo 12, khung bo 16

    def __init__(self, items: list[tuple[str, str]]):
        super().__init__()
        self.items = items
        self.current = 0
        self._pos = 0.0  # vị trí viên chọn theo đơn vị tab (số thực khi đang trượt)
        self._anim = None
        self.setFixedHeight(self.H + 2 * self.PAD)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def keys(self) -> list[str]:
        return [k for _, k in self.items]

    def set_current(self, key: str, animate: bool = True) -> None:
        i = self.keys().index(key)
        if i == self.current and self._anim is None:
            return
        self.current = i
        motion.stop(self._anim)
        if animate:
            self._anim = motion.tween(self, self._pos, i, motion.DUR, self._set_pos, self._done)
        else:
            self._set_pos(i)

    def _done(self) -> None:
        self._anim = None

    def _set_pos(self, v: float) -> None:
        self._pos = v
        self.update()

    def _seg_w(self) -> float:
        n = len(self.items)
        return (self.width() - 2 * self.PAD - self.GAP * (n - 1)) / n

    def _rect(self, pos: float) -> QRectF:
        w = self._seg_w()
        return QRectF(self.PAD + pos * (w + self.GAP), self.PAD, w, self.H)

    def mousePressEvent(self, e):
        w = self._seg_w() + self.GAP
        i = int((e.position().x() - self.PAD) // w)
        if 0 <= i < len(self.items):
            self.changed.emit(self.items[i][1])

    def keyPressEvent(self, e):
        d = {Qt.Key.Key_Left: -1, Qt.Key.Key_Right: 1}.get(e.key())
        if d is None:
            return super().keyPressEvent(e)
        self.changed.emit(self.items[(self.current + d) % len(self.items)][1])

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(T.SAND_DEEP))
        p.drawRoundedRect(QRectF(self.rect()), 16, 16)
        pill = self._rect(self._pos)
        p.setBrush(QColor(T.PLUM))
        p.drawRoundedRect(pill, 12, 12)
        if self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(T.AMBER), 2))
            p.drawRoundedRect(pill.adjusted(1, 1, -1, -1), 11, 11)
        p.setFont(T.font("label"))
        for i, (text, _) in enumerate(self.items):
            on = abs(self._pos - i) < 0.5  # chữ đổi màu khi viên chọn đi qua nửa tab
            p.setPen(QColor(T.CREAM if on else T.INK_SOFT))
            p.drawText(self._rect(i), Qt.AlignmentFlag.AlignCenter, text)
