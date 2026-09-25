"""Exercise persistence, restart recovery and concurrent session writes."""

import os
import uuid
from unittest.mock import patch

import fakeredis
import pytest
from fastapi import HTTPException
from redis import Redis
from redis.exceptions import ConnectionError
from fastapi.testclient import TestClient

from app.game_manager import GameManager
from app.models import CreateGameRequest, JoinGameRequest, PlayActionRequest
from app.session_codec import dumps, loads
from app.storage import MemoryStore, RedisStore, configured_store
from app.main import app, get_game_manager
from tichu.states.tichu_state import PlayState
from tichu.card import DRAGON, PHOENIX
from tichu.combination import Combination


@pytest.fixture(params=["fake", "real"])
def store(request):
    """Provide isolated Redis storage and remove only its test keys afterward.

    Parameters:
        request: Pytest storage variant.
    Yields:
        RedisStore backed by a fake or an explicitly configured server.
    """
    if request.param == "real":
        url = os.getenv("TICHU_TEST_REDIS_URL")
        if not url:
            pytest.skip("TICHU_TEST_REDIS_URL is not configured")
        client = Redis.from_url(url)
    else:
        client = fakeredis.FakeRedis()
    repository = RedisStore(client, "tichu-test:" + uuid.uuid4().hex + ":")
    yield repository
    keys = list(client.scan_iter(repository.prefix + "*"))
    if keys:
        client.delete(*keys)
    client.close()


def test_restart_and_full_round(store):
    """Continue a complete round through fresh managers after every decision.

    Parameters:
        store: Isolated persistent repository.
    """
    manager = GameManager("http://test", store)
    session, _ = manager.create_game(
        CreateGameRequest(player_kinds=["human"] * 4, seed=7)
    )
    for seat in range(1, 4):
        manager = GameManager("http://test", store)
        _, joined = manager.join_game(
            JoinGameRequest(activation_code=session.activation_code)
        )
        assert joined == seat
    manager.start_game(session.game_id, 0)
    for seat in range(4):
        GameManager("http://test", store).submit_play(
            session.game_id, seat, PlayActionRequest(action="decline_grand")
        )
    for seat in range(4):
        GameManager("http://test", store).submit_push(session.game_id, seat, [2, 0, 1])
    for _ in range(500):
        with store.transaction(session.game_id) as restored:
            if restored.phase in ("round_end", "ended"):
                break
            game = restored.game
            state = game.state
            seat = (
                state.decision_player_idx
                if restored.phase in ("wish", "dragon")
                else state.current_player_idx
            )
            if restored.phase == "wish":
                action = PlayActionRequest(action="wish", argument=None)
            elif restored.phase == "dragon":
                action = PlayActionRequest(action="dragon", argument=(seat + 1) % 4)
            else:
                plays = game.legal_plays(seat)
                if plays:
                    hand = state.player_states[seat].get_sorted_hand()
                    action = PlayActionRequest(
                        action="play", card_indices=[hand.index(c) for c in plays[0]]
                    )
                else:
                    action = PlayActionRequest(action="pass")
        GameManager("http://test", store).submit_play(session.game_id, seat, action)
    else:
        pytest.fail("Round did not finish")
    state = GameManager("http://test", store).get_state(session.game_id, 0)
    assert state.phase in ("round_end", "ended")
    assert state.events
    assert len(state.players[0].hand) == state.players[0].hand_count
    assert all(not p.hand for p in state.players[1:])


def test_conflict_and_rollback(store):
    """Reject lost updates and leave failed mutations uncommitted.

    Parameters:
        store: Isolated persistent repository.
    """
    session, _ = GameManager("http://test", store).create_game(
        CreateGameRequest(player_kinds=["human"] * 4)
    )
    with pytest.raises(HTTPException) as error:
        with store.transaction(session.game_id) as first:
            with RedisStore(store.client, store.prefix).transaction(
                session.game_id
            ) as second:
                second.claimed_human_seats.add(1)
                second.revision += 1
            first.claimed_human_seats.add(2)
    assert error.value.status_code == 409
    with pytest.raises(ValueError):
        with store.transaction(session.game_id) as failed:
            failed.claimed_human_seats.add(3)
            raise ValueError("abort")
    with store.transaction(session.game_id) as restored:
        assert restored.claimed_human_seats == {0, 1}


@pytest.mark.parametrize("phase", list(PlayState))
def test_codec_preserves_decisions_and_shuffle(phase):
    """Preserve all phases, contextual combinations, pending cards and RNG state.

    Parameters:
        phase: Engine decision state to round-trip.
    """
    session, _ = GameManager("http://test").create_game(
        CreateGameRequest(player_kinds=["human", "greedy", "random", "human"], seed=42)
    )
    session.game.start_new_round()
    state = session.game.state
    state.play_state = phase
    state.decision_player_idx = 2
    state.exchanges = {1: [DRAGON, PHOENIX]}
    state.current_combination = Combination.from_cards([PHOENIX])
    state.play_log = [(2, ({PHOENIX}, None))]
    restored = loads(dumps(session))
    assert dumps(restored) == dumps(session)
    assert restored.game.random.random() == session.game.random.random()
    assert restored.game.state.current_combination == state.current_combination
    assert restored.game.state.exchanges == state.exchanges
    assert restored.game.state.play_log == state.play_log
    assert restored.game.players[1].player_idx == 1


def test_configuration_and_readiness():
    """Default to memory, reject invalid modes, and expose unavailable Redis as 503."""
    with patch.dict(os.environ, {}, clear=True):
        assert isinstance(configured_store(), MemoryStore)
    with patch.dict(os.environ, {"TICHU_STORAGE": "invalid"}):
        with pytest.raises(ValueError):
            configured_store()
    store = RedisStore(fakeredis.FakeRedis())
    manager = GameManager("http://test", store)

    def dependency():
        """Return the isolated test manager.

        Returns:
            Manager with simulated Redis.
        """
        return manager

    app.dependency_overrides[get_game_manager] = dependency
    try:
        with (
            TestClient(app) as client,
            patch.object(
                store.client, "ping", side_effect=ConnectionError("private URL")
            ),
        ):
            assert client.get("/health").status_code == 200
            response = client.get("/ready")
            assert response.status_code == 503
            assert "private URL" not in response.text
    finally:
        app.dependency_overrides.clear()
