from PySide6.QtCore import QRectF
from PySide6.QtCore import QSize
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtGui import QFontMetrics
from PySide6.QtGui import QIcon
from PySide6.QtGui import QPainter
from PySide6.QtGui import QPainterPath
from PySide6.QtGui import QPen
from PySide6.QtGui import QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QPushButton
from .. import motion
from .. import theme as T


_ICONS = {
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "restart": '<path d="M3 12a9 9 0 1 0 3-6.7"/><path d="M3 4v5h5"/>',
    "book": '<path d="M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3z"/><path d="M9 9h6M9 13h6"/>',
    "bulb": '<path d="M9 18h6M10 21h4"/><path d="M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3z"/>',
    "play": '<path d="M7 5l12 7-12 7z" fill="{c}"/>',
    "pause": '<path d="M9 5v14M15 5v14"/>',
    "stop": '<rect x="6" y="6" width="12" height="12" rx="2" fill="{c}"/>',
    "close": '<path d="M6 6l12 12M18 6L6 18"/>',
    "menu": '<path d="M4 7h16M4 12h16M4 17h16"/>',
    "exit": '<path d="M10 4H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h4"/><path d="M15 8l4 4-4 4M19 12H9"/>',
    "settings": '<path d="M4 7h9M19 7h1M4 12h3M13 12h7M4 17h11M19 17h1"/><circle cx="16" cy="7" r="2.3"/><circle cx="10" cy="12" r="2.3"/><circle cx="17" cy="17" r="2.3"/>',
    "info":'<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.5"/>',
    "back":'<path d="M15 5l-7 7 7 7"/>',
    "open": '<path d="M5 12h14M13 6l6 6-6 6"/>',
}

_ICON_COLOR = {"primary": T.CREAM, "danger": "#FFFFFF", "amber": T.INK, "light": T.INK, "sand": T.INK, "plum": T.CREAM, "ghost": T.INK_SOFT, "glass": T.CREAM, "teal_ring": T.CREAM, "dark": T.CREAM, "slate": T.CREAM}

def icon(name: str, color: str, px: int = 20) -> QIcon:
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
           f'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">{_ICONS[name].replace("{c}", color)}</svg>')
    pm = QPixmap(px * 2, px * 2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    QSvgRenderer(svg.encode()).render(p)
    p.end()
    pm.setDevicePixelRatio(2)
    return QIcon(pm)

# Nút theo design: một viên thuốc đầy đủ (mặt) đặt trên một viên thuốc cùng kích thước lệch xuống `lip` px
# (box-shadow 0 Npx 0 của design). Không dùng QSS border-bottom + border-radius vì gờ dưới thành hình lưỡi
# liềm, hở hai đầu và lộ nền.
# variant -> (nền, chữ, màu gờ dưới, độ dày gờ, viền trong, cao mặt mặc định)
VARIANTS = {
    "primary": (T.TEAL, T.CREAM, T.TEAL_DARK, 4, None, 52),
    "danger": (T.BERRY, "#FFFFFF", T.BERRY_DARK, 4, None, 52),
    "amber": (T.AMBER, T.INK, T.AMBER_DARK, 4, None, 52),
    "light": (T.CREAM, T.INK, "#CDBB93", 3, None, 48),
    "sand": (T.SAND, T.INK, "#D9C79F", 3, T.EDGE, 48),
    "plum": (T.PLUM, T.CREAM, "#2E2340", 3, None, 48),
    "teal_ring": (T.TEAL, T.CREAM, T.TEAL_DARK, 4, T.AMBER, 52),  # Menu chính: Ván mới
    "dark": (T.qc("#1E2C28", .55), T.CREAM, T.qc("#000000", .22), 4, T.qc("#FFF8E8", .35), 52),  # Menu chính: Thoát
    "slate": ("#3B4A46", T.CREAM, "#26302D", 4, None, 52),  # lối thoát trên thẻ cream (Về menu chính)
    "ghost": (None, T.INK_SOFT, None, 0, None, 40),
    "glass": ("rgba", T.CREAM, None, 0, None, 40),
}
OFF = ("#E4D8C0", "#6B5F6C", "#B3A583")  # nền, chữ (design), chữ của nút ghost khi disabled


class PillButton(QPushButton):
    def __init__(self, text: str = ""):
        super().__init__(text)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self._h, self._anim = 0.0, None  # mức hover 0..1, nội suy theo thời gian

    def _hover_to(self, end: float) -> None:
        motion.stop(self._anim)
        self._anim = motion.tween(self, self._h, end, motion.DUR_FAST, self._set_h)

    def _set_h(self, v: float) -> None:
        self._h = v
        self.update()

    def enterEvent(self, e):
        super().enterEvent(e)
        self._hover_to(1.0)

    def leaveEvent(self, e):
        super().leaveEvent(e)
        self._hover_to(0.0)

    def _spec(self):
        return VARIANTS.get(self.property("variant") or "primary", VARIANTS["primary"])

    def _lip(self) -> int:
        return 0 if self.property("flat") else self._spec()[3]

    def _gap(self) -> int:
        return 8 if self.text() and not self.icon().isNull() else 0

    def _cap_w(self) -> int:
        key = self.property("key")
        return max(24, QFontMetrics(T.font("chip")).horizontalAdvance(key) + 12) if key else 0

    def sizeHint(self) -> QSize:
        _, _, _, lip, _, face = self._spec()
        h = max(face + self._lip(), self.minimumHeight())
        tw = QFontMetrics(self.font()).horizontalAdvance(self.text())
        iw = self.iconSize().width() + self._gap() if not self.icon().isNull() else 0
        iw += self._cap_w() + 8 if self.property("key") else 0
        pad = ((h - self._lip()) // 2 - 2) * 2 if self.text() else 24
        return QSize(tw + iw + pad, h)

    minimumSizeHint = sizeHint

    def paintEvent(self, _):
        bg, fg, edge, _, ring, _ = self._spec()
        lip = self._lip()
        on = self.isEnabled()
        ghost = bg in (None, "rgba")
        if not on:  # design: nút disabled phẳng, không gờ
            bg, fg, edge = (None if ghost else OFF[0]), OFF[2] if ghost else OFF[1], None
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        down = self.isDown() and on
        fh = self.height() - lip
        dy = max(lip - 1, 0) if down else 0
        face = QRectF(0, dy, self.width(), fh)
        r = self.property("radius") or fh / 2
        if lip and edge:
            p.setBrush(QColor(edge))
            p.drawRoundedRect(QRectF(0, lip, self.width(), fh), r, r)
        h = self._h if on else 0.0
        if bg == "rgba":
            p.setBrush(T.qc(T.CREAM, 0.16 + 0.12 * h))
            p.drawRoundedRect(face, r, r)
        elif bg is None:
            if h:
                p.setBrush(T.qc(T.SAND_DEEP, h))
                p.drawRoundedRect(face, r, r)
        else:
            p.setBrush(QColor(bg))
            p.drawRoundedRect(face, r, r)
            if h and not down:  # sáng lên nhẹ khi rê chuột
                p.setBrush(T.qc("#FFFFFF", 0.10 * h))
                p.drawRoundedRect(face, r, r)
        if ring and on:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(ring), 2))
            p.drawRoundedRect(face.adjusted(1, 1, -1, -1), r - 1, r - 1)
        if self.hasFocus() and self.focusPolicy() == Qt.FocusPolicy.TabFocus and on:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(T.AMBER), 2))
            p.drawRoundedRect(face.adjusted(1, 1, -1, -1), r - 1, r - 1)
        # nội dung: icon + chữ, canh giữa mặt nút
        p.setFont(self.font())
        p.setPen(QColor(fg))
        fm = QFontMetrics(self.font())
        text = fm.elidedText(self.text(), Qt.TextElideMode.ElideRight, int(self.width() - 16))
        iw = self.iconSize().width() if not self.icon().isNull() else 0
        key, cap_w = self.property("key"), self._cap_w()
        total = iw + self._gap() + fm.horizontalAdvance(text) + (8 + cap_w if key else 0)
        x = (self.width() - total) / 2
        if iw:
            pm = self.icon().pixmap(self.iconSize(), QIcon.Mode.Normal if on else QIcon.Mode.Disabled)
            p.drawPixmap(int(x), int(dy + (fh - self.iconSize().height()) / 2), pm)
            x += iw + self._gap()
        if text:
            p.drawText(QRectF(x, dy, fm.horizontalAdvance(text) + 2, fh), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, text)
        if key:  # keycap phím tắt (design): ô 22px có vạch đáy
            cx = x + fm.horizontalAdvance(text) + 8
            cap = QRectF(cx, dy + (fh - 22) / 2, cap_w, 22)
            light = QColor(fg).lightness() > 128
            path = QPainterPath()
            path.addRoundedRect(cap, 6, 6)
            p.save()
            p.setClipPath(path)
            p.fillPath(path, T.qc("#FFF8E8", .22) if light else T.qc("#2B2433", .10))
            p.fillRect(QRectF(cap.x(), cap.bottom() - 2, cap.width(), 2), T.qc("#000000", .25) if light else T.qc("#2B2433", .28))
            p.restore()
            p.setFont(T.font("chip"))
            p.drawText(cap.adjusted(0, -1, 0, -1), Qt.AlignmentFlag.AlignCenter, key)


def button(text: str, variant: str = "primary", icon_name: str | None = None, key: str | None = None) -> QPushButton:
    b = PillButton(text)
    b.setProperty("variant", variant)
    if key:
        b.setProperty("key", key)
    b.setFont(T.font("label"))
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setFocusPolicy(Qt.FocusPolicy.TabFocus)  # viền focus chỉ hiện khi dùng phím Tab
    if icon_name:
        b.setIcon(icon(icon_name, _ICON_COLOR.get(variant, T.INK)))
        b.setIconSize(QSize(20, 20))
    return b


def set_variant(b: QPushButton, variant: str, text: str | None = None, icon_name: str | None = None) -> None:
    b.setProperty("variant", variant)
    if text is not None:
        b.setText(text)
    if icon_name:
        b.setIcon(icon(icon_name, _ICON_COLOR.get(variant, T.INK)))
    b.updateGeometry()
    b.update()
