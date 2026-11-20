"""Cài đặt của người chơi, lưu bằng QSettings (file ini trong %APPDATA%, không đụng registry).
Không import gì của giao diện để theme/sound/app dùng chung được. Test đổi `_store` sang file tạm."""
from PySide6.QtCore import QSettings

DEFAULTS: dict[str, bool | int] = {
    "fullscreen": False,       # toàn màn hình (F11)
    "sound": True,             # hiệu ứng âm thanh
    "volume": 70,              # 0..100
    "reduce_motion": False,    # tắt animation, như prefers-reduced-motion
    "auto_speed": 1,           # chỉ số trong action_bar.SPEEDS: 0 = 0.5×, 1 = 1×, 2 = 2×, 3 = 4×
    "auto_open_notes": True,   # Auto Solve tự mở Sổ suy luận
}
_store: QSettings | None = None


def _s() -> QSettings:
    global _store
    if _store is None:
        _store = QSettings(QSettings.Format.IniFormat, QSettings.Scope.UserScope, "Griductive", "Griductive Solver")
    return _store


def get(key: str) -> bool | int:
    d = DEFAULTS[key]
    return _s().value(key, d, type=type(d))  # ép kiểu: file ini lưu mọi thứ dạng chữ


def set(key: str, value: bool | int) -> None:  # noqa: A001 - tên theo QSettings
    assert key in DEFAULTS, key
    _s().setValue(key, value)


def reset() -> None:
    for k, v in DEFAULTS.items():
        _s().setValue(k, v)
