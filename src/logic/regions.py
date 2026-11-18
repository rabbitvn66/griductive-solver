"""resolve_region: ROW, COLUMN, NEIGHBORS, EXPLICIT.

Owner: TV1
"""
import re

from src.contracts.errors import SchemaValidationError

_CELL_RE = re.compile(r"^([A-Z])([1-9][0-9]*)$")


def parse_cell(cell_id: str, size: int) -> tuple[int, int]:
    """'B2' -> (row=2, col=2), cả hai 1-based. Ném lỗi nếu sai/ngoài bàn."""
    if not isinstance(cell_id, str):
        raise SchemaValidationError(f"Cell ID phải là string: {cell_id!r}")
    m = _CELL_RE.match(cell_id)
    if not m:
        raise SchemaValidationError(f"Cell ID không hợp lệ: {cell_id!r}")
    col = ord(m.group(1)) - ord("A") + 1
    row = int(m.group(2))
    if not (1 <= col <= size and 1 <= row <= size):
        raise SchemaValidationError(f"Cell {cell_id} nằm ngoài bàn {size}x{size}")
    return row, col


def make_cell(row: int, col: int) -> str:
    return f"{chr(ord('A') + col - 1)}{row}"


def all_cells(size: int) -> list[str]:
    """Toàn bộ cell, row-major: A1, B1, C1, A2, ..."""
    return [make_cell(r, c) for r in range(1, size + 1) for c in range(1, size + 1)]


def resolve_region(region: dict, size: int) -> list[str]:
    """Cell ID duy nhất, sort row-major. Ném SchemaValidationError nếu
    ra ngoài bàn, trùng ô, hoặc vùng rỗng."""
    if not isinstance(region, dict) or "type" not in region:
        raise SchemaValidationError(f"Region không hợp lệ: {region!r}")

    rtype = region["type"]

    if rtype == "ROW":
        idx = region.get("index")
        if isinstance(idx, bool) or not isinstance(idx, int) or not 1 <= idx <= size:
            raise SchemaValidationError(f"ROW index không hợp lệ: {idx!r}")
        cells = [make_cell(idx, c) for c in range(1, size + 1)]

    elif rtype == "COLUMN":
        idx = region.get("index")
        if not isinstance(idx, str) or len(idx) != 1 or not "A" <= idx <= "Z":
            raise SchemaValidationError(f"COLUMN index không hợp lệ: {idx!r}")
        col = ord(idx) - ord("A") + 1
        if col > size:
            raise SchemaValidationError(f"Cột {idx} nằm ngoài bàn {size}x{size}")
        cells = [make_cell(r, col) for r in range(1, size + 1)]

    elif rtype == "NEIGHBORS":
        r0, c0 = parse_cell(region.get("cell"), size)
        cells = [
            make_cell(r, c)
            for r in range(r0 - 1, r0 + 2)
            for c in range(c0 - 1, c0 + 2)
            if (r, c) != (r0, c0) and 1 <= r <= size and 1 <= c <= size
        ]

    elif rtype == "EXPLICIT":
        raw = region.get("cells")
        if not isinstance(raw, list):
            raise SchemaValidationError("EXPLICIT cần 'cells' là list")
        for c in raw:
            parse_cell(c, size)  # kiểm tra từng ô
        if len(set(raw)) != len(raw):
            raise SchemaValidationError(f"EXPLICIT có ô trùng: {raw}")
        cells = list(raw)

    else:
        raise SchemaValidationError(f"Loại region không hỗ trợ: {rtype!r}")

    if not cells:
        raise SchemaValidationError(f"Region rỗng: {region}")

    return sorted(cells, key=lambda cid: parse_cell(cid, size))