from .semantics import SemanticEvaluator
from src.contracts.models import ExperimentResult

__all__ = [
    "SemanticEvaluator",
    "ExperimentResult",
    "aggregate_stats",
    "write_experiment_csv",
]


def __getattr__(name):
    if name in {"aggregate_stats", "write_experiment_csv"}:
        from . import experiments
        return getattr(experiments, name)
    raise AttributeError(name)
