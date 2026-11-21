"""Tests - owner: TV4. Dùng BruteForceSolver + FakeEncoder, không phụ thuộc DPLL thật."""
import ast
import copy
import pathlib
from dataclasses import replace

import pytest

from src.agent.deduction import LogicAgent
from src.agent.entailment import EntailmentChecker
from src.contracts.enums import SATStatus, Status
from src.contracts.errors import InconsistentKBError, SchemaValidationError
from src.contracts.models import (
    CNFFormula, CharacterPublic, Clue, PublicState, SATResult, SolverStats,
)
from tests.fakes import (
    INITIAL_FORCED_B, ORDER_A, ORDER_B, PUZZLE_A, PUZZLE_B,
    BruteForceSolver, FakeEncoder, make_public_state, states_along,
)


def checker(solver=None, shortcut=True):
    return EntailmentChecker(FakeEncoder, solver or BruteForceSolver(), shortcut)


# ------------------------------------------------ ví dụ trong đề: (A∨B)∧(¬A∨B)
class ExampleEncoder:
    """Encoder giả trả đúng KB (A∨B)∧(¬A∨B) với A=A1 (biến 1), B=B1 (biến 2)."""

    def __init__(self, size):
        self.size = size

    def get_variable(self, cell_id):
        return {"A1": 1, "B1": 2}[cell_id]

    def build_kb(self, state):
        return CNFFormula([[1, 2], [-1, 2]], {"A1": 1, "B1": 2}, 2, 0, 2)


def example_state():
    chars = tuple(
        CharacterPublic(c, f"P{c}", "Tester", Status.UNKNOWN, False, None)
        for c in ("A1", "B1")
    )
    return PublicState("example", 2, chars, (), {}, 0)


@pytest.mark.parametrize("shortcut", [True, False])
def test_example_from_assignment_b_criminal_a_unknown(shortcut):
    c = EntailmentChecker(ExampleEncoder, BruteForceSolver(), shortcut)
    state = example_state()
    assert c.classify_cell(state, "B1")[0] == Status.CRIMINAL
    assert c.classify_cell(state, "A1")[0] == Status.UNKNOWN


def test_example_traces_with_and_without_shortcut():
    state = example_state()
    on = EntailmentChecker(ExampleEncoder, BruteForceSolver(), True)
    off = EntailmentChecker(ExampleEncoder, BruteForceSolver(), False)
    # Model ban đầu: A=False, B=True.
    assert [t.assumptions for t in on.classify_cell(state, "B1")[1]] == [[], [-2]]
    assert [t.assumptions for t in on.classify_cell(state, "A1")[1]] == [[], [1]]
    assert [t.assumptions for t in off.classify_cell(state, "A1")[1]] == [[], [-1], [1]]


# ------------------------------------------------ KB mâu thuẫn
def inconsistent_state():
    state = make_public_state(PUZZLE_A)      # A1 lật sẵn là CRIMINAL
    bad = Clue("BAD", "FACT", {"cell": "A1", "status": "INNOCENT"})
    return replace(state, revealed_clues=state.revealed_clues + (bad,))


def test_inconsistent_kb_raises_in_check_and_classify():
    state = inconsistent_state()
    with pytest.raises(InconsistentKBError):
        checker().check_consistency(state)
    for cell in ("A1", "B1", "C3"):
        with pytest.raises(InconsistentKBError):
            checker().classify_cell(state, cell)


def test_inconsistent_stops_after_one_sat_call():
    solver = BruteForceSolver()
    with pytest.raises(InconsistentKBError):
        checker(solver).classify_cell(inconsistent_state(), "B1")
    assert solver.call_count == 1


def test_check_consistency_returns_a_model_of_the_kb():
    state = make_public_state(PUZZLE_A)
    model = checker().check_consistency(state)
    kb = FakeEncoder(3).build_kb(state)
    assert sorted(model) == list(range(1, 10))
    assert all(any(model[abs(l)] == (l > 0) for l in c) for c in kb.clauses)


def test_solver_returning_sat_without_assignment_is_a_programming_error():
    class Broken:
        def solve(self, formula, assumptions=None):
            return SATResult(SATStatus.SAT, None, SolverStats())

    with pytest.raises(RuntimeError):
        checker(Broken()).check_consistency(make_public_state(PUZZLE_A))


# ------------------------------------------------ phân loại trên puzzle fake
ALL_STATES = (
    [(PUZZLE_A, s) for s in states_along(PUZZLE_A, ORDER_A)]
    + [(PUZZLE_B, s) for s in states_along(PUZZLE_B, ORDER_B)]
)


def classify_all_cells(c, state):
    return {
        ch.cell_id: c.classify_cell(state, ch.cell_id)
        for ch in state.characters
    }


def test_initial_classification_puzzle_a_only_b1_forced():
    state = make_public_state(PUZZLE_A)
    result = {k: v[0] for k, v in classify_all_cells(checker(), state).items()}
    assert result["A1"] == Status.CRIMINAL            # ô lật sẵn: status công khai
    assert result["B1"] == Status.INNOCENT
    assert all(
        s == Status.UNKNOWN for k, s in result.items() if k not in ("A1", "B1")
    )


def test_initial_classification_puzzle_b():
    state = make_public_state(PUZZLE_B)
    result = {k: v[0] for k, v in classify_all_cells(checker(), state).items()}
    forced = {k: s for k, s in result.items() if s != Status.UNKNOWN
              and k not in PUZZLE_B.initial_revealed}
    assert forced == INITIAL_FORCED_B
    for cell in ("A2", "B2", "C2", "A3"):
        assert result[cell] == Status.UNKNOWN


@pytest.mark.parametrize("puzzle,state", ALL_STATES)
def test_no_guessing_every_decided_cell_matches_hidden_solution(puzzle, state):
    # Hidden solution chỉ dùng để chấm test, Agent không biết.
    for cell, (status, _) in classify_all_cells(checker(), state).items():
        if status != Status.UNKNOWN:
            assert status == puzzle.solution[cell]


@pytest.mark.parametrize("puzzle,state", ALL_STATES)
def test_shortcut_gives_same_classification_with_no_more_sat_calls(puzzle, state):
    on, off = checker(shortcut=True), checker(shortcut=False)
    for cell in (ch.cell_id for ch in state.characters):
        s_on, t_on = on.classify_cell(state, cell)
        s_off, t_off = off.classify_cell(state, cell)
        assert s_on == s_off
        assert len(t_on) <= len(t_off)


def test_shortcut_is_strictly_cheaper_overall():
    def total(shortcut):
        solver = BruteForceSolver()
        c = checker(solver, shortcut)
        for _, state in ALL_STATES:
            classify_all_cells(c, state)
        return solver.call_count

    assert total(True) < total(False)


@pytest.mark.parametrize("shortcut", [True, False])
def test_trace_records_exactly_the_real_sat_calls(shortcut):
    for _, state in ALL_STATES:
        for ch in state.characters:
            solver = BruteForceSolver()
            _, trace = checker(solver, shortcut).classify_cell(state, ch.cell_id)
            assert len(trace) == solver.call_count
            assert [t.assumptions for t in trace] == [list(a) for a in solver.calls]
            assert trace[0].assumptions == [] and trace[0].result == SATStatus.SAT


def test_revealed_cell_costs_only_the_consistency_call():
    state = make_public_state(PUZZLE_B)
    status, trace = checker().classify_cell(state, "C3")
    assert status == Status.INNOCENT
    assert len(trace) == 1


def test_unknown_cell_id_raises_schema_error():
    with pytest.raises(SchemaValidationError):
        checker().classify_cell(make_public_state(PUZZLE_A), "Z9")


# ------------------------------------------------ bất biến
def test_original_cnf_is_never_mutated_and_assumptions_are_units():
    class Recording(BruteForceSolver):
        def solve(self, formula, assumptions=None):
            before = copy.deepcopy(formula.clauses)
            result = super().solve(formula, assumptions)
            assert formula.clauses == before
            return result

    solver = Recording()
    classify_all_cells(checker(solver), make_public_state(PUZZLE_B))
    assert solver.call_count > 0
    for call in solver.calls:
        assert len(call) <= 1                          # [] hoặc một literal


def test_deterministic_same_input_same_output_and_trace():
    state = make_public_state(PUZZLE_B)
    def run():
        out = classify_all_cells(checker(), state)
        return {k: (s, [(t.assumptions, t.result) for t in tr]) for k, (s, tr) in out.items()}
    assert run() == run()


def test_new_encoder_is_created_for_each_kb_build():
    made = []

    def factory(size):
        made.append(size)
        return FakeEncoder(size)

    c = EntailmentChecker(factory, BruteForceSolver())
    state = make_public_state(PUZZLE_A)
    c.check_consistency(state)
    c.classify_cell(state, "B1")
    assert made == [3, 3]


# =============================================================== LogicAgent
def agent(solver=None, shortcut=True):
    return LogicAgent(FakeEncoder, solver or BruteForceSolver(), shortcut)


def stuck_state():
    """A1 lật sẵn nhưng không còn clue nào: không ô nào bị ép."""
    return replace(make_public_state(PUZZLE_A), revealed_clues=())


def solved_state(puzzle, order):
    return states_along(puzzle, order)[-1]


ROW_MAJOR = ["A1", "B1", "C1", "A2", "B2", "C2", "A3", "B3", "C3"]


# ---------------------------------------------------------------- classify_all
@pytest.mark.parametrize("puzzle,state", ALL_STATES)
def test_classify_all_is_row_major_unsolved_only_and_matches_classify_cell(puzzle, state):
    result = agent().classify_all(state)
    expected_cells = [c for c in ROW_MAJOR
                      if not next(ch for ch in state.characters if ch.cell_id == c).revealed]
    assert list(result) == expected_cells
    c = checker()
    for cell, status in result.items():
        assert c.classify_cell(state, cell)[0] == status


def test_order_does_not_depend_on_order_of_state_characters():
    state = make_public_state(PUZZLE_B)
    shuffled = replace(state, characters=tuple(reversed(state.characters)))
    a = agent()
    assert list(a.classify_all(shuffled)) == list(a.classify_all(state))
    assert a.next_forced_verdict(shuffled) == ("B1", Status.INNOCENT)


def test_classify_all_builds_and_checks_kb_only_once():
    solver = BruteForceSolver()
    made = []

    def factory(size):
        made.append(size)
        return FakeEncoder(size)

    LogicAgent(factory, solver).classify_all(make_public_state(PUZZLE_B))
    assert made == [3]
    assert solver.calls.count(()) == 1               # đúng một lần kiểm tra nhất quán
    assert solver.calls[0] == ()                     # và nó đi đầu


def test_classify_all_checks_consistency_first_and_keeps_trace():
    solver = BruteForceSolver()
    a = agent(solver)
    with pytest.raises(InconsistentKBError):
        a.classify_all(inconsistent_state())
    assert solver.call_count == 1
    assert a.total_sat_calls == 1                    # trace không mất khi có lỗi
    assert len(a.take_trace()) == 1


def test_classify_all_on_solved_state_is_empty():
    assert agent().classify_all(solved_state(PUZZLE_A, ORDER_A)) == {}


# ------------------------------------------------------- next_forced_verdict
@pytest.mark.parametrize(
    "puzzle,order", [(PUZZLE_A, ORDER_A), (PUZZLE_B, ORDER_B)], ids=["A", "B"]
)
def test_next_forced_follows_documented_order_then_none(puzzle, order):
    a = agent()
    states = states_along(puzzle, order)
    for state, expected in zip(states, order):
        assert a.next_forced_verdict(state) == expected
    assert a.next_forced_verdict(states[-1]) is None


def test_next_forced_picks_first_row_major_among_several_forced():
    state = make_public_state(PUZZLE_B)              # B1, C1, B3 đều bị ép
    assert agent().next_forced_verdict(state) == ("B1", Status.INNOCENT)


def test_next_forced_stops_early_instead_of_classifying_everything():
    state = make_public_state(PUZZLE_A)              # B1 là ô chưa lật đầu tiên và bị ép
    s_first, s_all = BruteForceSolver(), BruteForceSolver()
    agent(s_first).next_forced_verdict(state)
    agent(s_all).classify_all(state)
    assert s_first.call_count < s_all.call_count


def test_next_forced_is_none_when_stuck_and_never_returns_unknown():
    a = agent()
    assert a.next_forced_verdict(stuck_state()) is None
    assert set(a.classify_all(stuck_state()).values()) == {Status.UNKNOWN}
    for _, state in ALL_STATES:
        forced = a.next_forced_verdict(state)
        assert forced is None or forced[1] in (Status.CRIMINAL, Status.INNOCENT)


def test_next_forced_raises_on_inconsistent_kb():
    with pytest.raises(InconsistentKBError):
        agent().next_forced_verdict(inconsistent_state())


def test_hint_matches_contract_signature_and_next_forced():
    a = agent()
    for _, state in ALL_STATES:
        assert a.hint(state) == a.next_forced_verdict(state)


# ----------------------------------------------------------------------- trace
def test_trace_accumulates_all_real_queries_and_take_trace_clears():
    solver = BruteForceSolver()
    a = agent(solver)
    a.classify_all(make_public_state(PUZZLE_B))
    a.next_forced_verdict(make_public_state(PUZZLE_A))
    assert a.total_sat_calls == solver.call_count
    trace = a.take_trace()
    assert [t.assumptions for t in trace] == [list(c) for c in solver.calls]
    assert all(t.result in (SATStatus.SAT, SATStatus.UNSAT) for t in trace)
    assert a.take_trace() == []
    assert a.total_sat_calls == solver.call_count     # tổng không bị reset


def test_trace_includes_hint_minimisation_queries():
    solver = BruteForceSolver()
    a = agent(solver)
    a.hint_with_clues(states_along(PUZZLE_A, ORDER_A)[3])
    assert len(a.take_trace()) == solver.call_count


# ----------------------------------------------------------- hint_with_clues
def non_final_states():
    out = []
    for puzzle, order in ((PUZZLE_A, ORDER_A), (PUZZLE_B, ORDER_B)):
        out += [(puzzle, s) for s in states_along(puzzle, order)[:-1]]
    return out


@pytest.mark.parametrize("puzzle,state", non_final_states())
def test_hint_clues_are_a_subset_that_alone_forces_the_verdict(puzzle, state):
    cell, verdict, ids = agent().hint_with_clues(state)
    assert (cell, verdict) == agent().next_forced_verdict(state)

    revealed_ids = [c.clue_id for c in state.revealed_clues]
    assert set(ids) <= set(revealed_ids)
    assert ids == [i for i in revealed_ids if i in ids]        # giữ thứ tự lật

    only = replace(state, revealed_clues=tuple(
        c for c in state.revealed_clues if c.clue_id in ids))
    assert checker().classify_cell(only, cell)[0] == verdict


@pytest.mark.parametrize("puzzle,state", non_final_states())
def test_hint_clue_set_is_minimal_no_clue_can_be_dropped(puzzle, state):
    cell, verdict, ids = agent().hint_with_clues(state)
    for dropped in ids:
        rest = replace(state, revealed_clues=tuple(
            c for c in state.revealed_clues if c.clue_id in ids and c.clue_id != dropped))
        assert checker().classify_cell(rest, cell)[0] != verdict


def test_hint_with_clues_known_examples():
    a = agent()
    assert a.hint_with_clues(make_public_state(PUZZLE_A)) == (
        "B1", Status.INNOCENT, ["CL_A1"])
    after_b1 = states_along(PUZZLE_A, ORDER_A)[1]
    assert a.hint_with_clues(after_b1) == ("C1", Status.CRIMINAL, ["CL_B1"])
    assert a.hint_with_clues(make_public_state(PUZZLE_B)) == (
        "B1", Status.INNOCENT, ["CL_A1"])


def test_hint_with_clues_none_when_stuck_or_solved_and_raises_when_inconsistent():
    a = agent()
    assert a.hint_with_clues(stuck_state()) is None
    assert a.hint_with_clues(solved_state(PUZZLE_B, ORDER_B)) is None
    with pytest.raises(InconsistentKBError):
        a.hint_with_clues(inconsistent_state())


def test_hint_with_clues_is_deterministic_and_does_not_change_state():
    state = states_along(PUZZLE_B, ORDER_B)[2]
    snapshot = copy.deepcopy(state)
    assert agent().hint_with_clues(state) == agent().hint_with_clues(state)
    assert state == snapshot


# ------------------------------------------------- no-leakage: quét import bằng ast
AGENT_DIR = pathlib.Path(__file__).resolve().parents[1] / "src" / "agent"


def imported_names(source: str) -> set[str]:
    """Mọi module/tên được import, kể cả import tương đối và `from src import game`."""
    names: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = "." * node.level + (node.module or "")
            names.add(base)
            sep = "" if base.endswith(".") or not base else "."
            names.update(f"{base}{sep}{a.name}" for a in node.names)
    return names


def is_game_import(name: str) -> bool:
    bare = name.lstrip(".")
    return bare == "game" or bare.startswith(("game.", "src.game"))


def uses_full_puzzle(source: str) -> bool:
    return any(
        (isinstance(n, ast.Name) and n.id == "FullPuzzle")
        or (isinstance(n, ast.alias) and n.name.split(".")[-1] == "FullPuzzle")
        or (isinstance(n, ast.Attribute) and n.attr == "FullPuzzle")
        for n in ast.walk(ast.parse(source))
    )


@pytest.mark.parametrize("source", [
    "import src.game",
    "import src.game.engine as e",
    "from src.game.engine import GameEngine",
    "from src import game",
    "from ..game import engine",
    "from .. import game",
])
def test_import_scanner_detects_game_imports(source):
    assert any(is_game_import(n) for n in imported_names(source))


@pytest.mark.parametrize("source", [
    "from src.contracts.models import PublicState",
    "from src.agent.entailment import EntailmentChecker",
    "import ast",
])
def test_import_scanner_has_no_false_positives(source):
    assert not any(is_game_import(n) for n in imported_names(source))


def test_import_scanner_detects_full_puzzle_usage():
    assert uses_full_puzzle("from tests.fakes import FullPuzzle")
    assert uses_full_puzzle("x = FullPuzzle")
    assert not uses_full_puzzle("x = PublicState")


def test_no_file_in_src_agent_imports_game_or_full_puzzle():
    files = sorted(AGENT_DIR.glob("*.py"))
    assert {f.name for f in files} >= {"deduction.py", "entailment.py", "uniqueness.py"}
    for path in files:
        source = path.read_text(encoding="utf-8")
        bad = [n for n in imported_names(source) if is_game_import(n)]
        assert not bad, f"{path.name} import module của Game Engine: {bad}"
        assert not uses_full_puzzle(source), f"{path.name} dùng FullPuzzle"


# ----------------------------------------- metamorphic: dữ liệu ẩn không ảnh hưởng
def opposite(status: Status) -> Status:
    return Status.INNOCENT if status == Status.CRIMINAL else Status.CRIMINAL


def hidden_variants(puzzle, revealed):
    """Biến thể FullPuzzle chỉ khác ở dữ liệu ẩn của các ô CHƯA lật."""
    unrevealed = [c for c in ROW_MAJOR if c not in revealed]
    variants = []
    for cells in [[c] for c in unrevealed] + [unrevealed]:     # đổi đáp án ẩn
        sol = dict(puzzle.solution)
        for c in cells:
            sol[c] = opposite(sol[c])
        variants.append(replace(puzzle, solution=sol))
    clue_of = dict(puzzle.clue_of)                             # đổi clue chưa lật
    for c in unrevealed:
        clue_of[c] = Clue(f"X_{c}", "FACT", {"cell": c, "status": "CRIMINAL"})
    variants.append(replace(puzzle, clue_of=clue_of))
    return variants


def run_agent(state):
    a = agent()
    out = (a.classify_all(state), a.hint_with_clues(state))
    return out, [(t.assumptions, t.result) for t in a.take_trace()]


@pytest.mark.parametrize(
    "puzzle,order", [(PUZZLE_A, ORDER_A), (PUZZLE_B, ORDER_B)], ids=["A", "B"]
)
@pytest.mark.parametrize("step", [0, 1, 3])
def test_hidden_data_of_unrevealed_cells_does_not_change_agent_output(puzzle, order, step):
    revealed = list(puzzle.initial_revealed) + [c for c, _ in order[:step]]
    proved = dict(order[:step])
    base = make_public_state(puzzle, revealed, proved)
    base_run = run_agent(base)
    for variant in hidden_variants(puzzle, revealed):
        assert (variant.solution != puzzle.solution) or (variant.clue_of != puzzle.clue_of)
        state = make_public_state(variant, revealed, proved)
        assert state == base                       # PublicState không lộ khác biệt
        assert run_agent(state) == base_run        # và Agent cho đúng cùng kết quả, cùng trace
