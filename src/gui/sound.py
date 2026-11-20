"""Hiệu ứng âm thanh. `play(name)` không làm gì khi tắt âm trong Cài đặt. Các file WAV do tools/make_sounds.py sinh ra."""
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtMultimedia import QSoundEffect

from . import settings

DIR = Path(__file__).parent / "assets" / "sounds"
NAMES = ("select", "flip", "reject", "hint", "solved")
_fx: dict[str, QSoundEffect] = {}


def _make(name: str) -> QSoundEffect:
    fx = QSoundEffect()
    fx.setSource(QUrl.fromLocalFile(str(DIR / f"{name}.wav")))
    return fx


def play(name: str) -> None:
    if not settings.get("sound"):
        return
    fx = _fx.get(name) or _fx.setdefault(name, _make(name))  # giữ tham chiếu, không thì Qt thu dọn trước khi phát xong
    fx.setVolume(settings.get("volume") / 100)
    fx.play()


def warm_up() -> None:
    """Dựng thiết bị âm thanh lúc khởi động bằng một tiếng im lặng. Không làm vậy thì lần phát thật đầu tiên
    (bấm thẻ/lật bài) làm vòng sự kiện đứng hình khoảng 1 giây (đo trên backend thật)."""
    if not settings.get("sound"):
        return
    for name in NAMES:
        _fx.setdefault(name, _make(name))
    _fx["select"].setVolume(0)
    _fx["select"].play()
