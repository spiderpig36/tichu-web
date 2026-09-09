"""HTTP authorization and complete lobby setup regressions."""

import unittest
from fastapi.testclient import TestClient
from app.main import app, get_game_manager
from app.auth import get_token_service, TokenService
from app.game_manager import GameManager


class HttpTests(unittest.TestCase):
    """Verify player-scoped credentials through the actual FastAPI endpoints."""

    def setUp(self):
        """Install isolated state and a test-only signing key."""
        self.manager = GameManager("http://testserver")
        app.dependency_overrides[get_game_manager] = self.manager_dependency
        app.dependency_overrides[get_token_service] = self.token_dependency
        self.client = TestClient(app)

    def manager_dependency(self):
        """Provide this test's isolated manager.

        Returns:
            Test game manager.
        """
        return self.manager

    def token_dependency(self):
        """Provide a test-only token service.

        Returns:
            Token service for isolated tests.
        """
        return TokenService("only-for-isolated-tests-never-production-0000")

    def tearDown(self):
        """Remove dependency overrides and close the test connection."""
        app.dependency_overrides.clear()
        self.client.close()

    def test_invite_start_and_private_state(self):
        """Four clients join, start, decide and exchange without leaking hands."""
        created = self.client.post(
            "/games", json={"player_kinds": ["human"] * 4}
        ).json()
        game_id = created["game_id"]
        seats = [created]
        for _ in range(3):
            response = self.client.post(
                "/games/join", json={"activation_code": created["activation_code"]}
            )
            self.assertEqual(response.status_code, 200)
            seats.append(response.json())
        headers = [
            {"Authorization": f"Bearer {seat['access_token']}"} for seat in seats
        ]
        self.assertEqual(
            self.client.post(f"/games/{game_id}/start", headers=headers[1]).status_code,
            409,
        )
        self.assertEqual(
            self.client.post(f"/games/{game_id}/start", headers=headers[0]).status_code,
            200,
        )
        for i in range(4):
            response = self.client.get(f"/games/{game_id}/state", headers=headers[i])
            self.assertEqual(response.status_code, 200)
            self.assertEqual(len(response.json()["players"][i]["hand"]), 8)
            self.assertIsNone(response.json()["players"][(i + 1) % 4]["hand"])
            self.assertEqual(
                self.client.post(
                    f"/games/{game_id}/actions/play",
                    headers=headers[i],
                    json={"action": "decline_grand"},
                ).status_code,
                200,
            )
        for i in range(4):
            self.assertEqual(
                self.client.post(
                    f"/games/{game_id}/actions/push",
                    headers=headers[i],
                    json={"card_indices": [2, 0, 1]},
                ).status_code,
                200,
            )
        state = self.client.get(f"/games/{game_id}/state", headers=headers[0]).json()
        self.assertEqual(state["phase"], "play")
        self.assertEqual(self.client.get(f"/games/{game_id}/state").status_code, 401)
        self.assertEqual(
            self.client.get(
                "/games/not-this-game/state", headers=headers[0]
            ).status_code,
            403,
        )

    def test_single_human_setup_uses_engine_states(self):
        """A human and three bots complete engine setup through the public API."""
        from tichu.states.tichu_state import PlayState

        created = self.client.post(
            "/games",
            json={"player_kinds": ["human", "random", "greedy", "random"], "seed": 21},
        ).json()
        game_id = created["game_id"]
        headers = {"Authorization": f"Bearer {created['access_token']}"}
        self.assertEqual(
            self.client.post(f"/games/{game_id}/start", headers=headers).status_code,
            200,
        )
        session = self.manager.sessions[game_id]
        self.assertEqual(session.game.state.play_state, PlayState.GRAND_TICHU)
        self.assertEqual(len(session.game.state.grand_decisions), 3)
        self.assertEqual(
            self.client.post(
                f"/games/{game_id}/actions/play",
                headers=headers,
                json={"action": "decline_grand"},
            ).status_code,
            200,
        )
        self.assertEqual(session.game.state.play_state, PlayState.PUSH)
        self.assertEqual(len(session.game.state.exchanges), 3)
        self.assertEqual(
            self.client.post(
                f"/games/{game_id}/actions/push",
                headers=headers,
                json={"card_indices": [5, 1, 3]},
            ).status_code,
            200,
        )
        self.assertEqual(session.game.state.play_state, PlayState.CARD_PLAY)
        state = self.client.get(f"/games/{game_id}/state", headers=headers).json()
        self.assertEqual(state["phase"], "play")
        self.assertTrue(all(player["hand"] is None for player in state["players"][1:]))
