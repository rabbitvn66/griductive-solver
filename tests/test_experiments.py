"""Integration QA và experiment reporting - owner: TV5."""

from src.contracts.models import ExperimentResult
from src.verification.experiments import aggregate_stats, write_experiment_csv


def test_experiment_result_fields():
    result = ExperimentResult(
        puzzle_id="puzzle_3x3",
        size=3,
        primary_vars=9,
        auxiliary_vars=0,
        cnf_clauses=12,
        sat_calls=18,
        decisions=7,
        propagations=22,
        backtracks=2,
        deduction_steps=5,
        runtime_ms=1.25,
        outcome="SOLVED",
    )

    assert result.primary_vars == 9
    assert result.outcome == "SOLVED"


def test_aggregate_stats():
    results = [
        ExperimentResult("p1", 3, 9, 0, 10, 18, 5, 20, 1, 4, 1.0, "SOLVED"),
        ExperimentResult("p2", 4, 16, 0, 14, 32, 9, 30, 3, 7, 2.0, "FAILED"),
    ]

    summary = aggregate_stats(results)

    assert summary["puzzles"] == 2
    assert summary["total_sat_calls"] == 50
    assert summary["total_runtime_ms"] == 3.0


def test_write_experiment_csv(tmp_path):
    result = ExperimentResult("p1", 3, 9, 0, 10, 18, 5, 20, 1, 4, 1.0, "SOLVED")
    path = tmp_path / "experiments" / "results.csv"

    write_experiment_csv([result], path)

    content = path.read_text(encoding="utf-8")
    assert "puzzle_id,size,primary_vars" in content
    assert "p1,3,9" in content



def _slow_worker(path, variant, mode, repeat, connection):
    import time
    from dataclasses import asdict
    row = ExperimentResult("partial",3,9,0,4,2,1,2,0,1,1.0,"RUNNING",
                           variant=variant,mode=mode,repeat=repeat,agent_sat_calls=2)
    connection.send((asdict(row), None, False))
    time.sleep(10)


def _crash_worker(path, variant, mode, repeat, connection):
    connection.close()


def test_runner_timeout_preserves_progress_and_terminates_worker():
    from src.verification.experiments import run_case
    row = run_case("unused.json", worker=_slow_worker, timeout_seconds=3)
    assert row.outcome == "TIMEOUT"
    assert row.sat_calls == 2 and row.deduction_steps == 1
    assert row.runtime_ms >= 3000


def test_runner_reports_worker_exit_and_missing_input(tmp_path):
    from src.verification.experiments import run_case
    assert run_case("unused.json", worker=_crash_worker).outcome == "ERROR"
    missing = run_case(tmp_path / "missing.json")
    assert missing.outcome == "ERROR" and "SchemaValidationError" in missing.error


def test_real_runner_totals_match_team_controller_and_write_trace(tmp_path):
    import json
    from pathlib import Path
    from src.main import make_controller, load_default_solver
    from src.logic.kb_builder import CNFEncoder
    from src.verification.experiments import run_case
    path = Path(__file__).parent / "fixtures/demo_3x3.json"
    reference = make_controller(str(path), "wave", load_default_solver).run()
    trace_path = tmp_path / "trace.json"
    row = run_case(path, mode="wave", trace_path=trace_path)
    assert row.outcome == "SOLVED"
    assert row.agent_sat_calls == reference.metrics.agent.sat_calls
    assert row.verifier_sat_calls == reference.metrics.verifier.sat_calls
    assert row.sat_calls == row.agent_sat_calls + row.verifier_sat_calls
    assert row.decisions == reference.metrics.agent.decisions + reference.metrics.verifier.decisions
    assert row.propagations == reference.metrics.agent.propagations + reference.metrics.verifier.propagations
    assert row.backtracks == reference.metrics.agent.backtracks + reference.metrics.verifier.backtracks
    assert row.reveal_waves == reference.metrics.waves
    assert row.deduction_steps == reference.metrics.steps
    assert row.cnf_clauses >= len(CNFEncoder(3).build_kb(reference.final_state).clauses)
    detail = json.loads(trace_path.read_text(encoding="utf-8"))
    assert detail["trace"]["status"] == "SOLVED"
    assert detail["result"]["sat_calls"] == row.sat_calls


def test_suite_keeps_same_inputs_and_all_failure_outcomes(tmp_path, monkeypatch):
    import json
    import src.verification.experiments as experiments
    paths = [tmp_path / "a.json", tmp_path / "b.json"]
    for path in paths:
        path.write_text("{}")
    calls = []
    def fake_case(path, **kwargs):
        calls.append((path.name,kwargs["variant"],kwargs["mode"]))
        return ExperimentResult(path.stem,3,9,0,1,0,0,0,0,0,1.0,
                                "STUCK" if path.stem=="a" else "INVALID",
                                variant=kwargs["variant"],mode=kwargs["mode"])
    monkeypatch.setattr(experiments,"run_case",fake_case)
    rows = experiments.run_suite(paths,tmp_path/"results")
    assert len(rows) == 8
    for variant in ("baseline","shortcut"):
        for mode in ("step","wave"):
            assert [p for p,v,m in calls if (v,m)==(variant,mode)] == ["a.json","b.json"]
    run_dir, = (tmp_path / "results").glob("run-*")
    assert len((run_dir / "results.csv").read_text().splitlines()) == 9
    manifest = json.loads((run_dir / "manifest.json").read_text())
    assert len(manifest["puzzles"])==2 and all(p["sha256"] for p in manifest["puzzles"])


def test_suite_isolates_traces_when_rerun_with_fewer_cases(tmp_path):
    import csv
    from pathlib import Path

    from src.verification.experiments import run_suite

    puzzle = Path(__file__).parent / "fixtures" / "demo_3x3.json"
    output = tmp_path / "results"
    settings = {"variants": ("baseline",), "modes": ("step",)}
    run_suite([puzzle], output, repeats=2, **settings)
    first_run, = output.glob("run-*")
    run_suite([puzzle], output, repeats=1, **settings)
    second_run, = set(output.glob("run-*")) - {first_run}

    for run_dir, expected in ((first_run, 2), (second_run, 1)):
        with (run_dir / "results.csv").open(encoding="utf-8", newline="") as handle:
            assert len(list(csv.DictReader(handle))) == expected
        assert len(list((run_dir / "traces").glob("*.json"))) == expected


def test_nonunique_puzzle_is_retained_as_invalid():
    from pathlib import Path
    from src.verification.experiments import run_case
    path = Path(__file__).resolve().parent/"fixtures/puzzle_08_notunique.json"
    row = run_case(path)
    assert row.outcome == "INVALID" and row.size == 3
    assert row.sat_calls == 0 and row.error
