"""Chạy thí nghiệm, ghi ExperimentResult.

Owner: TV5
"""

import csv
from dataclasses import asdict
from pathlib import Path
from typing import Iterable

from src.contracts.models import ExperimentResult


def aggregate_stats(results: Iterable[ExperimentResult]) -> dict[str, int | float]:
    rows = list(results)
    if not rows:
        return {
            "puzzles": 0,
            "total_sat_calls": 0,
            "total_decisions": 0,
            "total_propagations": 0,
            "total_backtracks": 0,
            "total_deduction_steps": 0,
            "total_runtime_ms": 0.0,
        }
    return {
        "puzzles": len(rows),
        "total_sat_calls": sum(row.sat_calls for row in rows),
        "total_decisions": sum(row.decisions for row in rows),
        "total_propagations": sum(row.propagations for row in rows),
        "total_backtracks": sum(row.backtracks for row in rows),
        "total_deduction_steps": sum(row.deduction_steps for row in rows),
        "total_runtime_ms": sum(row.runtime_ms for row in rows),
    }


def write_experiment_csv(
    results: Iterable[ExperimentResult], output_path: str | Path
) -> None:
    rows = list(results)
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(ExperimentResult.__dataclass_fields__)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(asdict(row))
