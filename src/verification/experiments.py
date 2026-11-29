"""Chạy thí nghiệm, ghi ExperimentResult.

Owner: TV5
"""

import argparse
import csv
import hashlib
import json
import platform
import statistics
import sys
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
from itertools import product
from pathlib import Path
from tempfile import mkdtemp
from typing import Iterable

from src.contracts.models import ExperimentResult
from src.verification.experiment_case import MODES, VARIANTS, run_case


def _sat_totals(rows: list[ExperimentResult]) -> dict[str, int]:
    return {
        "total_sat_calls": sum(row.sat_calls for row in rows),
        "total_decisions": sum(row.decisions for row in rows),
        "total_propagations": sum(row.propagations for row in rows),
        "total_backtracks": sum(row.backtracks for row in rows),
    }


def aggregate_stats(results: Iterable[ExperimentResult]) -> dict[str, int | float]:
    rows = list(results)
    return {
        "puzzles": len(rows),
        **_sat_totals(rows),
        "total_deduction_steps": sum(row.deduction_steps for row in rows),
        "total_runtime_ms": sum((row.runtime_ms for row in rows), 0.0),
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


def _file_hash(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def _configuration_summary(variant: str, mode: str, rows: list[ExperimentResult]) -> dict:
    solved_runtimes = [row.solve_runtime_ms for row in rows if row.outcome == "SOLVED"]
    return {
        "variant": variant,
        "mode": mode,
        "outcomes": dict(Counter(row.outcome for row in rows)),
        **_sat_totals(rows),
        "median_solve_runtime_ms_solved": statistics.median(solved_runtimes) if solved_runtimes else None,
    }


def run_suite(puzzles, output_dir, *, variants=VARIANTS, modes=MODES, repeats=1, timeout_seconds=30.0):
    """Use the same frozen puzzle list throughout and save each suite in its own directory."""
    paths = sorted({Path(p).resolve() for p in puzzles}, key=str)
    variants, modes = tuple(variants), tuple(modes)
    if not paths or not variants or not modes or type(repeats) is not int or repeats < 1:
        raise ValueError("Provide puzzles, configurations and positive repeats")
    if any(v not in VARIANTS for v in variants) or any(m not in MODES for m in modes):
        raise ValueError("Unknown variant or mode")
    output_root = Path(output_dir).resolve()
    if any(output_root == path or output_root in path.parents for path in paths):
        raise ValueError("Output directory must not contain the input puzzles")
    output_root.mkdir(parents=True, exist_ok=True)
    output = Path(mkdtemp(prefix="run-", dir=output_root))
    print(f"Experiment output: {output}", flush=True)
    dataset = [{"path": str(path), "sha256": _file_hash(path)} for path in paths]
    source_dir = Path(__file__).resolve().parents[1]
    manifest = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "python": sys.version, "platform": platform.platform(), "puzzles": dataset,
        "variants": variants, "modes": modes, "repeats": repeats,
        "timeout_seconds": timeout_seconds,
        "source_sha256": {
            str(path.relative_to(source_dir.parent)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(source_dir.rglob("*.py"))
        },
        "metric_definitions": {
            "cnf": "Maximum primary/auxiliary variable and clause counts across public KBs, including final KB",
            "sat": "Completed agent plus verifier gameplay queries; offline validation excluded",
            "runtime_ms": "Wall time including process startup, validation and solve",
            "solve_runtime_ms": "Controller.run wall time, excluding startup and validation",
            "timeout": "Partial snapshots; interrupted SAT query and uncompleted wave excluded",
            "baseline": "Agent and verifier query both hypotheses as needed, without model shortcut",
            "shortcut": "Agent and verifier skip the hypothesis already satisfied by the KB model",
        },
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    rows = []
    for variant, mode, repeat in product(variants, modes, range(1, repeats + 1)):
        for index, path in enumerate(paths):
            if _file_hash(path) != dataset[index]["sha256"]:
                raise RuntimeError(f"Input puzzle changed during comparison: {path}")
            trace_path = output / "traces" / f"{index:02d}_{variant}_{mode}_{repeat}.json"
            row = run_case(path, variant=variant, mode=mode, repeat=repeat,
                           timeout_seconds=timeout_seconds, trace_path=trace_path)
            rows.append(row)
            write_experiment_csv(rows, output / "results.csv")
            print(f"{path.name} | {variant}/{mode}/{repeat} | {row.outcome} | SAT={row.sat_calls}", flush=True)
    summary = [
        _configuration_summary(
            variant, mode, [row for row in rows if row.variant == variant and row.mode == mode]
        )
        for variant, mode in product(variants, modes)
    ]
    (output / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return rows


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Griductive experiments with fixed inputs and per-case timeouts")
    parser.add_argument("puzzles", nargs="*", type=Path)
    parser.add_argument("--output", type=Path, default=Path("experiments/latest"),
                        help="parent directory for separate run directories")
    parser.add_argument("--variants", nargs="+", choices=VARIANTS, default=VARIANTS)
    parser.add_argument("--modes", nargs="+", choices=MODES, default=MODES)
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--timeout", type=float, default=30.0)
    args = parser.parse_args()
    puzzles = args.puzzles or sorted((Path(__file__).resolve().parents[2] / "data/puzzles").glob("*.json"))
    try:
        run_suite(puzzles, args.output, variants=args.variants, modes=args.modes,
                  repeats=args.repeats, timeout_seconds=args.timeout)
    except (ValueError, OSError, RuntimeError) as exc:
        parser.exit(2, f"Experiment setup failed: {exc}\n")


if __name__ == "__main__":
    main()
