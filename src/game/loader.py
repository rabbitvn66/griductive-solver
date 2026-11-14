import json
import re

from src.contracts.errors import SchemaValidationError
from src.contracts.models import Clue
from src.logic.regions import resolve_region


# Each clue type has its own parameters. The shared fields, clue_id and type,
# are stored separately on the Clue object.
CLUE_KEYS = {
    "FACT": {"cell", "status"},
    "SAME": {"cells"},
    "DIFFERENT": {"cells"},
    "EXACTLY": {"k", "region"},
    "AT_LEAST": {"k", "region"},
    "AT_MOST": {"k", "region"},
    "PARITY": {"parity", "region"},
    "COUNT_COMPARE": {"left_region", "operator", "right_region"},
    "FLAVOR": {"text"}
}


def validate_cell(cell: str, size: int) -> None:
    """Check that a cell ID is correctly formatted and lies on the board."""
    if not isinstance(cell, str):
        raise SchemaValidationError("Cell must be a string")

    # Accept A1, but reject lowercase letters, row zero, and leading zeros.
    if not re.fullmatch(r"[A-Z][1-9][0-9]*", cell):
        raise SchemaValidationError(f"Cell ID is invalid: {cell}")

    col = ord(cell[0]) - ord("A") + 1
    row = int(cell[1:])

    # A correctly formatted ID can still be outside the board.
    if not (1 <= col <= size and 1 <= row <= size):
        raise SchemaValidationError(f"{cell} is out of bounds")


def validate_region(region: dict, size: int) -> list[str]:
    """Validate a region and return the cell IDs it contains."""
    if not isinstance(region, dict):
        raise SchemaValidationError("Region must be an object")

    region_type = region.get("type")

    if region_type == "ROW":
        if set(region) != {"type", "index"}:
            raise SchemaValidationError("ROW requires type and index")

        index = region["index"]
        # Check the exact type so JSON true and false are not accepted.
        if type(index) is not int or not 1 <= index <= size:
            raise SchemaValidationError("Invalid row index")

    elif region_type == "COLUMN":
        if set(region) != {"type", "index"}:
            raise SchemaValidationError("COLUMN requires type and index")

        index = region["index"]
        if (
            not isinstance(index, str)
            or len(index) != 1
            or not ("A" <= index <= chr(64 + size))
        ):
            raise SchemaValidationError("Invalid column index")

    elif region_type == "NEIGHBORS":
        if set(region) != {"type", "cell"}:
            raise SchemaValidationError("NEIGHBORS requires type and cell")

        # Validate the center cell; the shared resolver finds its neighbors.
        validate_cell(region["cell"], size)

    elif region_type == "EXPLICIT":
        if set(region) != {"type", "cells"}:
            raise SchemaValidationError("EXPLICIT requires type and cells")

        cells = region["cells"]
        if not isinstance(cells, list) or not cells:
            raise SchemaValidationError("EXPLICIT cells must be a nonempty list")

        # Validate items before using set() so a nested list raises a schema error.
        for cell in cells:
            validate_cell(cell, size)

        if len(cells) != len(set(cells)):
            raise SchemaValidationError("Duplicate cells in region")

    else:
        raise SchemaValidationError(f"Unknown region type: {region_type!r}")

    return resolve_region(region, size)


def validate_clue(data: dict, size: int) -> dict:
    """Validate a clue's parameters and return them for Clue.params."""
    if not isinstance(data, dict):
        raise SchemaValidationError("Clue must be a JSON object")

    if "clue_id" not in data or "type" not in data:
        raise SchemaValidationError("Missing clue_id or type")

    clue_type = data["type"]

    # Check the type first so an invalid value such as [] is not used as a key.
    if not isinstance(clue_type, str) or clue_type not in CLUE_KEYS:
        raise SchemaValidationError(f"Unknown clue type: {clue_type!r}")

    params = {
        key: value
        for key, value in data.items()
        if key not in ("clue_id", "type")
    }

    expected_keys = CLUE_KEYS[clue_type]
    if set(params) != expected_keys:
        raise SchemaValidationError(
            f"{clue_type} requires {sorted(expected_keys)}"
        )

    if clue_type == "FACT":
        validate_cell(params["cell"], size)
        if params["status"] not in ("CRIMINAL", "INNOCENT"):
            raise SchemaValidationError("Invalid FACT status")

    elif clue_type in ("SAME", "DIFFERENT"):
        cells = params["cells"]
        if not isinstance(cells, list) or len(cells) != 2:
            raise SchemaValidationError("SAME/DIFFERENT requires two cells")

        for cell in cells:
            validate_cell(cell, size)

        # SAME refers to equal statuses, not identical cell IDs.
        if cells[0] == cells[1]:
            raise SchemaValidationError("Two cells must be different")

    elif clue_type in ("EXACTLY", "AT_LEAST", "AT_MOST"):
        cells = validate_region(params["region"], size)
        k = params["k"]

        # k counts Criminals, so it cannot exceed the number of cells.
        if type(k) is not int or not 0 <= k <= len(cells):
            raise SchemaValidationError("Invalid counting value k")

    elif clue_type == "PARITY":
        validate_region(params["region"], size)
        if params["parity"] not in ("ODD", "EVEN"):
            raise SchemaValidationError("Parity must be either EVEN or ODD")

    elif clue_type == "COUNT_COMPARE":
        validate_region(params["left_region"], size)
        validate_region(params["right_region"], size)

        if params["operator"] not in ("EQ", "LT", "LE", "GT", "GE"):
            raise SchemaValidationError("Invalid comparison operator")
    elif clue_type == "FLAVOR":
        if not isinstance(params["text"], str) or not params["text"].strip():
            raise SchemaValidationError("Flavor text must be nonempty") 

    return params


def read_json(path: str) -> dict:
    """Read a UTF-8 JSON file and require an object at the top level."""
    try:
        with open(path, "r", encoding="utf-8") as file:
            data = json.load(file)
    except FileNotFoundError:
        raise SchemaValidationError(f"File not found: {path}")
    except json.JSONDecodeError as error:
        raise SchemaValidationError(f"Invalid JSON: {error}")
    except (OSError, UnicodeError) as error:
        raise SchemaValidationError(f"Cannot read file: {error}")

    if not isinstance(data, dict):
        raise SchemaValidationError("Puzzle must be an object")

    return data


def parse_clue(clue: dict, size: int) -> Clue:
    """Convert one validated JSON clue into a Clue object."""
    if not isinstance(clue, dict):
        raise SchemaValidationError("Clue must be an object")

    clue_id = clue.get("clue_id")
    clue_type = clue.get("type")

    if not isinstance(clue_id, str) or not clue_id.strip():
        raise SchemaValidationError("Invalid clue_id")

    if not isinstance(clue_type, str) or not clue_type.strip():
        raise SchemaValidationError("Invalid clue_type")

    params = validate_clue(clue, size)
    return Clue(clue_id=clue_id, type=clue_type, params=params)


def parse_clues(raw_clues: object, size: int) -> dict[str, Clue]:
    """Build a lookup table keyed by clue ID."""
    if not isinstance(raw_clues, list):
        raise SchemaValidationError("Clues must be a list")

    clues_by_id: dict[str, Clue] = {}

    for raw_clue in raw_clues:
        clue = parse_clue(raw_clue, size)

        # Reject duplicate IDs instead of silently overwriting an earlier clue.
        if clue.clue_id in clues_by_id:
            raise SchemaValidationError(f"Duplicate clue_id: {clue.clue_id}")

        clues_by_id[clue.clue_id] = clue

    return clues_by_id


def required_text(value: object, field: str) -> str:
    """Require a string that is not empty or whitespace-only."""
    if not isinstance(value, str) or not value.strip():
        raise SchemaValidationError(f"{field} must be a nonempty string")
    return value


def load_puzzle(path: str) -> dict:
    """Load and validate the full puzzle data for the Game Engine."""
    data = read_json(path)

    required = {"puzzle_id", "size", "characters", "clues", "initial_revealed"}
    if set(data) != required:
        raise SchemaValidationError(f"Puzzle requires {sorted(required)}")

    puzzle_id = required_text(data["puzzle_id"], "puzzle_id")
    size = data["size"]

    if type(size) is not int or size <= 0:
        raise SchemaValidationError("Invalid board size")

    raw_characters = data["characters"]
    if not isinstance(raw_characters, list):
        raise SchemaValidationError("Characters must be a list")

    # With valid, unique cell IDs, exactly size² characters fill the board.
    if len(raw_characters) != size * size:
        raise SchemaValidationError(f"Expected {size * size} characters")

    # Parse clues first so each character's clue_id can be resolved.
    clues_by_id = parse_clues(data["clues"], size)
    characters = []
    seen_cells = set()

    for i, char in enumerate(raw_characters):
        label = f"characters[{i}]"
        if not isinstance(char, dict):
            raise SchemaValidationError(f"{label} must be an object")

        # Use get() so missing fields produce schema errors, not KeyError.
        cell_id = required_text(char.get("cell_id"), f"{label}.cell_id")
        validate_cell(cell_id, size)
        if cell_id in seen_cells:
            raise SchemaValidationError(f"Duplicate cell_id: {cell_id}")

        status = char.get("status")
        if status not in ("CRIMINAL", "INNOCENT"):
            raise SchemaValidationError(f"{label}.status is invalid: {status!r}")

        clue_id = required_text(char.get("clue_id"), f"{label}.clue_id")
        if clue_id not in clues_by_id:
            raise SchemaValidationError(f"{cell_id}: unknown clue_id {clue_id!r}")

        # Store the actual Clue, even if the character starts face down.
        characters.append({
            "cell_id": cell_id,
            "name": required_text(char.get("name"), f"{label}.name"),
            "profession": required_text(char.get("profession"), f"{label}.profession"),
            "status": status,
            "clue": clues_by_id[clue_id],
        })
        seen_cells.add(cell_id)

    # initial_revealed contains cell IDs, not clue IDs or Clue objects.
    initial = data["initial_revealed"]
    if not isinstance(initial, list):
        raise SchemaValidationError("initial_revealed must be a list")

    seen_initial = set()
    for cell_id in initial:
        validate_cell(cell_id, size)
        if cell_id not in seen_cells:
            raise SchemaValidationError(f"Unknown initial cell: {cell_id}")
        if cell_id in seen_initial:
            raise SchemaValidationError(f"Duplicate initial cell: {cell_id}")
        seen_initial.add(cell_id)

    # This is private puzzle data. The Engine creates PublicState separately.
    return {
        "puzzle_id": puzzle_id,
        "size": size,
        "characters": tuple(characters),
        "clues_by_id": clues_by_id,
        "initial_revealed": tuple(initial),
    }