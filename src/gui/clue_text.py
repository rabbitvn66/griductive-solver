"""Clue -> câu tiếng Việt và vùng highlight trên bàn. Chỉ đọc Clue.params (contract §19.1)."""
from dataclasses import dataclass
from html import escape

from ..contracts.models import Clue

COLS = "ABCDEFGHIJ"
OPS = {"EQ": "bằng", "LT": "ít hơn", "LE": "không nhiều hơn", "GT": "nhiều hơn", "GE": "không ít hơn"}
STATUS_VN = {"CRIMINAL": "Tội phạm", "INNOCENT": "Vô tội", "UNKNOWN": "Chưa rõ"}


def cell_index(cell_id: str, size: int) -> int:
    return (int(cell_id[1:]) - 1) * size + COLS.index(cell_id[0])


def region_cells(region: dict, size: int) -> list[str]:
    """Danh sách cell ID của vùng, row-major.

    shortcut: bản sao nhỏ của logic.regions.resolve_region (TV1), để GUI không phụ thuộc
    encoder. Thay bằng resolve_region khi module đó có.
    """
    t = region["type"]
    if t == "ROW":
        return [f"{COLS[c]}{region['index']}" for c in range(size)]
    if t == "COLUMN":
        return [f"{region['index']}{r + 1}" for r in range(size)]
    if t == "NEIGHBORS":
        c0, r0 = COLS.index(region["cell"][0]), int(region["cell"][1:]) - 1
        return [f"{COLS[c]}{r + 1}" for r in range(size) for c in range(size)
                if (r, c) != (r0, c0) and abs(r - r0) <= 1 and abs(c - c0) <= 1]
    return sorted(region["cells"], key=lambda x: cell_index(x, size))


# Vai trò của một đoạn chữ trong câu manh mối (cũng là vai trò của ô trên bàn, xem Focus):
#   "origin": ô gốc mà manh mối đo từ đó (tâm của "các ô quanh X"), "main": vùng/ô được nhắc tới,
#   "other": vế so sánh bên phải. "" là chữ thường.
Part = tuple[str, str]


def region_parts(region: dict, role: str = "main", lead: bool = False) -> list[Part]:
    t = region["type"]
    cap = (lambda s: s[0].upper() + s[1:]) if lead else (lambda s: s)  # noqa: E731
    if t == "ROW":
        return [(cap(f"hàng {region['index']}"), role)]
    if t == "COLUMN":
        return [(cap(f"cột {region['index']}"), role)]
    if t == "NEIGHBORS":
        return [(cap("các ô quanh "), role), (region["cell"], "origin")]
    return [(cap("nhóm " + ", ".join(region["cells"])), role)]


def clue_parts(clue: Clue) -> list[Part]:
    """Câu manh mối chia theo vai trò. Một nguồn duy nhất cho chữ thường (clue_text) và chữ tô màu (clue_html)."""
    p, t = clue.params, clue.type
    if t == "FLAVOR":
        return [(p.get("text", ""), "")]
    if t == "FACT":
        return [(p["cell"], "other"), (f" là {STATUS_VN[p['status']]}", "")]
    if t in ("SAME", "DIFFERENT"):
        return [(p["cells"][0], "other"), (" và ", ""), (p["cells"][1], "other"),
                (" cùng trạng thái" if t == "SAME" else " khác trạng thái", "")]
    if t in ("EXACTLY", "AT_LEAST", "AT_MOST"):
        word = {"EXACTLY": "đúng", "AT_LEAST": "ít nhất", "AT_MOST": "nhiều nhất"}[t]
        return [*region_parts(p["region"], lead=True), (f" có {word} {p['k']} tội phạm", "")]
    if t == "PARITY":
        return [("Số tội phạm ở ", ""), *region_parts(p["region"]), (f" là số {'chẵn' if p['parity'] == 'EVEN' else 'lẻ'}", "")]
    if t == "COUNT_COMPARE":
        return [("Số tội phạm ở ", ""), *region_parts(p["left_region"]), (f" {OPS[p['operator']]} số tội phạm ở ", ""),
                *region_parts(p["right_region"], "other")]
    return [(t, "")]


def clue_text(clue: Clue) -> str:
    return "".join(text for text, _ in clue_parts(clue))


def clue_html(clue: Clue, colors: dict[str, str]) -> str:
    """Câu manh mối với chữ tô màu theo vai trò (game gốc: màu chỉ hiện trên manh mối đang chọn, nên màu nào cũng nghĩa là "nhìn ở đây")."""
    return "".join(escape(text) if not role else f'<span style="color:{colors[role]}; font-weight:800;">{escape(text)}</span>'
                   for text, role in clue_parts(clue))


@dataclass(frozen=True)
class Focus:
    """Phần của bàn cần tô sáng cho một clue. A là vùng được đếm (vàng), B là vế so sánh bên phải hoặc ô được gọi tên (tím),
    origin là ô gốc mà clue đo từ đó (tâm của "các ô quanh X"; không nằm trong vùng vì "quanh" không tính chính nó)."""
    cells_a: frozenset[str] = frozenset()
    cells_b: frozenset[str] = frozenset()
    rows_a: frozenset[int] = frozenset()
    cols_a: frozenset[str] = frozenset()
    rows_b: frozenset[int] = frozenset()
    cols_b: frozenset[str] = frozenset()
    origin: frozenset[str] = frozenset()


def _axes(region: dict) -> tuple[frozenset[int], frozenset[str]]:
    if region["type"] == "ROW":
        return frozenset({int(region["index"])}), frozenset()
    if region["type"] == "COLUMN":
        return frozenset(), frozenset({region["index"]})
    return frozenset(), frozenset()


def _origin(region: dict) -> frozenset[str]:
    return frozenset({region["cell"]}) if region["type"] == "NEIGHBORS" else frozenset()


def clue_focus(clue: Clue, size: int) -> Focus:
    p, t = clue.params, clue.type
    if t == "FACT":
        return Focus(cells_b=frozenset({p["cell"]}))  # ô được gọi tên (game gốc: "person", tím)
    if t in ("SAME", "DIFFERENT"):
        return Focus(cells_b=frozenset(p["cells"]))
    if t in ("EXACTLY", "AT_LEAST", "AT_MOST", "PARITY"):
        rows, cols = _axes(p["region"])
        return Focus(cells_a=frozenset(region_cells(p["region"], size)), rows_a=rows, cols_a=cols, origin=_origin(p["region"]))
    if t == "COUNT_COMPARE":
        ra, ca = _axes(p["left_region"])
        rb, cb = _axes(p["right_region"])
        return Focus(frozenset(region_cells(p["left_region"], size)),
                     frozenset(region_cells(p["right_region"], size)), ra, ca, rb, cb,
                     _origin(p["left_region"]) | _origin(p["right_region"]))
    return Focus()


def clue_mentions(clue: Clue, cell_id: str, size: int) -> bool:
    f = clue_focus(clue, size)
    return cell_id in f.cells_a or cell_id in f.cells_b or cell_id in f.origin


def merge_focus(focuses: list[Focus]) -> Focus:
    u = lambda attr: frozenset().union(*(getattr(f, attr) for f in focuses))  # noqa: E731
    return Focus(u("cells_a"), u("cells_b"), u("rows_a"), u("cols_a"), u("rows_b"), u("cols_b"), u("origin"))
