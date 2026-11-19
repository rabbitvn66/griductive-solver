from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout
from .primitives import Panel, ProgressBar, label
from PySide6.QtCore import QRectF
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtGui import QIcon
from PySide6.QtGui import QPainter
from PySide6.QtGui import QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QWidget
from .. import theme as T


LOGO = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><circle cx="20" cy="20" r="13" fill="none" '
        'stroke="#FFF8E8" stroke-width="3.5"/><path d="M30 30 L42 42" stroke="#E8A93B" stroke-width="5" '
        'stroke-linecap="round"/><g fill="#FFF8E8"><ellipse cx="20" cy="23" rx="4.2" ry="3.4"/><circle cx="13.5" cy="17" r="2"/>'
        '<circle cx="18" cy="13.5" r="2"/><circle cx="23" cy="13.5" r="2"/><circle cx="27.5" cy="17" r="2"/></g></svg>')


def draw_logo(p: QPainter, svg: QSvgRenderer, size: float, disc: bool) -> None:
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(T.TEAL))
    if disc:
        p.drawEllipse(QRectF(0, 0, size, size))
    m = size * 0.15 if disc else 0
    svg.render(p, QRectF(m, m, size - 2 * m, size - 2 * m))


def app_icon() -> QIcon:
    """Icon cửa sổ/thanh tác vụ: đúng logo của game, vẽ nhiều cỡ để Windows chọn cỡ nét nhất."""
    svg, icon = QSvgRenderer(LOGO.encode()), QIcon()
    for s in (16, 24, 32, 48, 64, 128, 256):
        pm = QPixmap(s, s)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        draw_logo(p, svg, s, True)
        p.end()
        icon.addPixmap(pm)
    return icon


class Logo(QWidget):
    def __init__(self, size: int = 44, disc: bool = True):
        super().__init__()
        self._disc = disc
        self.setFixedSize(size, size)
        self._svg = QSvgRenderer(LOGO.encode())

    def paintEvent(self, _):
        draw_logo(QPainter(self), self._svg, self.width(), self._disc)


class HudHeader(Panel):
    """Thẻ đầu cột trái: logo, tên puzzle, bước, tiến độ."""

    def __init__(self):
        super().__init__(pad=(16, 14, 16, 16), gap=10)
        top = QHBoxLayout()
        top.setSpacing(10)
        top.addWidget(Logo())
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addWidget(label("Griductive", "title"))
        self.puzzle_name = label("", "caption", T.INK_SOFT)
        col.addWidget(self.puzzle_name)
        top.addLayout(col, 1)
        self.box.addLayout(top)
        stats = QHBoxLayout()
        self.step_label, self.solved_label = label("", "label"), label("", "label", T.TEAL)
        stats.addWidget(self.step_label)
        stats.addStretch(1)
        stats.addWidget(self.solved_label)
        self.box.addLayout(stats)
        self.progress = ProgressBar()
        self.box.addWidget(self.progress)
        self.setFixedHeight(142)

    def set_puzzle(self, puzzle_id: str, size: int) -> None:
        self.puzzle_name.setText(f"{puzzle_id} · lưới {size}×{size}")

    def set_progress(self, step: int, done: int, total: int) -> None:
        self.step_label.setText(f"Bước {step}")
        self.solved_label.setText(f"Đã giải {done}/{total}")
        self.progress.set_value(done / total)
