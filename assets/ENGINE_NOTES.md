# Original tichu engine review

Only these changes were approved and applied to the sibling `tichu` project:

1. Reject passing on an empty table and return the lead directly to the trick winner.
2. Clear the Dog from the table and transfer a fresh lead to the partner, skipping a finished partner.
3. Validate Dragon recipients and Mah Jong arguments before removing cards or changing the acting seat.
4. Apply Mah Jong wishes when it appears inside a straight.
5. Transfer the last player's captured points without counting them twice.
6. Exclude empty-table passes from experimental MiniMax move generation.
7. Include full-hand straights by correcting the move-generation loop's upper bound.
8. Use the next integer above a Phoenix’s half-rank rather than rounding away legal responses.
9. Generate bombs independently of ordinary rank thresholds, comparing bomb strength by kind, length and rank.

New regressions are in the relevant test classes in `tichu/tests/test_tichu.py`. Two older passing tests now set up a live trick rather than an empty table. The existing straight tests cover the corrected loop bound. The selected engine/combination suite passes all 221 tests.

## Additional observations — original code not changed

These are handled at the web adapter boundary and remain candidates for a separately approved educational-engine change:

- Phoenix single leads use 2 rather than 1.5 in the original engine, and its response calculation depends on card-stack order rather than the previous combination value.
- Phoenix combinations can be misclassified; a contiguous straight with Phoenix can receive its sentinel value 50. Special cards must not be substituted into pairs or triples, nor may Phoenix make a bomb.
- Original exchange selection is a set of indices. Recipient assignment follows sorted-hand order rather than the order the player selected cards.
- The original synchronous engine asks for a Dragon recipient when it is played. The web app pauses to ask only when Dragon wins the trick.
- Original MiniMax remains experimental beyond the approved pass-generation correction.

The web adapter does not monkey-patch the original module. Its asynchronous lifecycle and stricter combination handling live in `tichu-web/backend/app/`.
