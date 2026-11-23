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


# The worker is top-level so Windows multiprocessing can import it under spawn.
def _run_worker(path, variant, mode, repeat, connection):
    from time import perf_counter
    from src.agent.deduction import LogicAgent
    from src.agent.uniqueness import PuzzleValidator
    from src.agent.verifier import EntailmentVerdictVerifier
    from src.contracts.enums import VerdictOutcome
    from src.controller.controller import AutoSolveController
    from src.game.engine import GameEngine
    from src.game.loader import load_puzzle
    from src.logic.kb_builder import CNFEncoder
    from src.sat.dpll import DPLLSolver

    row = ExperimentResult(Path(path).stem, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0,
                           "RUNNING", variant=variant, mode=mode, repeat=repeat)
    started = perf_counter()
    solving_started = None
    trace = None
    pending_wave = 0

    def publish(final=False):
        row.runtime_ms = (perf_counter() - started) * 1000
        connection.send((asdict(row), trace if final else None, final))

    class MeasuredEncoder(CNFEncoder):
        def build_kb(self, state):
            formula = super().build_kb(state)
            row.primary_vars = max(row.primary_vars, formula.num_primary_vars)
            row.auxiliary_vars = max(row.auxiliary_vars, formula.num_aux_vars)
            row.cnf_clauses = max(row.cnf_clauses, len(formula.clauses))
            publish()
            return formula

    class MeasuredSolver:
        def __init__(self, role):
            self.role, self.solver = role, DPLLSolver()

        def solve(self, formula, assumptions=None):
            result = self.solver.solve(formula, assumptions)
            row.sat_calls += 1
            if self.role == "agent":
                row.agent_sat_calls += 1
            else:
                row.verifier_sat_calls += 1
            row.decisions += result.stats.decisions
            row.propagations += result.stats.propagations
            row.backtracks += result.stats.backtracks
            publish()
            return result

    class MeasuredEngine(GameEngine):
        def submit_verdict(self, cell_id, verdict):
            nonlocal pending_wave
            result = super().submit_verdict(cell_id, verdict)
            if result.outcome == VerdictOutcome.ACCEPTED:
                row.deduction_steps += 1
                pending_wave -= 1
                if pending_wave == 0:
                    row.reveal_waves += 1
                publish()
            return result

    class MeasuredController(AutoSolveController):
        def _find_verdicts(self, state):
            nonlocal pending_wave
            verdicts = super()._find_verdicts(state)
            pending_wave = len(verdicts)
            return verdicts

    try:
        full = load_puzzle(path)
        row.puzzle_id, row.size = full["puzzle_id"], full["size"]
        publish()
        shortcut = variant == "shortcut"
        verifier = EntailmentVerdictVerifier(MeasuredEncoder, MeasuredSolver("verifier"), shortcut)
        engine = MeasuredEngine(verifier)
        agent = LogicAgent(MeasuredEncoder, MeasuredSolver("agent"), shortcut)
        initial = engine.load(path)  # schema and truth checks, before gameplay
        MeasuredEncoder(initial.size).build_kb(initial)
        validator = PuzzleValidator(CNFEncoder, DPLLSolver())
        if not validator.check_uniqueness(list(full["clues_by_id"].values()), full["size"]):
            row.outcome, row.error = "INVALID", "Complete clue set does not have exactly one solution"
        else:
            row.validation_ms = (perf_counter() - started) * 1000
            solving_started = perf_counter()
            result = MeasuredController(engine, agent, mode, verifier).run()
            row.solve_runtime_ms = result.metrics.runtime_ms
            row.reveal_waves = result.metrics.waves
            row.deduction_steps = result.metrics.steps
            row.outcome, row.error = result.status.value, result.error
            # Include the final KB, even when no further deduction query is made.
            MeasuredEncoder(result.final_state.size).build_kb(result.final_state)
            trace = result.to_dict()
    except Exception as exc:
        row.outcome, row.error = "ERROR", f"{type(exc).__name__}: {exc}"
    finally:
        if solving_started is None:
            row.validation_ms = (perf_counter() - started) * 1000
        publish(final=True)
        connection.close()


def run_case(puzzle_path, *, variant="shortcut", mode="step", repeat=1,
             timeout_seconds=30.0, trace_path=None, worker=None):
    """Run one case in an isolated process, retaining partial metrics on timeout.

    CNF counts are maxima across PUBLIC KBs, including the final state. SAT
    statistics include completed gameplay queries of agent and verifier only.
    runtime_ms is parent wall time including process startup/validation; the
    separate solve_runtime_ms excludes both. Interrupted queries are excluded.
    """
    import math
    import multiprocessing as mp
    from time import perf_counter

    if variant not in {"shortcut", "baseline"} or mode not in {"step", "wave"}:
        raise ValueError("Unknown variant or mode")
    if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be finite and positive")
    if type(repeat) is not int or repeat < 1:
        raise ValueError("repeat must be a positive integer")
    ctx = mp.get_context("spawn")
    reader, writer = ctx.Pipe(duplex=False)
    process = ctx.Process(target=worker or _run_worker,
                          args=(str(puzzle_path), variant, mode, repeat, writer))
    row = ExperimentResult(Path(puzzle_path).stem, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0,
                           "RUNNING", variant=variant, mode=mode, repeat=repeat)
    started = perf_counter()
    process.start()
    writer.close()
    trace = None
    try:
        while True:
            remaining = timeout_seconds - (perf_counter() - started)
            if remaining <= 0:
                row.outcome, row.error = "TIMEOUT", f"Exceeded {timeout_seconds:g} seconds; metrics are partial"
                break
            if reader.poll(min(remaining, 0.05)):
                try:
                    payload, trace, final = reader.recv()
                except EOFError:
                    row.outcome, row.error = "ERROR", "Worker exited without a final result"
                    break
                row = ExperimentResult(**payload)
                if final:
                    break
            elif not process.is_alive():
                row.outcome, row.error = "ERROR", f"Worker exited with code {process.exitcode}"
                break
    finally:
        process.join(timeout=0.1)
        if process.is_alive():
            process.terminate()
            process.join()
        reader.close()
    row.runtime_ms = (perf_counter() - started) * 1000
    if trace_path is not None:
        import json
        target = Path(trace_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps({"result": asdict(row), "trace": trace},
                                     indent=2, ensure_ascii=False), encoding="utf-8")
    return row


def run_suite(puzzles, output_dir, *, variants=("baseline", "shortcut"),
              modes=("step", "wave"), repeats=1, timeout_seconds=30.0):
    """Use an identical, frozen puzzle list for every configuration and repeat."""
    import hashlib
    import json
    import platform
    import statistics
    import sys
    from collections import Counter
    from datetime import datetime, timezone

    paths = sorted({Path(p).resolve() for p in puzzles}, key=str)
    variants, modes = tuple(variants), tuple(modes)
    if not paths or not variants or not modes or type(repeats) is not int or repeats < 1:
        raise ValueError("Provide puzzles, configurations and positive repeats")
    if any(v not in {"baseline", "shortcut"} for v in variants) or any(m not in {"step", "wave"} for m in modes):
        raise ValueError("Unknown variant or mode")
    output = Path(output_dir)
    if any(output.resolve() == path or output.resolve() in path.parents for path in paths):
        raise ValueError("Output directory must not contain the input puzzles")
    output.mkdir(parents=True, exist_ok=True)
    dataset = [{"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()
                if path.is_file() else None} for path in paths]
    manifest = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "python": sys.version, "platform": platform.platform(), "puzzles": dataset,
        "variants": variants, "modes": modes, "repeats": repeats,
        "timeout_seconds": timeout_seconds,
        "source_sha256": {
            str(p.relative_to(Path(__file__).resolve().parents[2])): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted((Path(__file__).resolve().parents[1]).rglob("*.py"))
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
    for variant in variants:
        for mode in modes:
            for repeat in range(1, repeats+1):
                for index, path in enumerate(paths):
                    expected_hash = dataset[index]["sha256"]
                    actual_hash = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
                    if actual_hash != expected_hash:
                        raise RuntimeError(f"Input puzzle changed during comparison: {path}")
                    row = run_case(path, variant=variant, mode=mode, repeat=repeat,
                                   timeout_seconds=timeout_seconds,
                                   trace_path=output / "traces" / f"{index:02d}_{variant}_{mode}_{repeat}.json")
                    rows.append(row)
                    write_experiment_csv(rows, output / "results.csv")
                    print(f"{path.name} | {variant}/{mode}/{repeat} | {row.outcome} | SAT={row.sat_calls}", flush=True)
    summary = []
    for variant in variants:
        for mode in modes:
            group = [r for r in rows if r.variant == variant and r.mode == mode]
            summary.append({"variant":variant, "mode":mode,
                            "outcomes":dict(Counter(r.outcome for r in group)),
                            "total_sat_calls":sum(r.sat_calls for r in group),
                            "total_decisions":sum(r.decisions for r in group),
                            "total_propagations":sum(r.propagations for r in group),
                            "total_backtracks":sum(r.backtracks for r in group),
                            "median_solve_runtime_ms_solved":statistics.median([r.solve_runtime_ms for r in group if r.outcome == "SOLVED"]) if any(r.outcome == "SOLVED" for r in group) else None})
    (output / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return rows


def main():
    import argparse
    import sys
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Griductive experiments with fixed inputs and per-case timeouts")
    parser.add_argument("puzzles", nargs="*", type=Path)
    parser.add_argument("--output", type=Path, default=Path("experiments/latest"))
    parser.add_argument("--variants", nargs="+", choices=("baseline","shortcut"), default=["baseline","shortcut"])
    parser.add_argument("--modes", nargs="+", choices=("step","wave"), default=["step","wave"])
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
