"""Hộp Cài đặt: toàn màn hình, âm thanh, giảm chuyển động, tốc độ Auto Solve, tự mở Sổ suy luận.
Mỗi thay đổi áp dụng và lưu ngay (không có nút Lưu); "Khôi phục mặc định" đặt lại tất cả."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QSlider, QVBoxLayout, QWidget

from .. import settings, sound
from .. import theme as T
from ..components import SegmentedTabs, Toggle, button, label
from ..components.action_bar import SPEEDS
from ..components.dialogs import Modal

SLIDER_QSS = (f"QSlider#volume::groove:horizontal {{ height:8px; border-radius:4px; background:{T.SAND_DEEP}; }}"
              f"QSlider#volume::sub-page:horizontal {{ border-radius:4px; background:{T.TEAL}; }}"
              f"QSlider#volume::handle:horizontal {{ width:22px; height:22px; margin:-8px 0; border-radius:11px; "
              f"background:{T.CREAM}; border:3px solid {T.TEAL}; }}"
              f"QSlider#volume::handle:horizontal:disabled {{ border-color:{T.EDGE}; }}"
              f"QSlider#volume::sub-page:horizontal:disabled {{ background:{T.EDGE}; }}")


class SettingsDialog(Modal):
    def __init__(self, parent: QWidget):
        super().__init__(parent, 540)
        self.panel.setStyleSheet("QFrame#panel { border-radius:28px; }")
        self.body.setSpacing(0)
        self.body.setContentsMargins(30, 26, 30, 24)
        title = label("Cài đặt", "display")
        title.setFont(T.font("display", 34 / 44))
        self.body.addWidget(title)
        self.body.addSpacing(4)
        self.body.addWidget(label("Thay đổi được áp dụng và lưu ngay.", "body", T.INK_SOFT))

        self.fullscreen = self._toggle("Toàn màn hình", "Phím tắt F11", "fullscreen", "Hiển thị")
        self.reduce = self._toggle("Giảm chuyển động", "Tắt hiệu ứng lật, rung, trượt và mờ chéo", "reduce_motion")
        self.sound = self._toggle("Hiệu ứng âm thanh", "Âm khi chọn, lật bài, gợi ý, sai và khi giải xong", "sound", "Âm thanh")
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setObjectName("volume")
        self.volume.setStyleSheet(SLIDER_QSS)
        self.volume.setRange(0, 100)
        self.volume.setValue(settings.get("volume"))
        self.volume.setFixedSize(180, 30)  # đủ cao cho núm 22px, không thì bị cắt cụt
        self.volume.valueChanged.connect(lambda v: settings.set("volume", v))
        self.volume.sliderReleased.connect(lambda: sound.play("select"))  # nghe thử mức âm lượng vừa chọn
        self._row("Âm lượng", "", self.volume)
        self.speed = SegmentedTabs([(name, str(i)) for i, (name, _) in enumerate(SPEEDS)])
        self.speed.setFixedWidth(280)
        self.speed.set_current(str(settings.get("auto_speed")), animate=False)
        self.speed.changed.connect(self._set_speed)
        self._section("Ván chơi")
        self._row("Tốc độ Auto Solve", "Đổi được cả khi đang chạy", self.speed)
        self.notes = self._toggle("Tự mở Sổ suy luận", "Khi bấm Auto Solve", "auto_open_notes")

        self.body.addSpacing(20)
        reset, done = button("Khôi phục mặc định", "sand"), button("Xong", "primary")
        reset.clicked.connect(self._reset)
        done.clicked.connect(self.accept)
        done.setDefault(True)
        row = QHBoxLayout()
        row.addWidget(reset)
        row.addStretch(1)
        row.addWidget(done)
        self.body.addLayout(row)
        self._sync_enabled()

    # -- dựng hàng --
    def _section(self, text: str) -> None:
        self.body.addSpacing(16)
        head = label(text.upper(), "chip", T.BERRY)
        head.setFont(T.font("chip", 14 / 12))  # cùng cỡ 14 với chữ thân ở các hộp khác (Cách chơi)
        self.body.addWidget(head)
        self.body.addSpacing(2)

    def _row(self, name: str, sub: str, control: QWidget, section: str | None = None) -> None:
        if section:
            self._section(section)
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addWidget(label(name, "lead"))  # 15px như tên mục ở Cách chơi / Menu
        if sub:
            col.addWidget(label(sub, "body", T.INK_SOFT))  # 14px: trước đây 12px nên nhỏ hơn các hộp khác
        row = QHBoxLayout()
        row.setContentsMargins(0, 8, 0, 8)
        row.addLayout(col, 1)
        row.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)
        self.body.addLayout(row)

    def _toggle(self, name: str, sub: str, key: str, section: str | None = None) -> Toggle:
        t = Toggle(bool(settings.get(key)))
        t.toggled.connect(lambda on, k=key: self._changed(k, on))
        self._row(name, sub, t, section)
        return t

    # -- áp dụng --
    def _changed(self, key: str, on: bool) -> None:
        if key == "fullscreen":
            self._win.set_fullscreen(on)  # _win là MainWindow; set_fullscreen lưu cài đặt
        else:
            settings.set(key, on)
        if key == "sound":
            self._sync_enabled()
            sound.play("select")

    def _set_speed(self, key: str) -> None:
        self.speed.set_current(key)
        self._win.game.actions.set_speed(int(key))

    def _sync_enabled(self) -> None:
        self.volume.setEnabled(self.sound.isChecked())

    def _reset(self) -> None:
        settings.reset()
        self._win.set_fullscreen(False)
        self._win.game.actions.set_speed(settings.get("auto_speed"))
        self.speed.set_current(str(settings.get("auto_speed")))
        self.volume.setValue(settings.get("volume"))
        for t, k in ((self.fullscreen, "fullscreen"), (self.reduce, "reduce_motion"), (self.sound, "sound"), (self.notes, "auto_open_notes")):
            t.setChecked(bool(settings.get(k)))
        self._sync_enabled()


def show_settings(parent: QWidget) -> None:
    SettingsDialog(parent).exec()
