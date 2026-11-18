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
