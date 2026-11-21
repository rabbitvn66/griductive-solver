"""Màu, thang chữ, nạp font và QSS dùng chung (theo design Cozy Detective Tabletop)."""
import os
from pathlib import Path

from PySide6.QtGui import QColor, QFont, QFontDatabase

from . import settings

FONT_DIR = Path(__file__).parent / "assets" / "fonts"

# Màu (design). Cream là mặt thẻ, felt là mặt bàn.
FELT = "#5E9484"
TEAL, TEAL_DARK = "#3D6A62", "#264742"
CREAM, SAND, SAND_DEEP, EDGE = "#FFF8E8", "#F6EAD0", "#F0E3C4", "#E4D2AE"
INK, INK_SOFT = "#2B2433", "#5B4F5E"
PLUM = "#4A3B63"
BERRY, BERRY_DARK = "#B8465F", "#7E2A3F"
AMBER, AMBER_DARK, AMBER_SOFT = "#E8A93B", "#A8731A", "#FBE7B8"
SKY, SKY_DARK = "#3B87C9", "#25679F"  # ô gốc của manh mối (không có trong design; game gốc dùng amber cho ô gốc, ta giữ xanh)
# Màu vai trò: cùng cách phân vai như game gốc (knotwise), nhưng sắc độ chỉnh về họ PLUM của dự án. Hue tím của game gốc (#9647C0, 279°) ngả hồng,
# PLUM (262°) lại quá tối để làm viền nên VIOLET là PLUM sáng lên; INDIGO là chàm giảm bão hòa (game gốc #2F2BB0).
VIOLET, INDIGO = "#7B5EA7", "#4D5B9C"
ROLE_COLORS = {"origin": SKY_DARK, "main": AMBER_DARK, "other": VIOLET}  # màu chữ trong câu manh mối, xem clue_text.clue_parts
PADS = ["#F3E6C8", "#E7EEDC", "#F6E1D8"]


def reduced_motion() -> bool:
    """Tắt mọi animation khi đặt GRIDUCTIVE_REDUCE_MOTION=1 hoặc bật "Giảm chuyển động" trong Cài đặt
    (tương đương prefers-reduced-motion của design). Không đọc cài đặt "hiệu ứng" của Windows: nhiều máy tắt nó
    để tăng tốc, khiến game mất hết chuyển động mà không biết."""
    return os.environ.get("GRIDUCTIVE_REDUCE_MOTION") == "1" or bool(settings.get("reduce_motion"))


def qc(hex_: str, alpha: float = 1.0) -> QColor:
    c = QColor(hex_)
    c.setAlphaF(alpha)
    return c


# Thang chữ: (family, px, weight). Chỉ dùng các vai trò này để thứ bậc nhất quán.
SERIF, SANS = "Fraunces", "Nunito"
ROLES = {
    "display": (SERIF, 44, QFont.Weight.Bold),
    "title": (SERIF, 22, QFont.Weight.Bold),
    "subtitle": (SERIF, 18, QFont.Weight.Bold),
    "name": (SERIF, 17, QFont.Weight.Bold),
    "body": (SANS, 14, QFont.Weight.Bold),
    "label": (SANS, 14, QFont.Weight.ExtraBold),
    "lead": (SANS, 15, QFont.Weight.ExtraBold),
    "caption": (SANS, 12, QFont.Weight.Bold),
    "chip": (SANS, 12, QFont.Weight.ExtraBold),
}


def load_fonts() -> None:
    for f in sorted(FONT_DIR.glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(f))


def font(role: str, scale: float = 1.0, min_px: int = 0) -> QFont:
    family, px, weight = ROLES[role]
    # Fallback cho ký hiệu logic (∧ ⇒ ¬) mà Nunito/Fraunces không có.
    f = QFont([family, "Segoe UI", "Segoe UI Symbol", "Cambria Math", "DejaVu Sans"])
    f.setPixelSize(max(min_px, round(px * scale)))
    f.setWeight(weight)
    # Font tĩnh tạo từ bản variable không có hint: tắt hinting để nét liền, không răng cưa/đứt trên Windows.
    f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    f.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)
    return f


QSS = f"""
QToolTip {{ background:{INK}; color:{CREAM}; border:0; padding:6px 8px; }}
QFrame#panel {{ background:{CREAM}; border-radius:20px; }}
QScrollArea {{ border:0; background:transparent; }}
QScrollBar:vertical {{ background:transparent; width:10px; margin:2px; }}
QScrollBar::handle:vertical {{ background:#D9C79F; border-radius:4px; min-height:30px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height:0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background:transparent; }}
QDialog {{ background:{CREAM}; }}
"""
