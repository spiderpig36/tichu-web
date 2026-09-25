"""Versioned JSON persistence for the engine's explicitly supported state types."""

import json
from enum import Enum
from random import Random

from tichu.card import Card, Color
from tichu.combination import Combination, CombinationType
from tichu.players.greedy_player import GreedyPlayer
from tichu.players.random_player import RandomPlayer
from tichu.players.player import PlayerType
from tichu.states.player_state import Hand, PlayerState
from tichu.states.tichu_state import PlayState, TichuState
from tichu.tichu import Tichu
from app.models import PlayerKind

TYPES = {
    cls.__name__: cls
    for cls in (
        Card,
        Color,
        Combination,
        CombinationType,
        GreedyPlayer,
        RandomPlayer,
        PlayerType,
        PlayerState,
        PlayState,
        TichuState,
        Tichu,
        PlayerKind,
    )
}


def encode(value):
    """Encode a supported value into JSON data.

    Parameters:
        value: Engine or session field.
    Returns:
        JSON-compatible tagged data.
    Raises:
        TypeError: An unsupported state type needs a schema update.
    """
    if isinstance(value, Enum):
        return {"type": type(value).__name__, "enum": value.value}
    if value is None or type(value) in (str, int, float, bool):
        return value
    if isinstance(value, Hand):
        return {
            "type": "Hand",
            "items": sorted([encode(v) for v in value], key=json.dumps),
            "length": len(value),
        }
    if isinstance(value, Random):
        return {"type": "Random", "state": encode(value.getstate())}
    if type(value) in (list, tuple, set, dict):
        items = (
            [[encode(k), encode(v)] for k, v in value.items()]
            if isinstance(value, dict)
            else [encode(v) for v in value]
        )
        if isinstance(value, set):
            items.sort(key=json.dumps)
        return {"type": type(value).__name__, "items": items}
    if type(value) in TYPES.values():
        return {"type": type(value).__name__, "fields": encode(vars(value))}
    raise TypeError(f"Unsupported saved state: {type(value).__name__}")


def decode(value):
    """Restore tagged data using only the fixed type allowlist.

    Parameters:
        value: Encoded JSON data.
    Returns:
        Restored engine value.
    Raises:
        ValueError: The data names an unsupported type.
    """
    if not isinstance(value, dict):
        return value
    kind = value["type"]
    if kind == "Random":
        result = Random()
        result.setstate(decode(value["state"]))
        return result
    if kind == "Hand":
        return Hand({decode(v) for v in value["items"]}, value["length"])
    containers = {"list": list, "tuple": tuple, "set": set, "dict": dict}
    if kind in containers:
        items = (
            [(decode(k), decode(v)) for k, v in value["items"]]
            if kind == "dict"
            else [decode(v) for v in value["items"]]
        )
        return containers[kind](items)
    cls = TYPES.get(kind)
    if cls is None:
        raise ValueError(f"Unsupported saved state type: {kind}")
    if issubclass(cls, Enum):
        return cls(value["enum"])
    result = cls.__new__(cls)
    result.__dict__.update(decode(value["fields"]))
    return result


def dumps(session):
    """Serialize a complete session, including shuffle state and pending decisions.

    Parameters:
        session: GameSession to persist.
    Returns:
        Versioned JSON string.
    """
    return json.dumps({"version": 1, "session": encode(vars(session))})


def loads(payload):
    """Restore a saved session without importing types named by stored data.

    Parameters:
        payload: Versioned JSON string or bytes.
    Returns:
        Independent GameSession.
    Raises:
        ValueError: The saved schema is unsupported or invalid.
    """
    from app.game_manager import GameSession

    data = json.loads(payload)
    if data["version"] != 1:
        raise ValueError("Unsupported game storage schema version")
    return GameSession(**decode(data["session"]))
