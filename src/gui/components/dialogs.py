"""Hộp thoại modal: xác nhận, lỗi, kết quả SOLVED."""
from dataclasses import dataclass
from typing import Callable

from PySide6.QtCore import QEvent, QEventLoop, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QApplication, QDialog, QFrame, QGridLayout, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from .. import motion
from .. import theme as T
from .buttons import button
from .hud import Logo
from .primitives import KeyHints, Panel, ProgressBar, chip, label


class Modal(QWidget):
    """Hộp thoại nổi dạng lớp phủ nằm TRONG cửa sổ chính (không phải cửa sổ cấp cao nhất riêng).
    Cửa sổ trong suốt riêng trên Windows làm nháy khi ẩn/hiện, lệch vị trí khi kéo cửa sổ chính và không mờ dần được.
    API giống QDialog (exec/accept/reject/finished) để các hộp con không phải đổi. Esc đóng, Enter bấm nút mặc định.
    """
    finished = Signal(int)
    DIM_FAST = 3  # nền tối đạt đủ độ đậm khi mới 1/3 chặng đầu: phần còn lại chỉ đổi vùng quanh thẻ, không phải nạp lại cả cửa sổ mỗi khung hình

    def __init__(self, parent: QWidget, width: int = 440, hints: list[tuple[str, str]] | None = None):
        self._win = parent.window()
        super().__init__(self._win)
        self.dim = QColor(30, 44, 40, 148)  # design: rgba(30,44,40,.58)
        self._t = 1.0  # mức hiện 0..1: nền tối đậm dần, thẻ phóng nhẹ từ 0.97 và rõ dần
        self._ghost = None  # ảnh chụp thẻ trong lúc hiện/ẩn (thẻ thật được ẩn, không dùng QGraphicsEffect lên cây widget)
        self._anim = None
        self._loop: QEventLoop | None = None
        self._prev_focus = None
        self._closing, self.result_code = False, QDialog.DialogCode.Rejected
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.hide()
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.stage = QWidget()  # chứa thẻ và gợi ý phím; ẩn/hiện nguyên khối khi chuyển động
        root.addWidget(self.stage)
        outer = QVBoxLayout(self.stage)
        outer.setContentsMargins(0, 0, 0, 22)
        outer.addStretch(1)
        self.panel = Panel(self.stage, (26, 24, 26, 22), 14)
        self.panel.setFixedWidth(width)
        self.panel.setStyleSheet("QFrame#panel { border-radius:26px; }")
        outer.addWidget(self.panel, 0, Qt.AlignmentFlag.AlignHCenter)
        outer.addStretch(1)
        if hints:
            outer.addWidget(KeyHints(hints), 0, Qt.AlignmentFlag.AlignHCenter)
        self.body = self.panel.box

    # -- vẽ --
    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), T.qc(self.dim.name(), self.dim.alphaF() * min(1.0, self._t * self.DIM_FAST)))
        if self._ghost is not None:
            c = self.rect().center()
            p.setOpacity(self._t)
            p.translate(c.x(), c.y() + (1 - self._t) * 18)
            k = 0.94 + 0.06 * self._t
            p.scale(k, k)
            p.translate(-c.x(), -c.y())
            p.drawPixmap(0, 0, self._ghost)

    def _set_t(self, v: float) -> None:
        # đo trên Windows (DPR 1.25): mỗi khung hình phủ cả cửa sổ ~26ms, hầu hết là đẩy ảnh lên màn hình. Khi nền đã đủ tối chỉ vẽ lại vùng thẻ.
        dimming = min(self._t, v) * self.DIM_FAST < 1
        self._t = v
        self.update() if dimming else self.update(self.stage.childrenRect().adjusted(-64, -64, 64, 64))

    def _play(self, end: float, ms: int, on_done=None) -> None:
        """Chạy mức hiện tới `end`; trong lúc chạy thẻ thật ẩn đi, thay bằng ảnh chụp của nó."""
        motion.stop(self._anim)
        if self.isVisible() and not T.reduced_motion():
            self._ghost = motion.snapshot(self.stage)  # không dùng grab(): nó tô nền kem đục, nền hiện trắng rồi mới tối
            self.stage.hide()

        def done() -> None:
            self._anim, self._ghost = None, None
            if end:
                self.stage.show()
            self.update()
            if on_done:
                on_done()
        self._anim = motion.tween(self, self._t, end, ms, self._set_t, done)

    # -- vòng đời --
    def exec(self) -> QDialog.DialogCode:
        try:
            self.setGeometry(self._win.rect())
            self._prev_focus = QApplication.focusWidget()
            self._t = 0.0
            self.show()
            self.raise_()
            self.setFocus()
            self.layout().activate()
            self._win.installEventFilter(self)
            QApplication.instance().installEventFilter(self)
            self._play(1.0, 240)
            self._loop = QEventLoop()
            self._loop.exec()
        except BaseException:
            self._finish()  # lỗi khi dựng: gỡ lớp phủ đi, tránh để lại một tấm vô hình chặn mọi click
            raise
        return self.result_code

    def done(self, r) -> None:
        if self._closing:
            return
        self._closing = True
        self.result_code = QDialog.DialogCode(r)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)  # đang mờ thì không nhận thêm click
        self._play(0.0, motion.DUR_FAST, self._finish)

    def accept(self) -> None:
        self.done(QDialog.DialogCode.Accepted)

    def reject(self) -> None:
        self.done(QDialog.DialogCode.Rejected)

    def _finish(self) -> None:
        self.hide()
        self._win.removeEventFilter(self)
        QApplication.instance().removeEventFilter(self)
        if self._prev_focus:
            self._prev_focus.setFocus()
        self.finished.emit(int(self.result_code.value))
        if self._loop:
            self._loop.quit()
        self.deleteLater()

    # -- sự kiện --
    def eventFilter(self, obj, e):
        t = e.type()
        if obj is self._win and t == QEvent.Type.Resize:
            self.setGeometry(self._win.rect())
        elif t == QEvent.Type.ShortcutOverride:
            e.accept()  # phím tắt của màn bên dưới (H, N, A, Esc) không được chạy khi hộp đang mở
            return True
        elif t == QEvent.Type.FocusIn and isinstance(obj, QWidget) and obj is not self and not self.isAncestorOf(obj) and not self._closing:
            self.setFocus()  # Tab không được chuyển tiêu điểm ra màn bên dưới
        return False

    def mousePressEvent(self, e):
        e.accept()  # nuốt click ra ngoài thẻ

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.reject()
        elif e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            btn = next((b for b in self.findChildren(QPushButton) if b.isDefault() and b.isEnabled()), None)
            if btn:
                btn.click()
        else:
            super().keyPressEvent(e)

    def add_buttons(self, *btns) -> None:
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addStretch(1)
        for b in btns:
            row.addWidget(b)
        self.body.addSpacing(6)
        self.body.addLayout(row)


def confirm(parent: QWidget, title: str, text: str, ok_text: str, danger: bool = False) -> bool:
    d = Modal(parent)
    d.body.addWidget(label(title, "title"))
    d.body.addWidget(label(text, "body", T.INK_SOFT, wrap=True))
    cancel, ok = button("Hủy", "sand"), button(ok_text, "danger" if danger else "primary")
    cancel.clicked.connect(d.reject)
    ok.clicked.connect(d.accept)
    ok.setDefault(True)
    d.add_buttons(cancel, ok)
    return d.exec() == QDialog.DialogCode.Accepted


def show_error(parent: QWidget, exc: Exception, title: str = "Không thực hiện được") -> None:
    d = Modal(parent, 480)
    d.body.addWidget(chip(type(exc).__name__, T.BERRY, "#FFFFFF"), 0, Qt.AlignmentFlag.AlignLeft)
    d.body.addWidget(label(title, "title"))
    d.body.addWidget(label(str(exc) or "Lỗi không có thông điệp.", "body", T.INK_SOFT, wrap=True))
    ok = button("Đóng", "primary")
    ok.clicked.connect(d.accept)
    d.add_buttons(ok)
    d.exec()


def show_quit(parent: QWidget, game: str | None) -> bool:
    """Hộp xác nhận Thoát của Menu chính. True = thoát."""
    d = Modal(parent, 460)
    d.panel.setStyleSheet("QFrame#panel { border-radius:28px; }")
    title = label("Thoát Griductive?", "display")
    title.setFont(T.font("display", 32 / 44))
    d.body.addWidget(title)
    d.body.addWidget(label(f"Ván {game} đang chơi sẽ không được giữ lại." if game else "Hẹn gặp lại.", "lead", T.INK_SOFT, wrap=True))
    d.body.addSpacing(8)
    stay, leave = button("Ở lại", "amber"), button("Thoát", "danger")
    stay.setDefault(True)
    stay.clicked.connect(d.reject)
    leave.clicked.connect(d.accept)
    row = QHBoxLayout()
    row.setSpacing(12)
    for b in (stay, leave):
        b.setMinimumHeight(60)
        b.setFont(T.font("lead", 17 / 15))
        row.addWidget(b, 1)
    d.body.addLayout(row)
    return d.exec() == QDialog.DialogCode.Accepted


def show_pause(parent: QWidget, puzzle_id: str, step: int, done: int, total: int, on_home: Callable[[], None] | None = None) -> str:
    """Menu tạm dừng, cùng ngôn ngữ với Menu chính: logo, nút 54 có icon, ba nhóm cách nhau 22.
    Trả về 'resume', 'restart', 'open', 'settings' hoặc 'home'; Esc = 'resume'.
    on_home chạy khi hộp còn hiện (trước lúc mờ đi): đổi trang ngay dưới lớp tối thì khi hộp tan là thấy luôn Menu,
    không lộ màn chơi giữa hai bước."""
    d = Modal(parent, 440)
    d.panel.setStyleSheet("QFrame#panel { border-radius:28px; }")
    d.body.setContentsMargins(30, 28, 30, 26)
    d.body.setSpacing(0)
    head = QHBoxLayout()
    head.setSpacing(14)
    head.addWidget(Logo(52), 0, Qt.AlignmentFlag.AlignVCenter)
    col = QVBoxLayout()
    col.setSpacing(0)
    kicker = label(f"Griductive · {puzzle_id}".upper(), "chip", T.BERRY)
    f = kicker.font()
    f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.6)  # 0.14em
    kicker.setFont(f)
    title = label("Tạm dừng", "display")
    title.setFont(T.font("display", 34 / 44))
    col.addWidget(kicker)
    col.addWidget(title)
    head.addLayout(col, 1)
    d.body.addLayout(head)
    d.body.addSpacing(14)
    bar = ProgressBar()
    bar.set_value(done / total if total else 0)
    d.body.addWidget(bar)
    d.body.addSpacing(8)
    d.body.addWidget(label(f"Bước {step} · Đã giải {done}/{total}", "label", T.INK_SOFT))
    d.body.addSpacing(22)
    result = {"v": "resume"}

    def row(text: str, variant: str, icon_name: str, key: str, shortcut: str | None = None) -> QPushButton:
        b = button(text, variant, icon_name, key=shortcut)
        b.setMinimumHeight(58)  # mặt 54 + gờ 4, như nút Menu chính
        b.setFont(T.font("lead", 18 / 15))

        def pick() -> None:
            result["v"] = key
            if key == "home" and on_home:
                on_home()
            d.accept()
        b.clicked.connect(pick)
        return b

    resume = row("Tiếp tục", "amber", "play", "resume", "Esc")
    resume.setDefault(True)
    d.body.addWidget(resume)
    d.body.addSpacing(22)
    for i, b in enumerate((row("Chơi lại", "sand", "restart", "restart"), row("Mở puzzle…", "sand", "folder", "open"),
                           row("Cài đặt", "sand", "settings", "settings"))):
        if i:
            d.body.addSpacing(12)
        d.body.addWidget(b)
    d.body.addSpacing(22)
    d.body.addWidget(row("Về menu chính", "slate", "back", "home"))
    d.body.addSpacing(10)
    note = label("Ván này được giữ lại, tiếp tục được từ Menu.", "caption", T.INK_SOFT)
    note.setAlignment(Qt.AlignmentFlag.AlignCenter)
    d.body.addWidget(note)
    d.exec()
    return result["v"]


@dataclass
class Summary:
    steps: int
    queries: int
    decisions: int
    propagations: int
    backtracks: int
    runtime_ms: float


def show_result(parent: QWidget, s: Summary) -> str:
    """Trả về 'again', 'other' hoặc 'close'."""
    d = Modal(parent, 520)
    d.body.addWidget(chip("SOLVED", T.TEAL, T.CREAM), 0, Qt.AlignmentFlag.AlignLeft)
    d.body.addWidget(label("Đã giải xong", "display"))
    d.body.addWidget(label("Mọi nhân vật đều được DPLL chứng minh trước khi lật, không có bước đoán nào.",
                           "body", T.INK_SOFT, wrap=True))
    grid = QGridLayout()
    grid.setSpacing(8)
    tiles = [("Bước suy luận", s.steps), ("Truy vấn SAT", s.queries), ("Thời gian", f"{s.runtime_ms:.1f} ms"),
             ("Decisions", s.decisions), ("Propagations", s.propagations), ("Backtracks", s.backtracks)]
    for k, (name, val) in enumerate(tiles):
        grid.addWidget(stat_tile(name, str(val)), k // 3, k % 3)
    d.body.addLayout(grid)
    result = {"v": "close"}

    def pick(v: str) -> None:
        result["v"] = v
        d.accept()

    again, other, view = button("Chơi lại", "primary"), button("Puzzle khác", "sand"), button("Xem bàn", "ghost")
    again.clicked.connect(lambda: pick("again"))
    other.clicked.connect(lambda: pick("other"))
    view.clicked.connect(lambda: pick("close"))
    again.setDefault(True)
    d.add_buttons(view, other, again)
    d.exec()
    return result["v"]


def stat_tile(name: str, value: str) -> QFrame:
    f = QFrame()
    f.setStyleSheet(f"QFrame {{ background:{T.SAND}; border-radius:14px; }}")
    col = QVBoxLayout(f)
    col.setContentsMargins(12, 10, 12, 10)
    col.setSpacing(0)
    col.addWidget(label(name, "caption", T.INK_SOFT))
    col.addWidget(label(value, "subtitle"))
    return f
