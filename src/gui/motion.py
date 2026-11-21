"""Hạ tầng chuyển động dùng chung. Mọi animation mới đi qua `tween` để:
- có một chỗ duy nhất tôn trọng "tắt hiệu ứng" của hệ điều hành (design: prefers-reduced-motion),
- dùng chung thời lượng và đường cong, giữ cảm giác nhất quán.
"""
from typing import Callable

from PySide6.QtCore import QEasingCurve, QObject, QPoint, Qt, QVariantAnimation
from PySide6.QtGui import QPainter, QPixmap, QRegion
from PySide6.QtWidgets import QWidget

from . import theme as T

# Thời lượng (ms) theo mức: phản hồi tức thì, chuyển trạng thái, xuất hiện/biến mất của lớp phủ.
DUR_FAST, DUR, DUR_SLOW = 120, 180, 320
EASE_OUT = QEasingCurve.Type.OutCubic
EASE_IN_OUT = QEasingCurve.Type.InOutCubic


def stop(anim: QVariantAnimation | None) -> None:
    """Dừng animation của `tween` một cách an toàn, kể cả khi nó đã chạy xong và bị Qt xóa."""
    if anim is not None:
        try:
            anim.stop()
        except RuntimeError:
            pass


def tween(owner: QObject, start: float, end: float, ms: int, on_value: Callable[[float], None],
          on_done: Callable[[], None] | None = None, easing: QEasingCurve.Type = EASE_OUT) -> QVariantAnimation | None:
    """Chạy `on_value` từ start đến end trong `ms`. Khi người dùng tắt hiệu ứng: nhảy thẳng tới `end`, trả None.

    Giữ tham chiếu kết quả nếu cần dừng giữa chừng bằng `motion.stop(anim)`; animation tự xóa khi xong, nên KHÔNG gọi
    `anim.stop()` trực tiếp (đối tượng C++ đã bị xóa sẽ ném RuntimeError).
    """
    if T.reduced_motion():
        on_value(end)
        if on_done:
            on_done()
        return None
    a = QVariantAnimation(owner)
    a.setStartValue(float(start))
    a.setEndValue(float(end))
    a.setDuration(ms)
    a.setEasingCurve(easing)
    a.valueChanged.connect(lambda v: on_value(float(v)))
    if on_done:
        a.finished.connect(on_done)
    a.start(QVariantAnimation.DeletionPolicy.DeleteWhenStopped)
    return a


def snapshot(w: QWidget) -> QPixmap:
    """Ảnh chụp widget với nền TRONG SUỐT. `w.grab()` tô nền cửa sổ (palette Window = kem) đục lên vùng widget không tự vẽ."""
    dpr = w.devicePixelRatioF()
    pm = QPixmap(w.size() * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    w.render(pm, QPoint(), QRegion(), QWidget.RenderFlag.DrawChildren)
    return pm


class _Ghost(QWidget):
    """Ảnh chụp trạng thái cũ của một widget, nằm trên nó và mờ dần (tự vẽ, không dùng QGraphicsEffect)."""

    def __init__(self, host: QWidget, pm):
        super().__init__(host)
        self.pm, self.alpha = pm, 1.0
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setGeometry(host.rect())
        self.show()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setOpacity(self.alpha)
        p.drawPixmap(0, 0, self.pm)

    def fade(self, v: float) -> None:
        self.alpha = v
        self.update()


def crossfade(host: QWidget, change: Callable[[], None], ms: int = DUR_SLOW) -> None:
    """Chạy `change()` (đổi nội dung của host) rồi mờ dần từ ảnh cũ sang trạng thái mới.
    Host chưa hiện hoặc người dùng tắt hiệu ứng thì chỉ đổi tức thì."""
    if not host.isVisible() or T.reduced_motion():
        change()
        return
    ghost = _Ghost(host, host.grab())
    change()
    ghost.raise_()  # QStackedWidget nâng trang mới lên trên cùng khi đổi trang
    tween(ghost, 1, 0, ms, ghost.fade, lambda: (ghost.hide(), ghost.deleteLater()))
