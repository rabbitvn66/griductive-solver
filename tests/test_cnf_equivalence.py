"""Exhaustive semantic/CNF projection checks, including auxiliary variables."""
from itertools import product
import pytest
from src.contracts.models import Clue, PublicState
from src.logic.kb_builder import CNFEncoder
from src.contracts.models import CharacterPublic

def cell_ids(size):
    return [f"{chr(65+c)}{r}" for r in range(1,size+1) for c in range(size)]
from src.sat.dpll import DPLLSolver
from src.verification.semantics import SemanticEvaluator

R = {"type":"ROW", "index":1}
EXAMPLES = [
    Clue("f", "FACT", {"cell":"A1", "status":s}) for s in ("CRIMINAL", "INNOCENT")
] + [Clue("b", kind, {"cells":["A1","B2"]}) for kind in ("SAME","DIFFERENT")] + [
    Clue("k", kind, {"k":k, "region":region})
    for kind in ("EXACTLY","AT_LEAST","AT_MOST")
    for region, length in [(R, 2), ({"type":"COLUMN", "index":"B"},2), ({"type":"NEIGHBORS", "cell":"A1"},3), ({"type":"EXPLICIT", "cells":["A1"]},1)]
    for k in range(length+1)
] + [Clue("p", "PARITY", {"parity":p, "region":R}) for p in ("ODD","EVEN")] + [
    Clue("c", "COUNT_COMPARE", {"operator":op,"left_region":left,"right_region":right})
    for op in ("EQ","LT","LE","GT","GE")
    for left,right in [(R,{"type":"ROW","index":2}), (R,{"type":"COLUMN","index":"A"}), (R,R), (R,{"type":"EXPLICIT","cells":["A1"]})]
]


@pytest.mark.parametrize("clue", EXAMPLES)
def test_semantics_iff_exists_auxiliary_assignment(clue):
    encoder = CNFEncoder(2)
    state = PublicState("equiv", 2, (), (clue,), {}, 0)
    formula = encoder.build_kb(state)
    assert encoder.build_kb(state) == formula
    for values in product((False,True), repeat=4):
        assignment = dict(zip(cell_ids(2),values))
        assumptions = [formula.primary_var_map[c] * (1 if bit else -1) for c,bit in assignment.items()]
        result = DPLLSolver().solve(formula, assumptions)
        assert (result.status == "SAT") == SemanticEvaluator().evaluate(clue, assignment, 2)


def test_initial_statuses_are_units_without_hidden_clues():
    state = PublicState("initial", 2, (CharacterPublic("B1", "Ben", "Teacher", "INNOCENT", True, None),), (), {}, 0)
    formula = CNFEncoder(2).build_kb(state)
    assert formula.clauses == [[-2]]
    assert formula.primary_var_map == {"A1":1,"B1":2,"A2":3,"B2":4}
