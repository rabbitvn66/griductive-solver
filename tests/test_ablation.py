"""Independent semantic projection checks for experimental encodings."""
from itertools import product
import pytest
from src.contracts.models import Clue, PublicState
from src.logic.kb_builder import CNFEncoder
from src.sat.dpll import DPLLSolver
from src.verification.ablation import AuxiliaryCompareEncoder, FrequencyDPLL
from src.verification.semantics import SemanticEvaluator


@pytest.mark.parametrize('op', ['EQ', 'LT', 'LE', 'GT', 'GE'])
@pytest.mark.parametrize('right', [
    {'type':'ROW','index':2}, {'type':'COLUMN','index':'A'},
    {'type':'ROW','index':1}, {'type':'EXPLICIT','cells':['A1']},
])
def test_auxiliary_comparison_semantic_projection(op, right):
    clue = Clue('c', 'COUNT_COMPARE', dict(operator=op, left_region={'type':'ROW','index':1}, right_region=right))
    state = PublicState('test', 2, (), (clue,), {}, 0)
    formulas = [encoder(2).build_kb(state) for encoder in (CNFEncoder, AuxiliaryCompareEncoder)]
    for values in product((False, True), repeat=4):
        assignment = dict(zip(formulas[0].primary_var_map, values))
        expected = SemanticEvaluator().evaluate(clue, assignment, 2)
        assumptions = [v if assignment[c] else -v for c,v in formulas[0].primary_var_map.items()]
        for formula in formulas:
            for solver in (DPLLSolver(), FrequencyDPLL()):
                result = solver.solve(formula, assumptions)
                assert (result.status == 'SAT') == expected
                if result.status == 'SAT':
                    assert all(any(result.assignment[abs(lit)] == (lit>0) for lit in clause) for clause in formula.clauses)


def test_auxiliary_allocations_do_not_collide_between_clues():
    clues=tuple(Clue(str(i), 'COUNT_COMPARE', dict(operator='EQ', left_region={'type':'ROW','index':1},right_region={'type':'ROW','index':2})) for i in range(2))
    encoder=AuxiliaryCompareEncoder(2)
    state=PublicState('test',2,(),clues,{},0)
    formula=encoder.build_kb(state)
    assert encoder.build_kb(state)==formula
    assert formula.num_aux_vars>0
    assert formula.num_vars==max(abs(lit) for clause in formula.clauses for lit in clause)


def test_frequency_branching_against_bruteforce_with_partial_assumptions():
    import random
    from src.contracts.models import CNFFormula
    rng=random.Random(271126)
    for _ in range(120):
        clauses=[[rng.choice([-1,1])*rng.randint(1,5) for _ in range(rng.randint(0,4))]
                 for _ in range(rng.randint(0,12))]
        assumptions=rng.choice([[],[1],[-2],[1,-1]])
        formula=CNFFormula(clauses,{},5,0,5)
        expected=any(all(any(values[abs(lit)-1] == (lit>0) for lit in clause) for clause in clauses)
                     and all(values[abs(lit)-1] == (lit>0) for lit in assumptions)
                     for values in product((False,True),repeat=5))
        result=FrequencyDPLL().solve(formula,assumptions)
        assert (result.status=='SAT')==expected
        if expected:
            assert all(any(result.assignment[abs(lit)] == (lit>0) for lit in clause) for clause in clauses)
