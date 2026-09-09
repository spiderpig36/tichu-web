"""Web-specific rule corrections built on the educational tichu data model."""

from collections import Counter
from functools import lru_cache
from itertools import combinations

from tichu.card import Card, DOG, DRAGON, MAH_JONG, PHOENIX
from tichu.combination import Combination, CombinationType as Kind

BOMBS = (Kind.BOMB, Kind.STRAIGHT_BOMB)


def classify(cards: tuple[Card, ...], previous: Combination | None = None) -> list[Combination]:
    """Resolve all legal interpretations, including Phoenix substitutions.

    Parameters:
        cards: Distinct selected cards.
        previous: Combination currently on the table.
    Returns:
        Legal combination interpretations in ascending strength.
    """
    if not cards:
        return []
    if len(cards) == 1:
        value = cards[0].value
        if cards[0] == PHOENIX:
            if previous and (previous.combination_type != Kind.SINGLE or previous.value >= 100):
                return []
            value = previous.value + 0.5 if previous else 1.5
        return [Combination(Kind.SINGLE, value)]
    if DOG in cards or DRAGON in cards:
        return []
    phoenix = PHOENIX in cards
    natural = [card.value for card in cards if card != PHOENIX]
    results = set()
    for replacement in range(2, 15) if phoenix else [None]:
        ranks = sorted(natural + ([replacement] if replacement else []))
        counts = Counter(ranks)
        distinct = sorted(counts)
        n = len(ranks)
        candidate = None
        if min(ranks) >= 2 and len(counts) == 1 and n in (2, 3, 4):
            kind = {2: Kind.PAIR, 3: Kind.TRIPLE, 4: Kind.BOMB}[n]
            if n != 4 or not phoenix:
                candidate = Combination(kind, ranks[0])
        elif n == 5 and sorted(counts.values()) == [2, 3] and min(ranks) >= 2:
            candidate = Combination(Kind.FULL_HOUSE, next(rank for rank, count in counts.items() if count == 3))
        elif n >= 4 and n % 2 == 0 and min(ranks) >= 2 and all(count == 2 for count in counts.values()) and distinct[-1] - distinct[0] == len(distinct) - 1:
            candidate = Combination(Kind.STAIR, ranks[-1], n // 2)
        elif n >= 5 and len(counts) == n and ranks[-1] - ranks[0] == n - 1:
            same_suit = not phoenix and len({card.color for card in cards}) == 1
            candidate = Combination(Kind.STRAIGHT_BOMB if same_suit else Kind.STRAIGHT, ranks[-1], n)
        if candidate:
            results.add(candidate)
    return sorted(results, key=lambda item: (item.combination_type.value, item.length, item.value))


@lru_cache(maxsize=256)
def hand_combinations(hand: tuple[Card, ...]) -> tuple:
    """Cache complete combinations without relying on incomplete engine move enumeration.

    Parameters:
        hand: Canonically sorted hand.
    Returns:
        Tuples of indices and their possible interpretations.
    """
    result = []
    for size in range(1, len(hand) + 1):
        for indices in combinations(range(len(hand)), size):
            cards = tuple(hand[index] for index in indices)
            options = classify(cards)
            if options:
                result.append((indices, tuple(options)))
    return tuple(result)


def legal_plays(hand: list[Card], previous: Combination | None, wish: int | None, is_turn: bool) -> list[tuple]:
    """Filter complete combinations by table strength, turn and compulsory wish.

    Parameters:
        hand: Sorted hand.
        previous: Current combination.
        wish: Outstanding rank wish.
        is_turn: Whether this player owns the ordinary turn.
    Returns:
        Legal index tuples and combination interpretations.
    """
    result = []
    for indices, options in hand_combinations(tuple(hand)):
        if len(indices) == 1 and hand[indices[0]] == PHOENIX:
            options = classify((PHOENIX,), previous)
        for combo in options:
            bomb = combo.combination_type in BOMBS
            if not is_turn and not bomb:
                continue
            if len(indices) == 1 and hand[indices[0]] == DOG and previous:
                continue
            if previous is None or combo.can_be_played_on(previous):
                result.append((indices, combo))
    if wish and is_turn and any(any(hand[i].value == wish for i in indices) for indices, _ in result):
        result = [(indices, combo) for indices, combo in result if any(hand[i].value == wish for i in indices)]
    return result
