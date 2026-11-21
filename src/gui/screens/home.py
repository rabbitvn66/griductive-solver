"""Menu chính theo design (board0): tiêu đề lớn, hai nhóm thẻ bài xòe, ba nhóm nút, dải trạng thái, gợi ý phím."""
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .. import theme as T
from ..animals import PALETTE
from ..components import Felt, KeyHints, Logo, button, label
from ..components.board import animal_renderer

BACK, BACK_RING = "#4A3B63", "#5C4B78"
# (x, y, góc xoay, thứ tự vẽ, thẻ): thẻ là None (lưng bài) hoặc (loài, tông, tên, nghề, màu nền ảnh)
LEFT_FAN = [(0, 40, -14, 1, None), (92, 0, -2, 2, None), (184, 44, 10, 3, ("cat", 0, "Mochi", "Bác sĩ", "#F3E6C8"))]
RIGHT_FAN = [(0, 44, -10, 3, ("owl", 0, "Marlowe", "Thủ thư", "#F6E1D8")), (92, 0, 2, 2, None), (184, 40, 14, 1, None)]


class ShadowLabel(QLabel):
    """Chữ có bóng đổ cứng (text-shadow của design). shadow: danh sách (dịch xuống px, màu, alpha)."""

    def __init__(self, text: str, role: str, px: int, color: str, shadow: list[tuple[float, str, float]], spacing: float = 0):
        super().__init__(text)
        f = T.font(role)
        f.setPixelSize(px)
        if spacing:
            f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
        self.setFont(f)
        self._color, self._shadow = color, shadow
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedHeight(round(QFontMetrics(f).height() * 1.02))
        self.setFixedWidth(QFontMetrics(f).horizontalAdvance(text) + 16)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        p.setFont(self.font())
        for dy, col, alpha in self._shadow:
            p.setPen(T.qc(col, alpha))
            p.drawText(self.rect().translated(0, dy), Qt.AlignmentFlag.AlignCenter, self.text())
        p.setPen(QColor(self._color))
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.text())


class HomePage(Felt):
    play = Signal()
    resume = Signal()
    rules = Signal()
    openFile = Signal()
    quit = Signal()
    settings = Signal()

    def __init__(self):
        super().__init__()
        # nút nổi góc trên phải, cùng kiểu thanh công cụ của màn chơi; đặt tay trong resizeEvent
        self.settings_btn = button("Cài đặt", "light", "settings")
        self.settings_btn.setParent(self)
        self.settings_btn.setFont(T.font("lead"))
        self.settings_btn.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.settings_btn.clicked.connect(self.settings)
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 34, 0, 22)
        col.setSpacing(0)
        col.addLayout(self._centered(self._brand()))
        col.addSpacing(4)
        col.addLayout(self._centered(ShadowLabel("Griductive", "display", 104, T.CREAM, [(14, "#183028", .3), (4, "#2E243C", .35)])))
        col.addLayout(self._centered(ShadowLabel("Lật từng ô, suy luận từng bước.", "label", 22, T.CREAM, [(1, "#000000", .25)])))
        col.addStretch(1)
        # menu 380 x 54, ba nhóm cách nhau 22, trong nhóm cách nhau 12
        menu = QVBoxLayout()
        menu.setSpacing(22)
        menu.setContentsMargins(0, 0, 0, 0)
        self.resume_btn = self._btn("Tiếp tục ván đang chơi", "amber", "open", self.resume)
        new = self._btn("Ván mới", "teal_ring", "play", self.play)
        opn = self._btn("Mở puzzle…", "sand", "folder", self.openFile)
        rules = self._btn("Cách chơi", "sand", "book", self.rules)
        quit_ = self._btn("Thoát", "dark", "exit", self.quit)
        self.buttons = [self.resume_btn, new, opn, rules, quit_]
        for group in ([self.resume_btn, new], [opn, rules], [quit_]):
            g = QVBoxLayout()
            g.setSpacing(12)
            for b in group:
                g.addWidget(b)
            menu.addLayout(g)
        mw = QWidget()
        mw.setFixedWidth(380)
        mw.setLayout(menu)
        col.addLayout(self._centered(mw))
        col.addStretch(4)
        # dải trạng thái ván đang chơi
        self.status = QLabel()
        self.status.setFont(T.font("caption", 13 / 12))
        self.status.setFixedHeight(36)
        self.status.setStyleSheet(f"background:rgba(30,44,40,0.6); color:{T.CREAM}; border-radius:18px; padding:0 18px;")
        col.addLayout(self._centered(self.status))
        col.addSpacing(18)
        col.addLayout(self._centered(KeyHints([("↑ ↓", "Chọn"), ("Enter", "Xác nhận"), ("Esc", "Thoát")])))
        self.set_resumable(False)

    @staticmethod
    def _centered(w: QWidget) -> QHBoxLayout:
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(w)
        row.addStretch(1)
        return row

    @staticmethod
    def _brand() -> QWidget:
        w = QWidget()
        row = QHBoxLayout(w)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(14)
        row.addWidget(Logo(52, disc=False))
        row.addWidget(ShadowLabel("GRID DEDUCTIVE", "chip", 15, T.CREAM, [(1, "#000000", .25)], spacing=3.0))  # 0.2em
        return w

    @staticmethod
    def _btn(text: str, variant: str, icon_name: str, signal) -> QPushButton:
        b = button(text, variant, icon_name)
        b.setMinimumHeight(58)  # mặt 54 + gờ 4
        b.setFont(T.font("lead", 20 / 15))
        b.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        b.clicked.connect(signal)
        return b

    def set_resumable(self, on: bool, info: str = "") -> None:
        self.resume_btn.setVisible(on)
        self.status.setVisible(on)
        self.status.setText(info)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.settings_btn.adjustSize()
        self.settings_btn.move(self.width() - 20 - self.settings_btn.width(), 20)
        self.settings_btn.raise_()

    # -- bàn phím (gợi ý ở đáy màn hình) --
    def showEvent(self, e):
        super().showEvent(e)
        (self.resume_btn if self.resume_btn.isVisibleTo(self) else self.buttons[1]).setFocus()

    def keyPressEvent(self, e):
        k = e.key()
        vis = [b for b in self.buttons if b.isVisibleTo(self)]
        cur = next((i for i, b in enumerate(vis) if b.hasFocus()), -1)
        if k in (Qt.Key.Key_Down, Qt.Key.Key_Up):
            vis[(cur + (1 if k == Qt.Key.Key_Down else -1)) % len(vis)].setFocus()
        elif k in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and cur >= 0:
            vis[cur].click()
        elif k == Qt.Key.Key_Escape:
            self.quit.emit()
        else:
            super().keyPressEvent(e)

    # -- thẻ bài xòe hai bên (trang trí) --
    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing
                         | QPainter.RenderHint.SmoothPixmapTransform)
        top = round(self.height() * 330 / 900)
        self._fan(p, LEFT_FAN, 92, top)
        self._fan(p, RIGHT_FAN, self.width() - 92 - 334, top)

    @staticmethod
    def _fan(p: QPainter, cards, x0: int, y0: int) -> None:
        w, h = 150, 176
        for x, y, ang, _, face in sorted(cards, key=lambda c: c[3]):
            p.save()
            p.translate(x0 + x + w / 2, y0 + y + h / 2)
            p.rotate(ang)
            r = QRectF(-w / 2, -h / 2, w, h)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(T.qc("#0E1C18", .35))
            p.drawRoundedRect(r.translated(0, 12), 18, 18)
            if face is None:
                p.setBrush(QColor(BACK))
                p.drawRoundedRect(r, 18, 18)
                p.setBrush(T.qc("#FFF8E8", .16))
                for dy in range(int(r.top()) + 10, int(r.bottom()) - 6, 12):
                    for dx in range(int(r.left()) + 10, int(r.right()) - 6, 12):
                        p.drawEllipse(dx - 1, dy - 1, 2, 2)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(QColor(BACK_RING), 5))
                p.drawRoundedRect(r.adjusted(2.5, 2.5, -2.5, -2.5), 16, 16)
                p.setPen(QColor(T.AMBER))
                p.setFont(T.font("display", 64 / 44))
                p.drawText(r, Qt.AlignmentFlag.AlignCenter, "?")
            else:
                sp, tone, name, job, pad = face
                p.setBrush(QColor(T.CREAM))
                p.drawRoundedRect(r, 18, 18)
                pr = QRectF(r.x() + 10, r.y() + 10, w - 20, 84)
                p.setBrush(QColor(pad))
                p.drawRoundedRect(pr, 12, 12)
                animal_renderer(sp, PALETTE[sp][tone]).render(p, QRectF(pr.center().x() - 31, pr.center().y() - 31, 62, 62))
                p.setPen(QColor(T.INK))
                p.setFont(T.font("name", 18 / 17))
                p.drawText(QRectF(r.x() + 10, pr.bottom() + 8, w - 20, 22), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, name)
                p.setPen(QColor(T.INK_SOFT))
                p.setFont(T.font("caption"))
                p.drawText(QRectF(r.x() + 10, pr.bottom() + 30, w - 20, 16), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, job)
            p.restore()
