from src.contracts.enums import VerdictOutcome
from src.contracts.errors import InconsistentKBError, PuzzleValidationError


def validate_clue_truth(puzzle: dict, evaluator) -> None:
    """Check that every clue is true under the stored solution."""
    # The evaluator expects True for CRIMINAL and False for INNOCENT.
    assignment = {
        character["cell_id"]: character["status"] == "CRIMINAL"
        for character in puzzle["characters"]
    }

    # Iterate over Clue objects, not their IDs, including initially hidden clues.
    for clue in puzzle["clues_by_id"].values():
        if clue.type == "FLAVOR":
            continue  # Narrative text has no logical truth value.
        if not evaluator.evaluate(clue, assignment, puzzle["size"]):
            raise PuzzleValidationError(
                f"Clue {clue.clue_id} is false under the stored solution"
            )


def validate_unique_solution(puzzle: dict, check_uniqueness) -> None:
    """Require exactly one solution for the complete clue set."""
    # Do not pass the stored solution: the clues must determine it on their own.
    full_clues = list(puzzle["clues_by_id"].values())

    if not check_uniqueness(full_clues, puzzle["size"]):
        raise PuzzleValidationError(
            f"Puzzle {puzzle['puzzle_id']} does not have exactly one solution"
        )


def validate_sequential_solvable(engine, next_forced_verdict) -> None:
    """Check whether the puzzle can be solved without guessing."""
    while not engine.is_solved():
        # Refresh the public state after each accepted verdict so the agent
        # can use newly revealed clues without seeing hidden ones.
        state = engine.get_public_state()

        try:
            forced = next_forced_verdict(state)
        except InconsistentKBError as error:
            # No assignment satisfies the current public knowledge base.
            raise PuzzleValidationError(
                f"Puzzle {state.puzzle_id} has an inconsistent public state"
            ) from error

        # The board is not solved, but no remaining verdict can be proved.
        if forced is None:
            raise PuzzleValidationError(
                f"Puzzle {state.puzzle_id} is stuck: no forced verdict"
            )

        cell_id, status = forced
        result = engine.submit_verdict(cell_id, status)

        # Continue only if the engine accepts the verdict and reveals the card.
        if result.outcome != VerdictOutcome.ACCEPTED:
            raise PuzzleValidationError(
                f"Engine rejected the forced verdict for {cell_id}: "
                f"{result.outcome}"
            )


def validate_puzzle(puzzle: dict, evaluator, agent, test_engine) -> None:
    """Run all three checks and stop at the first failure."""
    validate_clue_truth(puzzle, evaluator)
    validate_unique_solution(puzzle, agent.check_uniqueness)

    # Use a separate engine at this puzzle's initial state because the check
    # reveals cards and changes the engine's state.
    validate_sequential_solvable(test_engine, agent.next_forced_verdict)
