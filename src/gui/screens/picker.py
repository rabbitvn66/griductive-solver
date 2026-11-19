"""Hộp Mở puzzle theo design (board2): danh sách file bên trái, xem trước và các dòng kiểm tra bên phải."""
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QFileDialog, QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from .. import theme as T
from ..backend import GameBackend, PuzzleInfo
from ..components import button, clear, label, scroll_area
from ..components.dialogs import Modal

LINE = "#EBDDB9"
GOOD, BAD, NA = ("#F1F5E4", "#4C8A4A", "✓"), ("#FBE6EA", "#B8465F", "!"), ("#F3ECDC", "#8C8191", "–")
SCHEMA_NOTE = "Đủ trường: puzzle_id, size, characters, clues, initial_revealed"


def browse_file(parent: QWidget) -> str | None:
    path, _ = QFileDialog.getOpenFileName(parent, "Chọn file puzzle", "", "Puzzle (*.json)")
    return path or None


def checks_for(info: PuzzleInfo) -> list[tuple[str, str, bool | None]]:
    """Ba dòng kiểm tra của design. UNIQUE_SOLUTION và SEQUENTIALLY_SOLVABLE chỉ chạy khi load thật,
    nên với file hợp lệ ở đây ghi trung thực là "kiểm tra khi mở" thay vì tự khẳng định đã đạt."""
    schema_bad = info.error and info.error_kind != "PuzzleValidationError"
    if schema_bad:
        skipped = "Chưa kiểm tra vì schema không hợp lệ"
        return [(info.error_kind or "SchemaValidationError", info.error, False),
                ("UNIQUE_SOLUTION", skipped, None), ("SEQUENTIALLY_SOLVABLE", skipped, None)]
    if info.error:
        return [("Schema hợp lệ", SCHEMA_NOTE, True), (info.error_kind, info.error, False),
                ("SEQUENTIALLY_SOLVABLE", "Chưa kiểm tra vì puzzle không hợp lệ", None)]
    later = "Được kiểm tra khi mở puzzle"
    return [("Schema hợp lệ", SCHEMA_NOTE, True), ("UNIQUE_SOLUTION", later, None), ("SEQUENTIALLY_SOLVABLE", later, None)]


class Clickable(QFrame):
    clicked = Signal()

    def mousePressEvent(self, _):
        self.clicked.emit()


class OpenPuzzleDialog(Modal):
    def __init__(self, parent: QWidget, backend: GameBackend):
        super().__init__(parent, 1060, hints=[("↑ ↓", "Chọn file"), ("Enter", "Mở puzzle"), ("Esc", "Hủy")])
        self.backend, self.path, self.index = backend, None, 0
        self.infos: list[PuzzleInfo] = backend.puzzles()
        self.panel.setFixedHeight(640)
        self.panel.setStyleSheet("QFrame#panel { border-radius:30px; }")
        box = self.panel.box
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        box.addWidget(self._header())
        body = QHBoxLayout()
        body.setSpacing(0)
        body.addWidget(self._left())
        self.detail = QVBoxLayout()
        self.detail.setSpacing(14)
        self.detail.setContentsMargins(32, 26, 32, 26)
        right = QWidget()
        right.setLayout(self.detail)
        body.addWidget(right, 1)
        box.addLayout(body, 1)
        box.addWidget(self._footer())
        self.select(next((i for i, f in enumerate(self.infos) if not f.error), 0))

    # -- dựng khung --
    def _bar(self, name: str, side: str, h: int) -> tuple[QFrame, QHBoxLayout]:
        f = QFrame()
        f.setObjectName(name)
        f.setFixedHeight(h)
        f.setStyleSheet(f"QFrame#{name} {{ border:0; border-{side}:2px solid {LINE}; }}")
        row = QHBoxLayout(f)
        row.setContentsMargins(32, 0, 32, 0)
        return f, row

    def _header(self) -> QFrame:
        f, row = self._bar("hd", "bottom", 88)
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addStretch(1)
        title = label("Mở puzzle", "display")
        title.setFont(T.font("display", 30 / 44))
        col.addWidget(title)
        col.addWidget(label("Schema và tính hợp lệ được kiểm tra khi mở file.", "body", T.INK_SOFT))
        col.addStretch(1)
        row.addLayout(col, 1)
        close = button("", "sand", "close")
        close.setFixedSize(48, 51)
        close.clicked.connect(self.reject)
        row.addWidget(close)
        return f

    def _left(self) -> QFrame:
        f = QFrame()
        f.setObjectName("lf")
        f.setFixedWidth(400)
        f.setStyleSheet(f"QFrame#lf {{ border:0; border-right:2px solid {LINE}; }}")
        col = QVBoxLayout(f)
        col.setContentsMargins(20, 22, 20, 22)
        col.setSpacing(10)
        cap = label("GẦN ĐÂY", "chip", T.INK_SOFT)
        font = cap.font()
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.4)  # 0.12em
        cap.setFont(font)
        cap.setContentsMargins(6, 0, 6, 0)
        col.addWidget(cap)
        self.list = QVBoxLayout()
        self.list.setSpacing(10)
        self.list.setContentsMargins(0, 0, 8, 0)
        inner = QWidget()
        inner.setLayout(self.list)
        col.addWidget(scroll_area(inner), 1)
        other = Clickable()
        other.setObjectName("other")
        other.setFixedHeight(64)
        other.setCursor(Qt.CursorShape.PointingHandCursor)
        other.setStyleSheet("QFrame#other { border:2px dashed #BFA976; border-radius:16px; }")
        lay = QHBoxLayout(other)
        lay.addWidget(label("Chọn file khác…", "lead", T.INK_SOFT), 0, Qt.AlignmentFlag.AlignCenter)
        other.clicked.connect(self._browse)
        col.addWidget(other)
        return f

    def _footer(self) -> QFrame:
        f, row = self._bar("ft", "top", 88)
        row.setSpacing(12)
        row.addStretch(1)
        self.cancel = button("Hủy", "sand")
        self.open_btn = button("Mở puzzle", "amber")
        for b in (self.cancel, self.open_btn):
            b.setMinimumHeight(56)
            b.setFont(T.font("label", 16 / 14))
        self.open_btn.setMinimumWidth(150)
        self.cancel.clicked.connect(self.reject)
        self.open_btn.clicked.connect(self._open)
        self.open_btn.setDefault(True)
        row.addWidget(self.cancel)
        row.addWidget(self.open_btn)
        return f

    # -- trạng thái --
    def select(self, i: int) -> None:
        if not self.infos:
            self._fill_detail(None)
            return
        self.index = max(0, min(i, len(self.infos) - 1))
        clear(self.list)
        for k, info in enumerate(self.infos):
            self.list.addWidget(self._row(k, info))
        self.list.addStretch(1)
        self._fill_detail(self.infos[self.index])

    def _row(self, k: int, info: PuzzleInfo) -> Clickable:
        sel = k == self.index
        f = Clickable()
        f.setObjectName("file")
        f.setCursor(Qt.CursorShape.PointingHandCursor)
        border = f"3px solid {T.AMBER}" if sel else f"2px solid {LINE}"
        f.setStyleSheet(f"QFrame#file {{ background:{T.SAND if sel else T.CREAM}; border:{border}; border-radius:16px; }}")
        col = QVBoxLayout(f)
        col.setContentsMargins(13, 9, 13, 9)
        col.setSpacing(3)
        name = label(Path(info.path).name, "label")
        name.setFont(T.font("label", 17 / 14))
        meta = f"{info.size}×{info.size} · {info.characters} nhân vật" + (f" · {info.clues} clue" if info.clues else "")
        col.addWidget(name)
        col.addWidget(label("Lỗi schema" if info.error else meta, "body", T.BERRY if info.error else T.INK_SOFT))
        f.clicked.connect(lambda k=k: self.select(k))
        return f

    def _fill_detail(self, info: PuzzleInfo | None) -> None:
        clear(self.detail)
        ok = bool(info) and not info.error
        self.open_btn.setEnabled(ok)
        if info is None:
            self.detail.addWidget(label("Chưa có puzzle nào trong data/puzzles. Dùng “Chọn file khác…”.", "body", T.INK_SOFT, wrap=True))
            self.detail.addStretch(1)
            return
        head = QHBoxLayout()
        head.setSpacing(12)
        title = label(Path(info.path).name, "display")
        title.setFont(T.font("display", 26 / 44))
        chip_ = QLabel("HỢP LỆ" if ok else "KHÔNG HỢP LỆ")
        f = T.font("chip")
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.7)  # 0.06em
        chip_.setFont(f)
        bg, fg = ("#E3EFD6", "#2F5A2B") if ok else ("#F6D9DF", "#8A2E44")
        chip_.setStyleSheet(f"background:{bg}; color:{fg}; border-radius:12px; padding:4px 12px;")
        head.addWidget(title)
        head.addWidget(chip_)
        head.addStretch(1)
        self.detail.addLayout(head)
        self.detail.addWidget(label(f"Puzzle {info.puzzle_id}, lưới {info.size}×{info.size}." if ok else "File này không thể mở.", "body", T.INK_SOFT))
        self.detail.addSpacing(6)
        for name, note, good in checks_for(info):
            self.detail.addWidget(self._check(name, note, good))
        self.detail.addStretch(1)

    @staticmethod
    def _check(name: str, note: str, good: bool | None) -> QFrame:
        bg, dot, mark = GOOD if good is True else BAD if good is False else NA
        f = QFrame()
        f.setObjectName("check")
        f.setMinimumHeight(48)
        f.setStyleSheet(f"QFrame#check {{ background:{bg}; border-radius:14px; }}")
        row = QHBoxLayout(f)
        row.setContentsMargins(14, 8, 14, 8)
        row.setSpacing(12)
        d = QLabel(mark)
        d.setFont(T.font("label"))
        d.setFixedSize(26, 26)
        d.setAlignment(Qt.AlignmentFlag.AlignCenter)
        d.setStyleSheet(f"background:{dot}; color:{T.CREAM}; border-radius:13px;")
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addWidget(label(name, "lead"))
        col.addWidget(label(note, "body", T.INK_SOFT, wrap=True))
        row.addWidget(d, 0, Qt.AlignmentFlag.AlignTop)
        row.addLayout(col, 1)
        return f

    # -- hành động --
    def _open(self) -> None:
        if self.infos and not self.infos[self.index].error:
            self.path = self.infos[self.index].path
            self.accept()

    def _browse(self) -> None:
        if path := browse_file(self):
            self.path = path
            self.accept()

    def keyPressEvent(self, e):
        k = e.key()
        if k in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            self.select(self.index + (1 if k == Qt.Key.Key_Down else -1))
        elif k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._open()
        else:
            super().keyPressEvent(e)


def pick_puzzle(parent: QWidget, backend: GameBackend) -> str | None:
    """Hiện hộp Mở puzzle; trả về đường dẫn file đã chọn hoặc None nếu hủy."""
    d = OpenPuzzleDialog(parent, backend)
    return d.path if d.exec() else None
