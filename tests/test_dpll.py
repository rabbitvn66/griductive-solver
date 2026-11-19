"""Tests - owner: TV3"""
import itertools
import random

import pytest

from src.contracts.enums import SATStatus
from src.contracts.models import CNFFormula
from src.sat.dpll import DPLLSolver


def cnf(clauses, n):
    return CNFFormula(clauses, {}, n, 0, n)


def satisfies(clauses, a):
    return all(any(a[abs(l)] == (l > 0) for l in c) for c in clauses)


def brute_sat(clauses, n):
    return any(
        satisfies(clauses, dict(zip(range(1, n + 1), bits)))
        for bits in itertools.product([False, True], repeat=n)
    )


def test_empty_cnf_is_sat_with_full_assignment():
    r = DPLLSolver().solve(cnf([], 3))
    assert r.status == SATStatus.SAT and set(r.assignment) == {1, 2, 3}


def test_empty_clause_is_unsat():
    r = DPLLSolver().solve(cnf([[1], []], 1))
    assert r.status == SATStatus.UNSAT and r.assignment is None


def test_sat_assignment_is_full_and_valid():
    clauses = [[1, 2], [-1, 3], [-2, -3], [4, -1]]
    r = DPLLSolver().solve(cnf(clauses, 5))
    assert r.status == SATStatus.SAT
    assert set(r.assignment) == {1, 2, 3, 4, 5} and satisfies(clauses, r.assignment)


def test_unsat():
    clauses = [[1, 2], [1, -2], [-1, 2], [-1, -2]]
    assert DPLLSolver().solve(cnf(clauses, 2)).status == SATStatus.UNSAT


def test_assumptions_are_per_call_and_do_not_mutate_formula():
    f = cnf([[1, 2]], 2)
    s = DPLLSolver()
    assert s.solve(f, [-1, -2]).status == SATStatus.UNSAT
    r = s.solve(f, [-1])
    assert r.status == SATStatus.SAT and r.assignment[1] is False and r.assignment[2] is True
    assert f.clauses == [[1, 2]]
    assert s.solve(f).status == SATStatus.SAT


def test_conflicting_and_invalid_assumptions():
    s = DPLLSolver()
    assert s.solve(cnf([], 2), [1, -1]).status == SATStatus.UNSAT
    for bad in ([0], [3]):
        with pytest.raises(ValueError):
            s.solve(cnf([], 2), bad)


def test_stats_per_call_and_deterministic():
    f = cnf([[1, 2], [-1, 3], [-2, -3]], 3)
    s = DPLLSolver()
    a, b = s.solve(f), s.solve(f)
    assert a.assignment == b.assignment
    assert (a.stats.decisions, a.stats.propagations, a.stats.backtracks) == (
        b.stats.decisions, b.stats.propagations, b.stats.backtracks)
    assert a.stats is not b.stats and a.stats.runtime_ms >= 0


def test_random_3cnf_matches_brute_force():
    rng = random.Random(0)
    for _ in range(200):
        n = rng.randint(3, 8)
        clauses = [[rng.choice([-1, 1]) * rng.randint(1, n) for _ in range(3)]
                   for _ in range(rng.randint(1, 5 * n))]
        r = DPLLSolver().solve(cnf(clauses, n))
        assert (r.status == SATStatus.SAT) == brute_sat(clauses, n)
        if r.assignment:
            assert satisfies(clauses, r.assignment)
