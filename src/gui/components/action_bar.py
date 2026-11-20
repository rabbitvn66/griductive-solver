"""Hàng nút dưới bàn: Hint, Auto Solve (tạm dừng được), tốc độ, trạng thái."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from .. import settings
from .. import theme as T
from ..backend import AutoStatus
from .buttons import button, set_variant

PILL = {  # trạng thái Auto Solve -> (nền, chữ)
    AutoStatus.IDLE: (T.CREAM, T.INK), AutoStatus.RUNNING: (T.AMBER, T.INK), AutoStatus.SOLVED: (T.TEAL, T.CREAM),
    AutoStatus.STUCK: (T.PLUM, T.CREAM), AutoStatus.INCONSISTENT: (T.BERRY, "#FFFFFF"), AutoStatus.ERROR: (T.BERRY, "#FFFFFF"),
}
SPEEDS = [("0.5×", 1600), ("1×", 800), ("2×", 400), ("4×", 200)]  # nhãn, ms giữa hai bước


class ActionBar(QWidget):
    hint = Signal()
    auto = Signal()
    speedChanged = Signal(int)  # ms giữa hai bước

    def __init__(self):
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        self.hint_btn = button("Hint", "amber", "bulb", key="H")
        self.hint_btn.setFont(T.font("label", 16 / 14))  # design: 16px
        self.hint_btn.clicked.connect(self.hint)
        self.auto_btn = button("Auto Solve", "primary", "play", key="A")
        self.auto_btn.setFont(T.font("label", 16 / 14))
        self.auto_btn.clicked.connect(self.auto)
        self._speed = settings.get("auto_speed")  # nhớ tốc độ lần trước
        self.speed_btn = button(f"Tốc độ {SPEEDS[self._speed][0]}", "light")
        self.speed_btn.setToolTip("Tốc độ Auto Solve, đổi được khi đang chạy")
        self.speed_btn.clicked.connect(self._cycle_speed)
        self.pill = QLabel()
        f = T.font("chip", 13 / 12)
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.5)  # design: 13px, 0.04em
        self.pill.setFont(f)
        self.pill.setFixedHeight(40)
        self.pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pill.setMinimumWidth(110)
        row.addStretch(1)
        for w in (self.hint_btn, self.auto_btn, self.speed_btn, self.pill):
            row.addWidget(w)
        row.addStretch(1)
        self.set_status(AutoStatus.IDLE)

    @property
    def delay_ms(self) -> int:
        return SPEEDS[self._speed][1]

    def _cycle_speed(self) -> None:
        self.set_speed((self._speed + 1) % len(SPEEDS))

    def set_speed(self, idx: int) -> None:
        self._speed = idx
        settings.set("auto_speed", idx)
        self.speed_btn.setText(f"Tốc độ {SPEEDS[idx][0]}")
        self.speedChanged.emit(self.delay_ms)

    def set_status(self, st: AutoStatus) -> None:
        bg, fg = PILL[st]
        self.pill.setText(st.value)
        self.pill.setStyleSheet(f"background:{bg}; color:{fg}; border-radius:20px; padding:0 16px;")
        running = st == AutoStatus.RUNNING
        set_variant(self.auto_btn, "amber" if running else "primary", "Tạm dừng" if running else "Auto Solve",
                    "pause" if running else "play")
