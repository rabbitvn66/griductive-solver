"""Run and measure one experiment case in a separate process."""

import json
import math
import multiprocessing as mp
from dataclasses import asdict
from pathlib import Path
from time import perf_counter

from src.contracts.models import ExperimentResult

VARIANTS = ("baseline", "shortcut")
MODES = ("step", "wave")


def _initial_result(path, variant, mode, repeat):
    return ExperimentResult(
        puzzle_id=Path(path).stem,
        size=0,
        primary_vars=0,
        auxiliary_vars=0,
        cnf_clauses=0,
        sat_calls=0,
        decisions=0,
        propagations=0,
        backtracks=0,
        deduction_steps=0,
        runtime_ms=0.0,
        outcome="RUNNING",
        variant=variant,
        mode=mode,
        repeat=repeat,
    )


# The worker is top-level so Windows multiprocessing can import it under spawn.
def _run_worker(path, variant, mode, repeat, connection):
    from src.agent.deduction import LogicAgent
    from src.agent.uniqueness import PuzzleValidator
    from src.agent.verifier import EntailmentVerdictVerifier
    from src.contracts.enums import VerdictOutcome
    from src.contracts.errors import PuzzleValidationError
    from src.controller.controller import AutoSolveController
    from src.game.engine import GameEngine
    from src.logic.kb_builder import CNFEncoder
    from src.sat.dpll import DPLLSolver

    row = _initial_result(path, variant, mode, repeat)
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
        def _load_parsed_puzzle(self, puzzle):
            row.puzzle_id, row.size = puzzle["puzzle_id"], puzzle["size"]
            publish()
            return super()._load_parsed_puzzle(puzzle)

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
        shortcut = variant == "shortcut"
        verifier = EntailmentVerdictVerifier(MeasuredEncoder, MeasuredSolver("verifier"), shortcut)
        validator = PuzzleValidator(CNFEncoder, DPLLSolver())
        engine = MeasuredEngine(verifier, check_uniqueness=validator.check_uniqueness)
        agent = LogicAgent(MeasuredEncoder, MeasuredSolver("agent"), shortcut)
        initial = engine.load(path)  # schema, truth and uniqueness, before gameplay
        MeasuredEncoder(initial.size).build_kb(initial)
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
    except PuzzleValidationError as exc:
        row.outcome, row.error = "INVALID", f"{type(exc).__name__}: {exc}"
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
    if variant not in VARIANTS or mode not in MODES:
        raise ValueError("Unknown variant or mode")
    if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be finite and positive")
    if type(repeat) is not int or repeat < 1:
        raise ValueError("repeat must be a positive integer")
    ctx = mp.get_context("spawn")
    reader, writer = ctx.Pipe(duplex=False)
    process = ctx.Process(target=worker or _run_worker,
                          args=(str(puzzle_path), variant, mode, repeat, writer))
    row = _initial_result(puzzle_path, variant, mode, repeat)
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
        target = Path(trace_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps({"result": asdict(row), "trace": trace},
                                     indent=2, ensure_ascii=False), encoding="utf-8")
    return row
