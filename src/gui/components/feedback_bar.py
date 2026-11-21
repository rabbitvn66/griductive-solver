from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QFrame
from PySide6.QtWidgets import QHBoxLayout
from PySide6.QtWidgets import QLabel
from PySide6.QtWidgets import QVBoxLayout
from .. import motion
from .. import theme as T
from .primitives import ElidedLabel, shadow


BAR_STYLES = {
    "idle": (T.CREAM, T.INK, T.PLUM, T.CREAM, None),
    "ACCEPTED": (T.TEAL, T.CREAM, T.CREAM, T.TEAL_DARK, None),
    "NOT_PROVABLE": (T.AMBER, T.INK, T.INK, T.CREAM, None),
    "CONTRADICTED": (T.BERRY, "#FFFFFF", "#FFFFFF", T.BERRY_DARK, None),
    "INCONSISTENT": (T.CREAM, T.INK, T.BERRY, "#FFFFFF", T.BERRY),
    "HINT": (T.AMBER_SOFT, T.INK, T.AMBER, T.INK, None),
    "STUCK": (T.PLUM, T.CREAM, T.CREAM, T.PLUM, None),
    "SOLVED": (T.TEAL, T.CREAM, T.CREAM, T.TEAL_DARK, None),
    "ERROR": (T.BERRY, "#FFFFFF", "#FFFFFF", T.BERRY_DARK, None),
}


class FeedbackBar(QFrame):
    def __init__(self):
        super().__init__()
        self.setObjectName("bar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedHeight(52)  # design: 540 x 52, bo 26
        self.setMaximumWidth(540)
        row = QHBoxLayout(self)
        row.setContentsMargins(8, 0, 16, 0)
        row.setSpacing(12)
        self.chip = QLabel()
        f = T.font("chip")
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.0)  # 0.08em
        self.chip.setFont(f)
        self.chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.chip.setFixedHeight(24)
        col = QVBoxLayout()
        col.setSpacing(0)
        col.setContentsMargins(0, 0, 0, 0)
        self.title, self.detail = ElidedLabel("", "lead"), ElidedLabel("", "caption")
        col.addWidget(self.title)
        col.addWidget(self.detail)
        row.addWidget(self.chip)
        row.addLayout(col, 1)
        shadow(self, 22, 8, 0.3)
        self.set("idle", "Sẵn sàng", "Chọn một ô để kết luận hoặc xem manh mối", "")

    def set(self, kind: str, code: str, title: str, detail: str = "") -> None:
        state = (kind, code, title, detail)
        if state == getattr(self, "_state", None):
            return
        self._state = state
        motion.crossfade(self, lambda: self._apply(*state), motion.DUR)

    def _apply(self, kind: str, code: str, title: str, detail: str) -> None:
        bg, fg, cbg, cfg, edge = BAR_STYLES[kind]
        border = f"border:2px solid {edge};" if edge else "border:0;"
        self.setStyleSheet(f"QFrame#bar {{ background:{bg}; border-radius:26px; {border} }}")
        self.chip.setStyleSheet(f"background:{cbg}; color:{cfg}; border-radius:12px; padding:0 12px;")
        self.chip.setText(code.upper())  # design: chữ hoa
        self.title._color = self.detail._color = fg
        self.title.set_text(title)
        self.detail.set_text(detail)
        self.detail.setVisible(bool(detail))
