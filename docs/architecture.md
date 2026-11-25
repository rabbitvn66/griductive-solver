# Architecture

GUI -> Controller -> (Game Engine | Logic Agent) -> CNF Encoder -> DPLL

`make_session` injects a full-clue uniqueness callback into `GameEngine.load`.
Loading validates schema, clue truth and exactly one solution before replacing
the current game. A third solver handles this validation; agent and verdict
verifier retain independent solvers and gameplay counters. The agent still sees
only `PublicState`. Experiments inject the same checker into their measured
engine with an unmeasured solver. A unique puzzle can still be sequentially
unsolvable; `--check` checks that separate property.
