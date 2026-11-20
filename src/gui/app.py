"""MainWindow + run(). GUI chỉ nói chuyện với GameBackend (xem backend.py).

Owner: TV3
"""
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QKeySequence, QPalette, QShortcut
from PySide6.QtWidgets import QApplication, QMainWindow, QStackedWidget, QWidget

from ..contracts.errors import ProjectError
from . import motion, settings, sound
from . import theme as T
from .backend import GameBackend
from .components import show_error, show_quit
from .components.hud import app_icon
from .screens import GamePage, HomePage, pick_puzzle, show_rules, show_settings
from .screens.picker import browse_file


class MainWindow(QMainWindow):
    def __init__(self, backend: GameBackend):
        super().__init__()
        self.setWindowTitle("Griductive Solver")
        self.setMinimumSize(1280, 780)
        self.resize(1440, 900)
        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)
        self.backend = backend
        self.home, self.game = HomePage(), GamePage(backend)
        for page in (self.home, self.game):
            self.stack.addWidget(page)
        self.home.play.connect(self.show_picker)
        self.home.resume.connect(lambda: self._goto(self.game))
        self.home.rules.connect(lambda: show_rules(self))
        self.home.openFile.connect(self.browse_puzzle)
        self.home.settings.connect(lambda: show_settings(self))
        self.home.quit.connect(self.confirm_quit)
        QShortcut(QKeySequence("F11"), self, lambda: self.set_fullscreen(not self.isFullScreen()))
        self.game.goHome.connect(self.show_home)
        self.game.goPicker.connect(self.show_picker)
        self.show_home()

    def set_fullscreen(self, on: bool) -> None:
        """Bật/tắt toàn màn hình (F11 hoặc Cài đặt) và nhớ lựa chọn cho lần mở sau."""
        if on != self.isFullScreen():
            self.showFullScreen() if on else self.showNormal()
        settings.set("fullscreen", on)

    def show_home(self) -> None:
        st = self.game.state
        info = f"Ván đang chơi: {st.puzzle_id} · {st.size}×{st.size} · {self.game._revealed()}/{len(st.characters)} ô đã lật" if st else ""
        self.home.set_resumable(self.game.has_game, info)
        self._goto(self.home)

    def _goto(self, page: QWidget) -> None:
        """Đổi trang bằng mờ chéo. Ép bố cục trang đích xong trước khi hiện để không thấy nút nhảy chỗ."""
        if page is not self.stack.currentWidget() and page.layout():
            page.resize(self.stack.size())
            page.layout().activate()
        motion.crossfade(self.stack, lambda: self.stack.setCurrentWidget(page))

    def show_picker(self) -> None:
        """Hộp Mở puzzle nổi trên màn đang hiện (Menu hoặc ván đang chơi); hủy thì không đổi gì."""
        if path := pick_puzzle(self, self.backend):
            self.open_puzzle(path)

    def browse_puzzle(self) -> None:
        if path := browse_file(self):  # hủy hộp thoại thì ở lại Menu
            self.open_puzzle(path)

    def confirm_quit(self) -> None:
        st = self.game.state
        if show_quit(self, st.puzzle_id if st else None):
            self.close()

    def open_puzzle(self, path: str) -> None:
        try:
            self.game.open_path(path)
        except ProjectError as e:
            show_error(self, e, "Không mở được puzzle")
            return
        self._goto(self.game)


def create_app() -> QApplication:
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication.instance() or QApplication(sys.argv)
    if sys.platform == "win32":  # không có ID riêng thì thanh tác vụ gom cửa sổ vào python.exe và hiện icon của Python
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Griductive.Solver")
    app.setWindowIcon(app_icon())
    T.load_fonts()
    app.setStyle("Fusion")
    pal = app.palette()
    for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText):
        pal.setColor(role, QColor(T.INK))  # cố định giao diện sáng, không theo chế độ tối của hệ điều hành
    pal.setColor(QPalette.ColorRole.Window, QColor(T.CREAM))
    app.setPalette(pal)
    app.setFont(T.font("body"))
    app.setStyleSheet(T.QSS)
    return app


def run(backend: GameBackend | None = None) -> int:
    app = create_app()
    if backend is None:
        # shortcut: backend mô phỏng cho đến khi Controller (TV4) có adapter GameBackend thật.
        from ..mock.mock_backend import MockBackend
        backend = MockBackend()
    win = MainWindow(backend)
    win.showFullScreen() if settings.get("fullscreen") else win.show()
    sound.warm_up()
    return app.exec()
