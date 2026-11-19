"""Các thành phần giao diện dùng lại. Mỗi file một nhóm: sửa một thành phần không đụng file khác."""
from .action_bar import PILL, SPEEDS, ActionBar
from .board import Board, animal_renderer
from .buttons import button, icon, set_variant
from .clue_list import CLUE_ROW_W, ClueRow, CluePanel, Swatch
from .dialogs import Summary, confirm, show_error, show_pause, show_quit, show_result, stat_tile
from .dock import Dock
from .feedback_bar import BAR_STYLES, FeedbackBar
from .hud import HudHeader, Logo
from .notes_drawer import NOTE_CARD_W, NotesDrawer
from .primitives import ElidedLabel, Felt, KeyHints, Panel, ProgressBar, chip, clear, fit_height, label, refit_scroll, scroll_area, shadow
from .tabs import SegmentedTabs
from .toggle import Toggle
