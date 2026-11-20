"""SemanticEvaluator cho 8 loại clue (không gọi encoder).

Owner: TV5
"""

import re
from typing import Any, Mapping

from src.contracts.errors import CNFEncodingError, SchemaValidationError


class SemanticEvaluator:
    """Đánh giá semantics trực tiếp từ clue và assignment đầy đủ."""

    def evaluate(
        self,
        clue: Any,
        assignment: dict[str, bool],
        size: int,
    ) -> bool:
        clue_type, params = self._normalize_clue(clue)
        if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
            raise SchemaValidationError("size must be a positive integer")
        if not isinstance(assignment, Mapping):
            raise SchemaValidationError("assignment must be a mapping")

        if clue_type == "FACT":
            cell = self._required(params, "cell")
            value = self._normalize_status(self._required(params, "status"))
            return self._assignment_value(assignment, cell, size) == value

        if clue_type == "FLAVOR":
            text = self._required(params, "text")
            if not isinstance(text, str) or not text.strip():
                raise SchemaValidationError("Flavor text must be nonempty")
            raise CNFEncodingError(
                "FLAVOR is non-logical and has no semantic truth assignment"
            )

        if clue_type in {"SAME", "DIFFERENT"}:
            cells = self._two_distinct_cells(params, size)
            left = self._assignment_value(assignment, cells[0], size)
            right = self._assignment_value(assignment, cells[1], size)
            return left == right if clue_type == "SAME" else left != right

        if clue_type in {"EXACTLY", "AT_LEAST", "AT_MOST"}:
            k = self._count_param(params)
            cells = self.resolve_region(params.get("region"), size)
            if k > len(cells):
                raise SchemaValidationError("k cannot exceed region size")
            count = sum(self._assignment_value(assignment, cell, size) for cell in cells)
            if clue_type == "EXACTLY":
                return count == k
            if clue_type == "AT_LEAST":
                return count >= k
            return count <= k

        if clue_type == "PARITY":
            parity = str(self._required(params, "parity")).upper()
            if parity not in {"EVEN", "ODD"}:
                raise SchemaValidationError("parity must be EVEN or ODD")
            cells = self.resolve_region(params.get("region"), size)
            count = sum(self._assignment_value(assignment, cell, size) for cell in cells)
            return count % 2 == (0 if parity == "EVEN" else 1)

        if clue_type == "COUNT_COMPARE":
            operator = str(self._required(params, "operator")).upper()
            if operator not in {"EQ", "LT", "LE", "GT", "GE"}:
                raise SchemaValidationError("unsupported COUNT_COMPARE operator")
            left = self.resolve_region(params.get("left_region"), size)
            right = self.resolve_region(params.get("right_region"), size)
            left_count = sum(
                self._assignment_value(assignment, cell, size) for cell in left
            )
            right_count = sum(
                self._assignment_value(assignment, cell, size) for cell in right
            )
            if operator == "EQ":
                return left_count == right_count
            if operator == "LT":
                return left_count < right_count
            if operator == "LE":
                return left_count <= right_count
            if operator == "GT":
                return left_count > right_count
            return left_count >= right_count

        raise SchemaValidationError(f"unsupported clue type: {clue_type}")

    def resolve_region(self, region: Any, size: int) -> list[str]:
        if not isinstance(region, Mapping):
            raise SchemaValidationError("region must be an object")
        region_type = str(region.get("type", "")).upper()

        if region_type == "ROW":
            index = region.get("index")
            if not isinstance(index, int) or isinstance(index, bool) or not 1 <= index <= size:
                raise SchemaValidationError("ROW index out of range")
            return [
                f"{self._column_name(column)}{index}"
                for column in range(1, size + 1)
            ]

        if region_type == "COLUMN":
            index = region.get("index")
            if (
                not isinstance(index, str)
                or len(index) != 1
                or not "A" <= index <= "Z"
            ):
                raise SchemaValidationError("invalid COLUMN index")
            column = self._column_index(index)
            if not 1 <= column <= size:
                raise SchemaValidationError("COLUMN index out of range")
            column_name = self._column_name(column)
            return [f"{column_name}{row}" for row in range(1, size + 1)]

        if region_type == "NEIGHBORS":
            cell = region.get("cell")
            self._validate_cell(cell, size)
            row, column = self._parse_cell(cell)
            result = []
            for other_row in range(row - 1, row + 2):
                for other_column in range(column - 1, column + 2):
                    if (other_row, other_column) == (row, column):
                        continue
                    if 1 <= other_row <= size and 1 <= other_column <= size:
                        result.append(
                            f"{self._column_name(other_column)}{other_row}"
                        )
            return result

        if region_type == "EXPLICIT":
            cells = region.get("cells")
            if not isinstance(cells, list) or not cells:
                raise SchemaValidationError("EXPLICIT cells must be a non-empty list")
            if len(cells) != len(set(cells)):
                raise SchemaValidationError("EXPLICIT cells must be unique")
            for cell in cells:
                self._validate_cell(cell, size)
            return sorted(set(cells), key=lambda cell: self._region_sort_key(cell))

        raise SchemaValidationError(f"unsupported region type: {region_type}")

    def _normalize_clue(self, clue: Any) -> tuple[str, dict[str, Any]]:
        if isinstance(clue, Mapping):
            clue_type = clue.get("type")
            params = clue.get("params")
            if params is None:
                params = {key: value for key, value in clue.items() if key not in {"clue_id", "type"}}
        else:
            clue_type = getattr(clue, "type", None)
            params = getattr(clue, "params", None)
        if clue_type is None:
            raise SchemaValidationError("clue type is required")
        if not isinstance(params, Mapping):
            params = {}
        return str(clue_type).upper(), dict(params)

    def _required(self, params: Mapping[str, Any], name: str) -> Any:
        if name not in params:
            raise SchemaValidationError(f"missing clue parameter: {name}")
        return params[name]

    def _count_param(self, params: Mapping[str, Any]) -> int:
        k = self._required(params, "k")
        if not isinstance(k, int) or isinstance(k, bool) or k < 0:
            raise SchemaValidationError("k must be a non-negative integer")
        return k

    def _two_distinct_cells(
        self, params: Mapping[str, Any], size: int
    ) -> tuple[str, str]:
        cells = self._required(params, "cells")
        if not isinstance(cells, (list, tuple)) or len(cells) != 2:
            raise SchemaValidationError("cells must contain exactly two cell IDs")
        if cells[0] == cells[1]:
            raise SchemaValidationError("SAME and DIFFERENT require distinct cells")
        self._validate_cell(cells[0], size)
        self._validate_cell(cells[1], size)
        return cells[0], cells[1]

    def _normalize_status(self, status: Any) -> bool:
        value = str(status).upper()
        if value == "CRIMINAL":
            return True
        if value == "INNOCENT":
            return False
        raise SchemaValidationError("status must be CRIMINAL or INNOCENT")

    def _assignment_value(
        self, assignment: Mapping[str, bool], cell: str, size: int
    ) -> bool:
        self._validate_cell(cell, size)
        if cell not in assignment:
            raise SchemaValidationError(f"assignment missing cell: {cell}")
        value = assignment[cell]
        if not isinstance(value, bool):
            raise SchemaValidationError(f"assignment for {cell} must be boolean")
        return value

    def _validate_cell(self, cell: Any, size: int) -> None:
        if not isinstance(cell, str) or not re.fullmatch(r"[A-Z][1-9][0-9]*", cell):
            raise SchemaValidationError(f"invalid cell ID: {cell}")
        row, column = self._parse_cell(cell)
        if row > size or column > size:
            raise SchemaValidationError(f"cell out of range: {cell}")

    def _parse_cell(self, cell: str) -> tuple[int, int]:
        match = re.fullmatch(r"([A-Za-z]+)([1-9][0-9]*)", cell)
        if match is None:
            raise SchemaValidationError(f"invalid cell ID: {cell}")
        return int(match.group(2)), self._column_index(match.group(1).upper())

    def _region_sort_key(self, cell: str) -> tuple[int, int]:
        row, column = self._parse_cell(cell)
        return row, column

    def _column_index(self, name: str) -> int:
        value = 0
        for char in name:
            value = value * 26 + ord(char) - ord("A") + 1
        return value

    def _column_name(self, index: int) -> str:
        name = ""
        while index:
            index, remainder = divmod(index - 1, 26)
            name = chr(ord("A") + remainder) + name
        return name
