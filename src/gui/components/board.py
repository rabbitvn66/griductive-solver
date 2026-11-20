import math
from dataclasses import dataclass, field
from PySide6.QtCore import QEvent
from PySide6.QtCore import QPointF
from PySide6.QtCore import QRectF
from PySide6.QtCore import Qt
from PySide6.QtCore import QVariantAnimation
from PySide6.QtCore import Signal
from PySide6.QtGui import QBrush
from PySide6.QtGui import QColor
from PySide6.QtGui import QConicalGradient
from PySide6.QtGui import QFontMetrics
from PySide6.QtGui import QKeyEvent
from PySide6.QtGui import QPainter
from PySide6.QtGui import QPainterPath
from PySide6.QtGui import QPen
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QToolTip
from PySide6.QtWidgets import QWidget
from ...contracts.enums import Status
from .. import motion
from .. import theme as T
from ..animals import PALETTE, SPECIES, SVG
from ..clue_text import COLS, STATUS_VN, Focus


@dataclass
class Card:
    cell_id: str
    name: str
    job: str
    species: str
    tone: int
    revealed: bool = False
    status: Status = Status.UNKNOWN
    clue_type: str = ""
    lift: float = 0.0
    shake: float = 0.0
    zoom: float = 0.0  # thẻ đã lật đang được chọn phóng 1.07 và nổi lên (game gốc: scale-[1.07])
    dim: float = 0.0  # thẻ không liên quan tới manh mối đang xem mờ đi
    flip: float = 1.0  # 1 = đứng yên; 0 -> 1 là lật thẻ (chiều ngang co về 0 rồi bung ra, nội dung đổi ở giữa)
    anims: dict = field(default_factory=dict)


_renderers: dict[tuple[str, str], QSvgRenderer] = {}


def animal_renderer(species: str, color: str) -> QSvgRenderer:
    key = (species, color)
    if key not in _renderers:
        _renderers[key] = QSvgRenderer(SVG[species].replace("{c1}", color).encode())
    return _renderers[key]


def _status_colors(c: Card) -> tuple[str, str, str, str]:
    if not c.revealed or c.flip < 0.5:  # nửa đầu của cú lật vẫn là mặt úp
        return T.PLUM, T.CREAM, "Chưa lật", "Manh mối đang ẩn"
    if c.status == Status.CRIMINAL:
        return T.BERRY, "#FFFFFF", STATUS_VN["CRIMINAL"], c.clue_type
    return T.TEAL, T.CREAM, STATUS_VN["INNOCENT"], c.clue_type


class Board(QWidget):
    """Toàn bộ bàn (nhãn hàng/cột + N*N thẻ) vẽ trong một widget để hit-test và phím mũi tên gọn."""
    cellClicked = Signal(str)

    CW, CH, GAP, LAB = 150, 160, 12, 32

    def __init__(self):
        super().__init__()
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(420, 340)
        self.size_n = 0
        self.cards: list[Card] = []
        self.focus_set = Focus()
        self.sources: set[str] = set()
        self.selected: str | None = None
        self.hint: tuple[str, str] | None = None  # (cell, nhãn)
        self.locked = False
        self._hover: int | None = None
        self._cursor: int | None = None
        self._kbd = False
        self._frozen = None
        self._pulse = 1.0  # độ mờ của nhãn Gợi ý (design: pulseTag 1.6s, 1 -> 0.6 -> 1)
        self._pulse_anim = QVariantAnimation(self)
        self._pulse_anim.setDuration(1600)
        self._pulse_anim.setLoopCount(-1)
        for k, v in ((0, 1.0), (.5, .6), (1, 1.0)):
            self._pulse_anim.setKeyValueAt(k, v)
        self._pulse_anim.valueChanged.connect(self._on_pulse)
        self._reduce_override: bool | None = None  # None: theo Cài đặt/biến môi trường, đọc lúc dùng nên bật trong Cài đặt có hiệu lực ngay

    @property
    def _reduce_motion(self) -> bool:
        return T.reduced_motion() if self._reduce_override is None else self._reduce_override

    @_reduce_motion.setter
    def _reduce_motion(self, v: bool) -> None:
        self._reduce_override = v

    def _on_pulse(self, v) -> None:
        self._pulse = v
        self.update()

    # -- dữ liệu --
    def set_puzzle(self, size: int, people) -> None:
        self.size_n = size
        self.cards = [Card(c.cell_id, c.name, c.profession, SPECIES[i % 6], (i // 6) % 3) for i, c in enumerate(people)]
        self.selected, self.hint, self.focus_set, self.sources = None, None, Focus(), set()
        self.update_people(people, animate=False)

    def update_people(self, people, animate: bool = True) -> None:
        for i, (card, c) in enumerate(zip(self.cards, people)):
            flipped = animate and c.revealed and not card.revealed
            card.revealed, card.status = c.revealed, c.status
            card.clue_type = c.clue.type if c.clue else ""
            if flipped:
                card.flip = 0.0
                self._animate(i, "flip", 1.0, ms=420)
        self.update()

    def set_selected(self, cell: str | None) -> None:
        self.selected = cell
        for i, c in enumerate(self.cards):
            self._animate(i, "lift", self._target_lift(i))
        self._sync_focus_fx()
        self.update()

    def set_focus(self, focus: Focus, sources: set[str]) -> None:
        self.focus_set, self.sources = focus, sources
        self._sync_focus_fx()
        self.update()

    def _related(self) -> set[str] | None:
        """Các ô liên quan tới manh mối đang xem; None nếu không có manh mối nào đang được tô sáng."""
        f = self.focus_set
        if not (f.cells_a or f.cells_b or f.origin):
            return None
        return set(f.cells_a) | set(f.cells_b) | set(f.origin) | self.sources | {x for x in (self.selected, self.hint and self.hint[0]) if x}

    def _sync_focus_fx(self) -> None:
        """Như game gốc: xem manh mối của thẻ đã lật thì thẻ đó thu nhỏ nhẹ, các thẻ không liên quan mờ đi."""
        rel = self._related()
        for i, c in enumerate(self.cards):
            self._animate(i, "dim", 1.0 if rel is not None and c.cell_id not in rel else 0.0, ms=180)
            self._animate(i, "zoom", 1.0 if c.cell_id == self.selected and c.revealed else 0.0, ms=160)

    def set_hint(self, cell: str | None, text: str = "") -> None:
        self.hint = (cell, text) if cell else None
        self._pulse = 1.0
        if cell and not self._reduce_motion:
            self._pulse_anim.start()
        else:
            self._pulse_anim.stop()
        self.update()

    def shake(self, cell: str) -> None:
        i = self._index(cell)
        if i is not None:
            self._animate(i, "shake", 0.0, keys=[(0, 0), (.2, -7), (.4, 6), (.6, -4), (.8, 3), (1, 0)], ms=450)

    # -- animation --
    def _index(self, cell: str) -> int | None:
        return next((i for i, c in enumerate(self.cards) if c.cell_id == cell), None)

    def _target_lift(self, i: int) -> float:
        if self.cards[i].cell_id == self.selected:
            return 0.0 if self.cards[i].revealed else 1.0  # thẻ đã lật thu nhỏ thay vì nhấc lên
        return 0.35 if self._hover == i and not self.locked else 0.0

    def _animate(self, i: int, attr: str, end: float, keys=None, ms: int = 160) -> None:
        card = self.cards[i]
        motion.stop(card.anims.pop(attr, None))
        if self._reduce_motion:  # design: prefers-reduced-motion tắt mọi animation và transition
            setattr(card, attr, end)
            self.update()
            return
        if not keys and float(getattr(card, attr)) == end:
            return  # đã ở đích: không tạo animation (trước đây mọi thẻ chạy 3 animation mỗi lần chọn, vẽ lại cả bàn)
        a = QVariantAnimation(self)
        a.setDuration(ms)
        a.setStartValue(float(getattr(card, attr)))
        a.setEndValue(end)
        if keys:
            for k, v in keys:
                a.setKeyValueAt(k, float(v))
        a.valueChanged.connect(lambda v, c=card, at=attr: (setattr(c, at, v), self.update()))
        card.anims[attr] = a
        a.start(QVariantAnimation.DeletionPolicy.DeleteWhenStopped)  # không để animation cũ chất đống dưới bàn

    # -- hình học --
    def _scale(self) -> tuple[float, float, float]:
        n = self.size_n or 1
        wu = self.LAB + self.GAP + n * self.CW + (n - 1) * self.GAP
        hu = self.LAB + self.GAP + n * self.CH + (n - 1) * self.GAP
        # trừ 28px lề để thẻ nâng + tag không bị cắt
        s = max(0.5, min(1.2, (self.width() - 28) / wu, (self.height() - 36) / hu))
        return s, (self.width() - wu * s) / 2, (self.height() - hu * s) / 2 + 8

    def _card_rect(self, i: int) -> QRectF:
        s, x0, y0 = self._scale()
        r, c = divmod(i, self.size_n)
        return QRectF(x0 + (self.LAB + self.GAP + c * (self.CW + self.GAP)) * s,
                      y0 + (self.LAB + self.GAP + r * (self.CH + self.GAP)) * s, self.CW * s, self.CH * s)

    def _hit(self, pos: QPointF) -> int | None:
        return next((i for i in range(len(self.cards)) if self._card_rect(i).contains(pos)), None)

    # -- sự kiện --
    def _set_hover(self, i: int | None) -> None:
        if i != self._hover:
            old, self._hover = self._hover, i
            for j in {old, i} - {None}:
                self._animate(j, "lift", self._target_lift(j), ms=120)
            self.setCursor(Qt.CursorShape.PointingHandCursor if i is not None else Qt.CursorShape.ArrowCursor)

    def mouseMoveEvent(self, e):
        self._set_hover(self._hit(e.position()))

    def leaveEvent(self, _):
        self._set_hover(None)

    def mousePressEvent(self, e):
        i = self._hit(e.position())
        if i is not None and e.button() == Qt.MouseButton.LeftButton:
            self._kbd = False
            self._cursor = i
            self.cellClicked.emit(self.cards[i].cell_id)

    def focusInEvent(self, e):
        self._kbd = e.reason() in (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason)
        if self._cursor is None and self.cards:
            self._cursor = 0
        super().focusInEvent(e)
        self.update()

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self.update()

    def keyPressEvent(self, e: QKeyEvent):
        n, i = self.size_n, self._cursor or 0
        step = {Qt.Key.Key_Left: -1, Qt.Key.Key_Right: 1, Qt.Key.Key_Up: -n, Qt.Key.Key_Down: n}.get(e.key())
        if step:
            r, c = divmod(i, n)
            if (step == -1 and c == 0) or (step == 1 and c == n - 1) or not 0 <= i + step < n * n:
                return
            self._cursor, self._kbd = i + step, True
            self.update()
        elif e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space) and self.cards:
            self.cellClicked.emit(self.cards[i].cell_id)
        else:
            super().keyPressEvent(e)

    def event(self, e):
        if e.type() == QEvent.Type.ToolTip:
            i = self._hit(QPointF(e.pos()))
            if i is None:
                QToolTip.hideText()
            else:
                c = self.cards[i]
                QToolTip.showText(e.globalPos(), f"{c.cell_id} · {c.name} · {c.job}", self)
            return True
        return super().event(e)

    # -- vẽ --
    def freeze(self, on: bool) -> None:
        """Trong lúc khe phải co giãn, bàn không vẽ lại 16 thẻ mỗi khung hình (~16ms): chỉ dán ảnh chụp, căn giữa theo bàn."""
        if on == (self._frozen is not None):
            return
        self._frozen = motion.snapshot(self) if on else None
        self.update()

    def paintEvent(self, _):
        if not self.size_n:
            return
        p = QPainter(self)
        if self._frozen is not None:
            d = 1 / self._frozen.devicePixelRatio()
            p.drawPixmap(round((self.width() - self._frozen.width() * d) / 2), round((self.height() - self._frozen.height() * d) / 2), self._frozen)
            return
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing
                         | QPainter.RenderHint.SmoothPixmapTransform)
        s, x0, y0 = self._scale()
        self._paint_labels(p, s, x0, y0)
        order = sorted(range(len(self.cards)), key=lambda i: self.cards[i].lift + 2 * self.cards[i].zoom)
        for i in order:
            self._paint_card(p, i, s)
        # viền ngoài và nhãn vẽ sau cùng: nếu vẽ cùng lượt với từng thẻ thì bóng/mặt thẻ vẽ sau sẽ đè lên viền thẻ trước
        for i in order:
            self._paint_overlay(p, i, s)

    def _paint_labels(self, p: QPainter, s: float, x0: float, y0: float) -> None:
        f, n = self.focus_set, self.size_n
        p.setFont(T.font("subtitle", s, 12))
        for c in range(n):
            col = COLS[c]
            bg, fg = (T.AMBER, T.INK) if col in f.cols_a else (T.VIOLET, T.CREAM) if col in f.cols_b else (T.CREAM, T.INK)
            r = QRectF(x0 + (self.LAB + self.GAP + c * (self.CW + self.GAP)) * s, y0, self.CW * s, self.LAB * s)
            self._pill(p, r, bg, fg, col, r.height() / 2, s)
        for r_i in range(n):
            bg, fg = (T.AMBER, T.INK) if r_i + 1 in f.rows_a else (T.VIOLET, T.CREAM) if r_i + 1 in f.rows_b else (T.CREAM, T.INK)
            top = y0 + (self.LAB + self.GAP + r_i * (self.CH + self.GAP)) * s + (self.CH - self.LAB) / 2 * s
            self._pill(p, QRectF(x0, top, self.LAB * s, self.LAB * s), bg, fg, str(r_i + 1), self.LAB * s / 2, s)

    @staticmethod
    def _pill(p, r, bg, fg, text, radius, s):
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(T.qc("#000000", 0.14))
        p.drawRoundedRect(r.translated(0, 2 * s), radius, radius)
        p.setBrush(QColor(bg))
        p.drawRoundedRect(r, radius, radius)
        p.setPen(QColor(fg))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, text)

    @staticmethod
    def _flip_x(p: QPainter, r: QRectF, c: Card) -> None:
        """Biến đổi quanh tâm thẻ: co chiều ngang khi lật (|cos| đi 1 -> 0 -> 1), phóng 7% khi được chọn xem manh mối và thu 3% khi bị mờ."""
        sx = max(abs(math.cos(math.pi * c.flip)), 0.02) if c.flip < 1.0 else 1.0
        sc = 1 + 0.07 * c.zoom - 0.03 * c.dim  # game gốc: thẻ chọn x1.07, thẻ mờ x0.97
        if sx != 1.0 or sc != 1.0:
            p.translate(r.center())
            p.scale(sx * sc, sc)
            p.translate(-r.center())

    def _paint_card(self, p: QPainter, i: int, s: float) -> None:
        c, f = self.cards[i], self.focus_set
        base = self._card_rect(i)
        r = base.translated(c.shake * s, -6 * s * c.lift)
        p.save()
        self._flip_x(p, r, c)
        p.setOpacity(1 - 0.6 * c.dim)
        rr = 18 * s
        # bóng mềm 3 lớp + cạnh dưới
        p.setPen(Qt.PenStyle.NoPen)
        for grow, a in ((10, .05), (6, .06), (3, .07)):
            p.setBrush(T.qc("#183028", a))
            p.drawRoundedRect(r.adjusted(-grow * s, -grow * s + 6 * s, grow * s, grow * s + (10 + 6 * c.lift) * s), rr + grow * s, rr + grow * s)
        p.setBrush(T.qc("#000000", .14))
        p.drawRoundedRect(r.translated(0, 2 * s), rr, rr)
        if c.zoom > 0:  # thẻ đang xem manh mối nổi lên: bóng đổ sâu hơn (game gốc: 0 10px 20px -6px)
            p.setBrush(T.qc("#000000", .22 * c.zoom))
            p.drawRoundedRect(r.adjusted(2 * s, 4 * s, -2 * s, 12 * s), rr, rr)
        p.setBrush(QColor(T.CREAM))
        p.drawRoundedRect(r, rr, rr)
        # ảnh + chip mã ô
        pad = QRectF(r.x() + 8 * s, r.y() + 8 * s, r.width() - 16 * s, 56 * s)
        p.setBrush(QColor(T.PADS[c.tone]))
        p.drawRoundedRect(pad, 11 * s, 11 * s)
        side = 46 * s
        animal_renderer(c.species, PALETTE[c.species][c.tone]).render(
            p, QRectF(pad.center().x() - side / 2, pad.center().y() - side / 2, side, side))
        p.setFont(T.font("chip", s, 10))
        tw = QFontMetrics(p.font()).horizontalAdvance(c.cell_id) + 14 * s
        tag = QRectF(pad.x() + 5 * s, pad.y() + 5 * s, tw, 18 * s)
        p.setBrush(QColor(T.CREAM))
        p.setPen(QPen(QColor(T.EDGE), 1.5 * s))
        p.drawRoundedRect(tag.adjusted(.75 * s, .75 * s, -.75 * s, -.75 * s), 9 * s, 9 * s)
        p.setPen(QColor(T.INK))
        p.drawText(tag, Qt.AlignmentFlag.AlignCenter, c.cell_id)
        # tên
        marks = self._marks(c.cell_id)
        p.setFont(T.font("name", s * 16 / 17, 12))
        if marks and marks[3]:
            p.setPen(QColor(marks[3]))  # game gốc: tên đổi sang màu vai trò khi là ô gốc / ô được gọi tên
        name_r = QRectF(r.x() + 10 * s, pad.bottom() + 4 * s, r.width() - 20 * s, 20 * s)
        p.drawText(name_r, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                   QFontMetrics(p.font()).elidedText(c.name, Qt.TextElideMode.ElideRight, int(name_r.width())))
        p.setFont(T.font("caption", s, 10))
        p.setPen(QColor(T.INK_SOFT))
        job_r = QRectF(name_r.x(), name_r.bottom(), name_r.width(), 15 * s)
        p.drawText(job_r, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                   QFontMetrics(p.font()).elidedText(c.job, Qt.TextElideMode.ElideRight, int(job_r.width())))
        p.setPen(QColor(T.INK))
        # dải trạng thái: nhãn 13px + dòng phụ 12px (design: cao 40)
        bg, fg, text, sub = _status_colors(c)
        band = QRectF(r.x() + 8 * s, r.bottom() - 8 * s - 40 * s, r.width() - 16 * s, 40 * s)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(bg))
        p.drawRoundedRect(band, 10 * s, 10 * s)
        p.setPen(QColor(fg))
        p.setFont(T.font("label", s * 13 / 14, 11))
        if band.height() < 34:  # bàn 5x5 trong cửa sổ nhỏ: hai dòng không vừa dải, gộp "nhãn · loại clue" thành một dòng
            line_r = band.adjusted(8 * s, 0, -8 * s, 0)
            p.drawText(line_r, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                       QFontMetrics(p.font()).elidedText(f"{text} · {sub}" if c.revealed else text,
                                                         Qt.TextElideMode.ElideRight, int(line_r.width())))
        else:
            p.drawText(band.adjusted(10 * s, 3 * s, -10 * s, 0), Qt.AlignmentFlag.AlignTop, text)
            p.setFont(T.font("caption", s, 10))
            sub_r = band.adjusted(10 * s, 0, -10 * s, -3 * s)
            p.drawText(sub_r, Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignLeft,
                       QFontMetrics(p.font()).elidedText(sub, Qt.TextElideMode.ElideRight, int(sub_r.width())))
        if marks:
            self._paint_ring(p, r, rr, s, *marks[:3])
        if c.dim > 0:  # game gốc: thẻ mờ còn grayscale(.35); QPainter không có bộ lọc xám nên phủ xám trung tính lên mặt thẻ để giảm bão hòa
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(T.qc("#8C8A86", 0.35 * c.dim))
            p.drawRoundedRect(r, rr, rr)
        p.restore()

    def _marks(self, cid: str):
        """(màu, đứt?, đậm?, màu tên) của viền trong thẻ, hoặc None. Giống game gốc: mỗi thẻ chỉ một viền trong, không nền tô, không vòng ngoài.
        Ưu tiên: thẻ đang chọn (không viền, nó nổi lên) > ô Hint chỉ (liền, tím) > thẻ giữ manh mối của Hint (đứt, chàm) > vai trò trong câu clue."""
        f = self.focus_set
        if cid == self.selected:
            return None
        if self.hint is not None and self.hint[0] == cid:
            return [T.VIOLET], False, True, T.VIOLET
        if cid in self.sources:
            return [T.INDIGO], True, True, T.INDIGO
        roles = [(col, strong, name) for col, strong, name, hit in (
            (T.SKY, True, T.SKY_DARK, cid in f.origin), (T.AMBER, False, None, cid in f.cells_a),
            (T.VIOLET, True, T.VIOLET, cid in f.cells_b)) if hit]
        if not roles:
            return None
        return [r[0] for r in roles], False, any(r[1] for r in roles), next((r[2] for r in roles if r[2]), None)

    @staticmethod
    def _paint_ring(p: QPainter, r: QRectF, rr: float, s: float, colors: list[str], dashed: bool, strong: bool) -> None:
        w = (5 if strong or dashed else 4) * s  # game gốc: 4px, 5px cho ô gốc / được gọi tên / Hint
        p.setBrush(Qt.BrushStyle.NoBrush)
        if dashed:  # game gốc: repeating-conic-gradient 12° vẽ / 4° hở
            pen = QPen(QColor(colors[0]), w)
            pen.setDashPattern([2.4, 1.2])
            p.setPen(pen)
            p.drawRoundedRect(r.adjusted(w / 2, w / 2, -w / 2, -w / 2), rr - w / 2, rr - w / 2)
            return
        face, hole = QPainterPath(), QPainterPath()
        face.addRoundedRect(r, rr, rr)
        hole.addRoundedRect(r.adjusted(w, w, -w, -w), rr - w, rr - w)
        n = len(colors)
        if n == 1:
            brush = QBrush(QColor(colors[0]))
        else:  # nhiều vai trò: viền chia cung bằng nhau, bắt đầu từ 12 giờ (conic-gradient của game gốc)
            g = QConicalGradient(r.center(), 90)
            for k, col in enumerate(colors):
                g.setColorAt(k / n + (1e-4 if k else 0), QColor(col))
                g.setColorAt((k + 1) / n - 1e-4 if k < n - 1 else 1, QColor(col))
            brush = QBrush(g)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(brush)
        p.drawPath(face.subtracted(hole))

    def _paint_overlay(self, p: QPainter, i: int, s: float) -> None:
        c = self.cards[i]
        r = self._card_rect(i).translated(c.shake * s, -6 * s * c.lift)
        rr = 18 * s
        p.save()
        self._flip_x(p, r, c)
        p.setOpacity(1 - 0.6 * c.dim)

        hint_here = self.hint is not None and self.hint[0] == c.cell_id
        if c.cell_id == self.selected and c.revealed:
            self._paint_lens(p, r, s)
        if hint_here:
            p.setOpacity(self._pulse)
            self._paint_tag(p, r, self.hint[1], s)
            p.setOpacity(1.0)
        if self.hasFocus() and self._kbd and self._cursor == i:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(T.CREAM), 2.5 * s, Qt.PenStyle.DotLine))
            p.drawRoundedRect(r.adjusted(-8 * s, -8 * s, 8 * s, 8 * s), rr + 8 * s, rr + 8 * s)
        p.restore()

    @staticmethod
    def _paint_lens(p: QPainter, r: QRectF, s: float) -> None:
        """Huy hiệu kính lúp ở góc thẻ đang xem manh mối (game gốc: thẻ được chọn nổi lên cùng một huy hiệu)."""
        ctr, d = QPointF(r.right() - 3 * s, r.top() + 3 * s), 28 * s
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(T.qc("#000000", .2))
        p.drawEllipse(ctr + QPointF(0, 2 * s), d / 2, d / 2)
        p.setBrush(QColor(T.INK))
        p.drawEllipse(ctr, d / 2, d / 2)
        pen = QPen(QColor(T.CREAM), 2.2 * s)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(pen)
        p.drawEllipse(ctr + QPointF(-1.5 * s, -1.5 * s), 5.5 * s, 5.5 * s)
        p.drawLine(ctr + QPointF(2.5 * s, 2.5 * s), ctr + QPointF(7 * s, 7 * s))

    @staticmethod
    def _paint_tag(p: QPainter, r: QRectF, text: str, s: float) -> None:
        p.setFont(T.font("chip", s, 10))
        w = QFontMetrics(p.font()).horizontalAdvance(text) + 20 * s
        tag = QRectF(r.right() - w + 8 * s, r.top() - 12 * s, w, 24 * s)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(T.qc("#000000", .2))
        p.drawRoundedRect(tag.translated(0, 2 * s), 12 * s, 12 * s)
        p.setBrush(QColor(T.VIOLET))
        p.drawRoundedRect(tag, 12 * s, 12 * s)
        p.setPen(QColor(T.CREAM))
        p.drawText(tag, Qt.AlignmentFlag.AlignCenter, text)
