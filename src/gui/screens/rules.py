"""Hộp Cách chơi theo design (board0, lớp phủ "rules"): hai cột, nút Đã hiểu."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QStackedWidget, QVBoxLayout, QWidget

from ...contracts.models import Clue
from .. import theme as T
from ..components import SegmentedTabs, Swatch, button, label
from ..components.clue_list import clue_rich
from ..components.dialogs import Modal

LINE = "#EBDDB9"
LEFT = [
    ("Mục tiêu", ["Bàn chơi N×N (có bản 3×3, 4×4 và 5×5). Mỗi ô là một nhân vật: Vô tội hoặc Tội phạm.",
                  "Lật dần các lá bài bằng cách kết luận đúng những ô mà manh mối chứng minh được."]),
    ("Một nước đi", ["Chạm một ô đã lật để xem manh mối: vùng manh mối nhắc tới được tô sáng. Chạm lại để bỏ chọn.",
                     "Chọn một ô chưa lật, rồi bấm Vô tội hoặc Tội phạm.",
                     "Solver kiểm tra kết luận trên các manh mối đã lật, rồi trả về một phản hồi."]),
    ("Manh mối", ["FLAVOR (lời kể, không ràng buộc), FACT, SAME, DIFFERENT, EXACTLY, AT_LEAST, AT_MOST, PARITY, COUNT_COMPARE.",
                  "Áp dụng cho một hàng, một cột, các ô lân cận hoặc một danh sách ô."]),
]
RESULTS = [("ACCEPTED", T.TEAL, T.CREAM, "Đã chứng minh. Lá bài được lật."),
           ("NOT_PROVABLE", T.AMBER, T.INK, "Chưa đủ dữ kiện. Bàn chơi không đổi."),
           ("CONTRADICTED", T.BERRY, "#FFFFFF", "Điều ngược lại đã được chứng minh."),
           ("INCONSISTENT", T.PLUM, T.CREAM, "Bộ manh mối tự mâu thuẫn.")]
TOOLS = ["Hint có hai bước: bấm lần đầu để khoanh các manh mối cần đọc, bấm lần nữa để chỉ ra ô kết luận được.",
         "Auto Solve chạy từng bước, có nút Tạm dừng và Tốc độ. Kết thúc ở SOLVED, STUCK, INCONSISTENT hoặc ERROR; STUCK là chưa giải xong.",
         "Sổ suy luận (N) cho xem truy vấn SAT, trace và KB đứng sau mỗi bước. Phím tắt: H, A, Esc, F11."]


# Trang "Đọc manh mối". Luật và cách hiểu từ ngữ theo trang hướng dẫn của game gốc (knotwise.games), đã đối chiếu với CONTRACT §8.
SAMPLE = Clue("DEMO", "EXACTLY", {"k": 3, "region": {"type": "NEIGHBORS", "cell": "C1"}})
KEYS = [((T.SKY, T.SKY, 0, False), "Xanh: ô gốc, manh mối đo từ ô này"),
        ((T.AMBER, T.AMBER, 0, False), "Vàng: vùng được manh mối đếm"),
        ((T.VIOLET, T.VIOLET, 0, False), "Tím: ô được gọi tên hoặc vế so sánh; ô Hint chỉ ra"),
        ((T.INDIGO, T.INDIGO, 0, True), "Vòng đứt chàm: manh mối cần đọc (Hint bước 1)")]
READ_INTRO = ("Chạm một ô đã lật: thẻ nổi lên cùng kính lúp, thẻ không liên quan mờ đi, chữ trong câu tô màu theo ô nó nhắc tới. "
              "Mỗi thẻ chỉ có một viền trong; thẻ có hai vai trò thì viền chia cung hai màu. "
              "Thẻ bạn chạm giữ manh mối, không nhất thiết là ô câu nói tới.")
RULES = ["Mọi manh mối đều đúng, kể cả manh mối nằm trên thẻ của tội phạm.",
         "Nghề chỉ là nghề: một đầu bếp không đáng ngờ hơn một bảo vệ. Chỉ manh mối mới gắn nghề với tội hay vô tội.",
         "Với puzzle hợp lệ, luôn có ít nhất một kết luận suy ra được, không phải đoán. Chưa thấy thì đọc lại một từ trong manh mối, "
         "hoặc xem manh mối của lá bài vừa lật."]
WORDS = ["Hàng đếm từ trên xuống (1, 2, 3…), cột là chữ từ trái sang (A, B, C…). C2 là cột C, hàng 2.",
         "Các ô quanh X: mọi ô chạm X, kể cả đường chéo (tối đa 8 ô, ít hơn ở cạnh và góc). Không tính chính X.",
         "Đúng N là chính xác N (đúng 0 là không có ai). Ít nhất N là N trở lên. Nhiều nhất N là N trở xuống.",
         "Số lẻ là 1, 3, 5…; số chẵn gồm cả 0.",
         "Nhiều hơn / ít hơn chỉ so hai vế với nhau; vế nhỏ hơn vẫn có thể bằng 0."]

COL_W = (860 - 56 - 32) // 2  # bề rộng một cột


def wrapped(text: str, width: int, color: str = T.INK) -> QLabel:
    lb = label(text, "body", color, wrap=True)
    lb.setFixedHeight(lb.heightForWidth(width))
    return lb


def _bullets(title: str, items: list[str]) -> QVBoxLayout:
    col = QVBoxLayout()
    col.setSpacing(8)
    t = label(title, "subtitle")
    t.setFont(T.font("name", 17 / 17))
    col.addWidget(t)
    for text in items:
        row = QHBoxLayout()
        row.setSpacing(10)
        dot = QLabel()
        dot.setFixedSize(8, 8)
        dot.setStyleSheet(f"background:{T.AMBER}; border-radius:4px;")
        dwrap = QVBoxLayout()
        dwrap.setContentsMargins(0, 7, 0, 0)
        dwrap.addWidget(dot)
        dwrap.addStretch(1)
        row.addLayout(dwrap)
        row.addWidget(wrapped(text, COL_W - 18), 1)
        col.addLayout(row)
    return col


def _bar(name: str, side: str, h: int) -> tuple[QFrame, QHBoxLayout]:
    f = QFrame()
    f.setObjectName(name)
    f.setFixedHeight(h)
    f.setStyleSheet(f"QFrame#{name} {{ border:0; border-{side}:2px solid {LINE}; }}")
    row = QHBoxLayout(f)
    row.setContentsMargins(28, 0, 28, 0)
    return f, row


class RulesDialog(Modal):
    def __init__(self, parent: QWidget):
        super().__init__(parent, 860)
        self.panel.setStyleSheet("QFrame#panel { border-radius:26px; }")
        box = self.panel.box
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        head, hrow = _bar("hd", "bottom", 84)
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addStretch(1)
        title = label("Cách chơi", "display")
        title.setFont(T.font("display", 26 / 44))
        col.addWidget(title)
        col.addWidget(label("Luật của Griductive, đúng như solver kiểm tra.", "body", T.INK_SOFT))
        col.addStretch(1)
        hrow.addLayout(col, 1)
        close = button("", "sand", "close")
        close.setFixedSize(44, 47)
        close.clicked.connect(self.accept)
        hrow.addWidget(close)
        box.addWidget(head)
        self.tabs = SegmentedTabs([("Luật chơi", "play"), ("Đọc manh mối", "read")])
        self.tabs.setFixedWidth(340)
        trow = QHBoxLayout()
        trow.setContentsMargins(24, 12, 28, 0)
        trow.addWidget(self.tabs)
        trow.addStretch(1)
        box.addLayout(trow)
        self.pages = QStackedWidget()
        self.tabs.changed.connect(self._show)
        cols = QHBoxLayout()
        cols.setContentsMargins(28, 10, 28, 12)
        cols.setSpacing(32)
        left = QVBoxLayout()
        left.setSpacing(16)
        for title_, items in LEFT:
            left.addLayout(_bullets(title_, items))
        left.addStretch(1)
        right = QVBoxLayout()
        right.setSpacing(16)
        right.addLayout(self._results())
        right.addLayout(_bullets("Công cụ", TOOLS))
        note = wrapped("Không có lượt chơi, chia bài hay buộc tội. Chỉ có suy luận.", COL_W - 28, T.INK_SOFT)
        note.setFixedHeight(note.height() + 24)
        note.setObjectName("note")
        note.setStyleSheet(f"background:{T.SAND}; color:{T.INK_SOFT}; border-radius:14px; padding:12px 14px;")
        right.addWidget(note)
        right.addStretch(1)
        cols.addLayout(left, 1)
        cols.addLayout(right, 1)
        page = QWidget()
        page.setLayout(cols)
        self.pages.addWidget(page)
        self.pages.addWidget(self._reading_page())
        box.addWidget(self.pages, 1)
        foot, frow = _bar("ft", "top", 84)
        frow.addStretch(1)
        ok = button("Đã hiểu", "amber", key="Esc")
        ok.setMinimumHeight(48)
        ok.setFont(T.font("label", 15 / 14))
        ok.setDefault(True)
        ok.clicked.connect(self.accept)
        frow.addWidget(ok)
        box.addWidget(foot)

    def _show(self, key: str) -> None:
        self.tabs.set_current(key)
        self.pages.setCurrentIndex(self.tabs.keys().index(key))

    @staticmethod
    def _reading_page() -> QWidget:
        cols = QHBoxLayout()
        cols.setContentsMargins(28, 10, 28, 12)
        cols.setSpacing(32)
        left = QVBoxLayout()
        left.setSpacing(12)
        t = label("Đọc câu manh mối", "subtitle")
        t.setFont(T.font("name", 17 / 17))
        left.addWidget(t)
        left.addWidget(wrapped(READ_INTRO, COL_W))
        sample = QLabel(clue_rich(SAMPLE))  # câu mẫu tô màu đúng như trên bàn
        sample.setFont(T.font("body"))
        sample.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sample.setStyleSheet(f"background:{T.SAND}; color:{T.INK}; border-radius:14px; padding:12px 14px;")
        left.addWidget(sample)
        for args, text in KEYS:  # Swatch là QWidget nên chỉ dựng khi đã có QApplication, không dựng lúc import
            row = QHBoxLayout()
            row.setSpacing(8)
            row.addWidget(Swatch(*args), 0, Qt.AlignmentFlag.AlignTop)
            row.addWidget(label(text, "caption", T.INK_SOFT, wrap=True), 1)
            left.addLayout(row)
        left.addStretch(1)
        right = QVBoxLayout()
        right.setSpacing(16)
        right.addLayout(_bullets("Luật cần nhớ", RULES))
        right.addLayout(_bullets("Từ trong manh mối", WORDS))
        right.addStretch(1)
        cols.addLayout(left, 1)
        cols.addLayout(right, 1)
        page = QWidget()
        page.setLayout(cols)
        return page

    @staticmethod
    def _results() -> QVBoxLayout:
        col = QVBoxLayout()
        col.setSpacing(8)
        t = label("Phản hồi của solver", "subtitle")
        t.setFont(T.font("name", 17 / 17))
        col.addWidget(t)
        for code, bg, fg, text in RESULTS:
            row = QHBoxLayout()
            row.setSpacing(10)
            c = QLabel(code)
            f = T.font("chip")
            f.setLetterSpacing(f.SpacingType.AbsoluteSpacing, 0.5)  # 0.04em
            c.setFont(f)
            c.setFixedWidth(116)
            c.setAlignment(Qt.AlignmentFlag.AlignCenter)
            c.setStyleSheet(f"background:{bg}; color:{fg}; border-radius:12px; padding:3px 8px;")
            row.addWidget(c, 0, Qt.AlignmentFlag.AlignTop)
            row.addWidget(wrapped(text, COL_W - 126), 1)
            col.addLayout(row)
        return col


def show_rules(parent: QWidget) -> None:
    RulesDialog(parent).exec()
