# Engine integration

The web backend delegates all game rules and lifecycle transitions to the sibling
`tichu` engine. `GameSession` owns invitation and host metadata, event revisions,
UI round-score deltas and bot timing. Its phase is derived from engine state.

- Dealing, Grand Tichu and ordered exchange use the engine's explicit states.
- Card sets go to `next_turn`; passing, calls, wishes and Dragon recipients use
  their state-specific methods.
- Legal moves and action availability come from `legal_plays` and
  `available_actions`. The engine resolves Phoenix to the strongest valid
  interpretation, including contextual half-ranks for singles.
- Round scoring is applied once by the engine after all required decisions.
- A combined HTTP card-and-wish submission operates on a copied engine state,
  committing only if both decisions succeed. Rejected requests publish no events.
- Random and greedy strategies remain engine players. Dragon recipients are
  requested from the strategy only when the Dragon wins.
- The backend retains authentication, locking, stale-revision checks, host-only
  round starts, hidden-hand redaction and animation delivery.

There is no backend rule override or monkey-patching. `backend/app/rules.py` has
been removed. Engine rule regressions live in the engine tests; backend tests
exercise HTTP integration, privacy, transaction boundaries and event delivery.
MiniMax remains experimental; the legacy web `minimax` seat uses GreedyPlayer.
