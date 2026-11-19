from PySide6.QtCore import QRectF
from PySide6.QtCore import QSize
from PySide6.QtCore import Qt
from PySide6.QtCore import QTimer
from PySide6.QtGui import QColor
from PySide6.QtGui import QFontMetrics
from PySide6.QtGui import QPainter
from PySide6.QtGui import QPen
from PySide6.QtGui import QPixmap
from PySide6.QtGui import QRadialGradient
from PySide6.QtWidgets import QFrame
from PySide6.QtWidgets import QHBoxLayout
from PySide6.QtWidgets import QGraphicsDropShadowEffect
from PySide6.QtWidgets import QLabel
from PySide6.QtWidgets import QScrollArea
from PySide6.QtWidgets import QSizePolicy
from PySide6.QtWidgets import QVBoxLayout
from PySide6.QtWidgets import QWidget
from .. import theme as T


def shadow(w: QWidget, blur: int = 26, dy: int = 10, alpha: float = 0.28) -> None:
    fx = QGraphicsDropShadowEffect(w)
    fx.setBlurRadius(blur)
    fx.setOffset(0, dy)
    fx.setColor(T.qc("#183028", alpha))
    w.setGraphicsEffect(fx)


class Panel(QFrame):
    def __init__(self, parent=None, pad: tuple[int, int, int, int] = (18, 16, 18, 16), gap: int = 10):
        super().__init__(parent)
        self.setObjectName("panel")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(*pad)
        self.box.setSpacing(gap)
        shadow(self)


def fit_height(card: QWidget, width: int) -> None:
    """Đặt chiều cao tối thiểu theo bề rộng đã biết. QScrollArea ép nội dung về chiều cao viewport và
    QLabel xuống dòng chỉ báo tối thiểu 1 dòng, nên thẻ trong vùng cuộn bị nén nếu không làm bước này."""
    h = card.layout().heightForWidth(width)
    if h > 0:
        card.setMinimumHeight(h)


def refit_scroll(inner: QWidget) -> None:
    """Sau khi dựng lại nội dung vùng cuộn: QScrollArea không tự nới khi minimumSizeHint đổi.
    Phải đo ở vòng lặp sự kiện kế tiếp: widget con mới thêm còn "ẩn" nên layout.minimumSize() đang bằng 0."""
    inner.setMinimumHeight(0)
    QTimer.singleShot(0, inner, lambda: inner.setMinimumHeight(inner.layout().minimumSize().height()))


def scroll_area(inner: QWidget) -> QScrollArea:
    # Selector theo objectName: stylesheet không selector sẽ lan xuống mọi widget con (làm mất nền nút).
    inner.setObjectName("scrollInner")
    inner.setStyleSheet("QWidget#scrollInner { background:transparent; }")
    sa = QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QFrame.Shape.NoFrame)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    sa.setStyleSheet("QScrollArea { background:transparent; }")
    sa.viewport().setAutoFillBackground(False)
    sa.setWidget(inner)
    return sa


def label(text: str = "", role: str = "body", color: str = T.INK, wrap: bool = False) -> QLabel:
    lb = QLabel(text)
    lb.setFont(T.font(role))
    lb.setStyleSheet(f"color:{color}; background:transparent;")
    lb.setWordWrap(wrap)
    if wrap:
        lb.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        pol = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        pol.setHeightForWidth(True)  # setSizePolicy ghi đè cờ QLabel tự bật khi wordWrap
        lb.setSizePolicy(pol)
    return lb


def chip(text: str, bg: str, fg: str, h: int = 22) -> QLabel:
    lb = QLabel(text)
    lb.setFont(T.font("chip"))
    lb.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lb.setFixedHeight(h)
    lb.setStyleSheet(f"background:{bg}; color:{fg}; border-radius:{h // 2}px; padding:0 10px;")
    return lb


def clear(layout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        if (w := item.widget()) is not None:
            # hide() để không vẽ bóng ma trước khi deleteLater chạy. Không dùng setParent(None): widget đang hiện bị
            # tách thành cửa sổ cấp cao nhất, Windows tạo cửa sổ native thoáng qua (nhấp nháy cửa sổ "python").
            w.hide()
            w.deleteLater()
        elif item.layout():
            clear(item.layout())


class ElidedLabel(QLabel):
    """Một dòng, tự rút gọn bằng … khi hẹp; tooltip giữ toàn văn."""

    def __init__(self, text: str = "", role: str = "body", color: str = T.INK):
        super().__init__()
        self._full = text
        self.setFont(T.font(role))
        self._color = color
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

    def set_text(self, text: str) -> None:
        self._full = text
        self.setToolTip(text)
        self.update()

    def minimumSizeHint(self) -> QSize:
        return QSize(0, QFontMetrics(self.font()).height())

    sizeHint = minimumSizeHint

    def paintEvent(self, _):
        p = QPainter(self)
        p.setFont(self.font())
        p.setPen(QColor(self._color))
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                   QFontMetrics(self.font()).elidedText(self._full, Qt.TextElideMode.ElideRight, self.width()))


class ProgressBar(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(10)
        self.value = 0.0

    def set_value(self, v: float) -> None:
        self.value = max(0.0, min(1.0, v))
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        r = QRectF(self.rect())
        p.setBrush(QColor("#EADDBC"))
        p.drawRoundedRect(r, 5, 5)
        p.setBrush(QColor(T.TEAL))
        p.drawRoundedRect(QRectF(0, 0, max(10.0, r.width() * self.value), r.height()), 5, 5) if self.value else None


class Felt(QWidget):
    """Mặt bàn nỉ (design): nền xanh, quầng sáng giữa, tối dần ra mép, chấm li ti. Cache theo kích thước."""

    def __init__(self):
        super().__init__()
        self._pm: QPixmap | None = None

    def resizeEvent(self, e):
        self._pm = None
        super().resizeEvent(e)

    def paintEvent(self, _):
        if self._pm is None or self._pm.size() != self.size():
            self._pm = self._render(self.width(), self.height())
        QPainter(self).drawPixmap(0, 0, self._pm)

    @staticmethod
    def _render(w: int, h: int) -> QPixmap:
        pm = QPixmap(max(w, 1), max(h, 1))
        p = QPainter(pm)
        rect = QRectF(0, 0, w, h)
        big = max(w, h)
        p.fillRect(rect, QColor(T.FELT))
        glow = QRadialGradient(w * .5, h * .46, big * .55)
        glow.setColorAt(0, T.qc("#FFE2A0", .30))
        glow.setColorAt(1, T.qc("#FFE2A0", 0))
        p.fillRect(rect, glow)
        vig = QRadialGradient(rect.center(), big * .75)
        vig.setColorAt(.5, T.qc("#2E564E", 0))
        vig.setColorAt(1, T.qc("#2E564E", .6))
        p.fillRect(rect, vig)
        p.setPen(QPen(T.qc("#FFFFFF", .07), 1.6))
        for y in range(7, h, 14):
            for x in range(7, w, 14):
                p.drawPoint(x, y)
        p.end()
        return pm


class KeyHints(QFrame):
    def __init__(self, hints: list[tuple[str, str]]):
        super().__init__()
        self.setObjectName("hints")
        self.setFixedHeight(40)
        self.setStyleSheet("QFrame#hints { background:rgba(30,44,40,0.6); border-radius:20px; }")
        row = QHBoxLayout(self)
        row.setContentsMargins(22, 0, 22, 0)
        row.setSpacing(22)
        for key, text in hints:
            cap = QLabel(key)
            cap.setFont(T.font("chip"))
            cap.setMinimumWidth(24)
            cap.setFixedHeight(22)
            cap.setAlignment(Qt.AlignmentFlag.AlignCenter)
            cap.setStyleSheet(f"background:rgba(255,248,232,0.2); color:{T.CREAM}; border-radius:6px; padding:0 6px;")
            cell = QHBoxLayout()
            cell.setSpacing(8)
            cell.addWidget(cap)
            cell.addWidget(label(text, "caption", T.CREAM))
            row.addLayout(cell)
