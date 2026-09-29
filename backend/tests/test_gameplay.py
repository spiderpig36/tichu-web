"""Integration regressions for private multiplayer state and complete web rules."""

import unittest
from unittest.mock import patch
from fastapi import HTTPException
from tichu.card import Card, Color, DOG, DRAGON, MAH_JONG, PHOENIX
from tichu.combination import Combination, CombinationType as Kind
from app.game_manager import GameManager
from app.models import CreateGameRequest, JoinGameRequest, PlayActionRequest, PlayerKind
from tichu.players.greedy_player import GreedyPlayer
from tichu.states.tichu_state import PlayState


class GameplayTests(unittest.TestCase):
    """Exercise engine delegation, private snapshots and multiplayer transport."""

    def setUp(self):
        """Prepare an all-human lobby and four authenticated seats."""
        self.manager = GameManager("http://localhost")
        self.session, _ = self.manager.create_game(
            CreateGameRequest(player_kinds=["human"] * 4, seed=7)
        )
        for _ in range(3):
            self.manager.join_game(
                JoinGameRequest(activation_code=self.session.activation_code)
            )
        self.game_id = self.session.game_id

    def test_bot_grand_calls_publish_one_event_each(self):
        """Publish confirmed bot Grand Tichu calls once for every connected viewer."""
        session, _ = self.manager.create_game(
            CreateGameRequest(player_kinds=["human", "random", "greedy", "random"], seed=7)
        )
        with patch(
            "tichu.players.random_player.RandomPlayer.get_grand_tichu_play",
            return_value="grand_tichu",
        ):
            self.manager.start_game(session.game_id, 0)
            self.manager._setup_bots(session)
        calls = [event for event in session.events if event["kind"] == "grand_tichu"]
        self.assertEqual([event["player_idx"] for event in calls], [1, 2, 3])
        self.assertEqual(len({event["id"] for event in calls}), 3)
        self.assertTrue(all(event["cards"] == [] for event in calls))

    def deal(self):
        """Advance the fixture through Grand Tichu to fourteen-card hands."""
        self.manager.start_game(self.game_id, 0)
        for i in range(4):
            self.manager.submit_play(
                self.game_id, i, PlayActionRequest(action="decline_grand")
            )

    def setup_play(self, hands):
        """Set small hands for an isolated rule scenario.

        Parameters:
            hands: Four sets of known cards.
        """
        self.session.game.state.play_state = PlayState.CARD_PLAY
        for ps, hand in zip(self.session.game.state.player_states, hands):
            ps.hand = hand

    def play(self, seat, cards, argument=None):
        """Submit card identities through the index-based HTTP boundary.

        Parameters:
            seat: Acting player.
            cards: Cards selected.
            argument: Optional wish or recipient.
        """
        hand = self.session.game.state.player_states[seat].get_sorted_hand()
        self.manager.submit_play(
            self.game_id,
            seat,
            PlayActionRequest(
                action="play",
                card_indices=[hand.index(c) for c in cards],
                argument=argument,
            ),
        )

    def test_invitation_capacity_and_privacy(self):
        """A fifth join is rejected and no other player's cards are exposed."""
        with self.assertRaises(HTTPException):
            self.manager.join_game(
                JoinGameRequest(activation_code=self.session.activation_code)
            )
        self.deal()
        state = self.manager.get_state(self.game_id, 2)
        self.assertEqual(len(state.players[2].hand), 14)
        self.assertIsNone(state.players[0].hand)
        self.assertIsNone(state.players[1].hand)
        self.assertIsNone(state.players[3].hand)

    def test_grand_tichu_reveals_only_eight(self):
        """Grand Tichu is decided before the six remaining cards are exposed."""
        self.manager.start_game(self.game_id, 0)
        state = self.manager.get_state(self.game_id, 0)
        self.assertEqual(len(state.players[0].hand), 8)
        self.manager.submit_play(
            self.game_id, 0, PlayActionRequest(action="grand_tichu")
        )
        self.assertEqual(len(self.session.game.state.player_states[0].hand), 8)
        self.assertTrue(self.session.game.state.player_states[0].grand_tichu_called)

    def test_ordered_simultaneous_exchange(self):
        """Recipient order is preserved and submitted cards stay private until all commit."""
        self.deal()
        before = [ps.get_sorted_hand() for ps in self.session.game.state.player_states]
        for i in range(3):
            self.manager.submit_push(self.game_id, i, [5, 1, 3])
        self.assertEqual(
            self.session.game.state.player_states[0].get_sorted_hand(), before[0]
        )
        with self.assertRaises(HTTPException):
            self.manager.submit_push(self.game_id, 0, [0, 1, 2])
        self.manager.submit_push(self.game_id, 3, [5, 1, 3])
        for sender in range(4):
            for offset, index in zip((-1, 2, 1), (5, 1, 3)):
                self.assertIn(
                    before[sender][index],
                    self.session.game.state.player_states[(sender + offset) % 4].hand,
                )
        self.assertEqual(self.session.phase, "play")

    def test_wish_in_straight_and_atomic_rejection(self):
        """Mah Jong in a straight creates a wish without consuming an invalid attempt."""
        cards = {MAH_JONG, *(Card(Color.JADE, i) for i in range(2, 6))}
        self.setup_play(
            [
                cards | {DRAGON},
                {Card(Color.STAR, 8)},
                {Card(Color.SWORDS, 9)},
                {Card(Color.PAGODE, 7)},
            ]
        )
        with self.assertRaises(HTTPException):
            self.play(0, cards, 99)
        self.assertEqual(len(self.session.game.state.player_states[0].hand), 6)
        self.play(0, cards, 8)
        self.assertEqual(self.session.game.state.current_wish, 8)

    def test_dog_and_empty_lead(self):
        """Dog transfers a clean lead to the partner; passing on it is illegal."""
        self.setup_play(
            [
                {DOG, DRAGON},
                {Card(Color.STAR, 8)},
                {Card(Color.SWORDS, 9)},
                {Card(Color.PAGODE, 7)},
            ]
        )
        with self.assertRaises(HTTPException):
            self.manager.submit_play(self.game_id, 0, PlayActionRequest(action="pass"))
        self.play(0, {DOG})
        self.assertEqual(self.session.game.state.current_player_idx, 2)
        self.assertIsNone(self.session.game.state.current_combination)

    def test_dragon_choice_after_trick(self):
        """Dragon recipient is chosen only after all opponents pass."""
        self.setup_play(
            [
                {DRAGON, Card(Color.JADE, 2)},
                {Card(Color.STAR, 8)},
                {Card(Color.SWORDS, 9)},
                {Card(Color.PAGODE, 7)},
            ]
        )
        self.play(0, {DRAGON})
        self.assertEqual(self.session.phase, "play")
        for seat in (1, 2, 3):
            self.manager.submit_play(
                self.game_id, seat, PlayActionRequest(action="pass")
            )
        self.assertEqual(self.session.phase, "dragon")
        with self.assertRaises(HTTPException):
            self.manager.submit_play(
                self.game_id, 0, PlayActionRequest(action="dragon", argument=2)
            )
        self.manager.submit_play(
            self.game_id, 0, PlayActionRequest(action="dragon", argument=1)
        )
        self.assertIn(DRAGON, self.session.game.state.player_states[1].card_stack)
        self.assertEqual(self.session.game.state.current_player_idx, 0)

    def test_bomb_interrupts_and_captures_dragon(self):
        """An out-of-turn bomb beats the Dragon without giving the trick away."""
        bomb = {Card(color, 2) for color in Color if color != Color.SPECIAL}
        self.setup_play(
            [
                {DRAGON, Card(Color.JADE, 8)},
                {Card(Color.STAR, 8)},
                bomb | {Card(Color.SWORDS, 9)},
                {Card(Color.PAGODE, 7)},
            ]
        )
        self.play(0, {DRAGON})
        self.play(2, bomb)
        for seat in (3, 0, 1):
            self.manager.submit_play(
                self.game_id, seat, PlayActionRequest(action="pass")
            )
        self.assertIn(DRAGON, self.session.game.state.player_states[2].card_stack)
        self.assertEqual(self.session.phase, "play")

    def test_compulsory_wish_blocks_pass(self):
        """A playable wished rank must be used on the player's normal turn."""
        self.setup_play(
            [
                {MAH_JONG, DRAGON},
                {Card(Color.STAR, 8), Card(Color.STAR, 9)},
                {Card(Color.SWORDS, 9)},
                {Card(Color.PAGODE, 7)},
            ]
        )
        self.play(0, {MAH_JONG}, 8)
        with self.assertRaises(HTTPException):
            self.play(1, {Card(Color.STAR, 9)})
        with self.assertRaises(HTTPException):
            self.manager.submit_play(self.game_id, 1, PlayActionRequest(action="pass"))
        self.play(1, {Card(Color.STAR, 8)})
        self.assertIsNone(self.session.game.state.current_wish)

    def test_out_of_turn_bomb_need_not_fulfill_wish(self):
        """Interrupting bombs may leave the existing wish outstanding."""
        bomb = {Card(color, 2) for color in Color if color != Color.SPECIAL}
        self.setup_play(
            [
                {MAH_JONG, DRAGON},
                {Card(Color.STAR, 8)},
                bomb | {Card(Color.SWORDS, 9)},
                {Card(Color.PAGODE, 7)},
            ]
        )
        self.play(0, {MAH_JONG}, 9)
        self.play(2, bomb)
        self.assertEqual(self.session.game.state.current_wish, 9)

    def test_stale_action_is_rejected(self):
        """An outdated revision cannot consume a different hand selection."""
        self.deal()
        with self.assertRaises(HTTPException):
            self.manager.submit_play(
                self.game_id, 0, PlayActionRequest(action="tichu", revision=0)
            )

    def test_tichu_can_be_called_before_own_turn(self):
        """A player may call Tichu before playing any card, even out of turn."""
        self.deal()
        self.manager.submit_play(self.game_id, 3, PlayActionRequest(action="tichu"))
        self.assertTrue(self.session.game.state.player_states[3].tichu_called)

    def test_casual_bot_uses_engine_move_and_preserves_dragon_recipient(self):
        """Forward the engine's exact play and retain its Dragon recipient decision."""
        self.setup_play(
            [
                {DRAGON, Card(Color.JADE, 2)},
                {Card(Color.STAR, 8)},
                {Card(Color.SWORDS, 9)},
                {Card(Color.PAGODE, 7)},
            ]
        )
        self.session.player_kinds[0] = PlayerKind.RANDOM
        bot = self.session.game.players[0]
        with patch.object(bot, "get_card_play", return_value=({DRAGON}, 3)) as choose:
            self.manager._advance_bot(self.session)
            choose.assert_called_once()
        self.assertEqual(self.session.phase, "play")
        for seat in (1, 2, 3):
            self.manager.submit_play(
                self.game_id, seat, PlayActionRequest(action="pass")
            )
        self.session.next_bot_at = 0
        with patch.object(bot, "get_dragon_recipient", return_value=3) as recipient:
            self.manager._advance_bot(self.session)
            recipient.assert_called_once()
        self.assertIn(DRAGON, self.session.game.state.player_states[3].card_stack)

    def test_casual_bot_uses_corrected_engine_wish_response(self):
        """Exercise the real RandomPlayer method through the web adapter."""
        self.setup_play(
            [
                {Card(Color.JADE, 3)},
                {Card(Color.STAR, 8)},
                {Card(Color.SWORDS, 9)},
                {Card(Color.PAGODE, 7)},
            ]
        )
        state = self.session.game.state
        state.current_combination = Combination(Kind.SINGLE, 2.5)
        state.current_wish = 3
        self.session.player_kinds[0] = PlayerKind.RANDOM
        bot = self.session.game.players[0]
        with patch.object(bot, "get_card_play", wraps=bot.get_card_play) as choose:
            self.manager._advance_bot(self.session)
            choose.assert_called_once_with(state)
        self.assertIsNone(self.session.game.state.current_wish)
        self.assertFalse(self.session.game.state.player_states[0].hand)

    def test_casual_bot_invalid_proposal_is_not_silently_replaced(self):
        """Reject an invalid engine proposal rather than choosing a substitute move."""
        self.setup_play(
            [
                {Card(Color.JADE, 3)},
                {Card(Color.STAR, 8)},
                {Card(Color.SWORDS, 9)},
                {Card(Color.PAGODE, 7)},
            ]
        )
        self.session.player_kinds[0] = PlayerKind.RANDOM
        with patch.object(
            self.session.game.players[0], "get_card_play", return_value="pass"
        ):
            with self.assertRaises(HTTPException):
                self.manager._advance_bot(self.session)
        self.assertEqual(
            self.session.game.state.player_states[0].hand, {Card(Color.JADE, 3)}
        )

    def test_strategic_bot_calls_engine_greedy_player(self):
        """Create the engine strategy and forward its actual selected move."""
        session, _ = self.manager.create_game(
            CreateGameRequest(player_kinds=["human", "greedy", "random", "random"])
        )
        self.assertIsInstance(session.game.players[1], GreedyPlayer)
        session.game.state.play_state = PlayState.CARD_PLAY
        state = session.game.state
        state.current_player_idx = 1
        pair = {Card(Color.JADE, 9), Card(Color.STAR, 9)}
        for i, ps in enumerate(state.player_states):
            ps.hand = {Card(Color.PAGODE, i + 2)}
        state.player_states[1].hand = pair | {Card(Color.JADE, 2)}
        bot = session.game.players[1]
        with patch.object(bot, "get_card_play", wraps=bot.get_card_play) as choose:
            self.manager._advance_bot(session)
            choose.assert_called_once_with(state)
        self.assertEqual(
            session.game.state.player_states[1].hand, {Card(Color.JADE, 2)}
        )
        self.assertEqual(set(session.game.state.card_stack), pair)

    def test_legacy_strategic_kind_uses_engine_greedy_player(self):
        """Keep older clients compatible with the formerly named minimax seat kind."""
        session, _ = self.manager.create_game(
            CreateGameRequest(player_kinds=["human", "minimax", "random", "random"])
        )
        self.assertIsInstance(session.game.players[1], GreedyPlayer)

    def test_engine_pass_log_keeps_current_combination_visible(self):
        """Passing does not replace the visible cards with the engine's string log entry."""
        self.setup_play(
            [
                {Card(Color.JADE, 2), DRAGON},
                {Card(Color.STAR, 8)},
                {Card(Color.SWORDS, 9)},
                {Card(Color.PAGODE, 7)},
            ]
        )
        self.play(0, {Card(Color.JADE, 2)})
        self.manager.submit_play(self.game_id, 1, PlayActionRequest(action="pass"))
        snapshot = self.manager.get_state(self.game_id, 0)
        self.assertEqual(snapshot.current_play_player_idx, 0)
        self.assertEqual([card.value for card in snapshot.current_play_cards], [2])

    def test_last_dragon_is_collected_before_engine_scores_once(self):
        """Round completion waits for Dragon selection, then uses the engine score result."""
        self.setup_play([set(), set(), {DRAGON}, {Card(Color.PAGODE, 7)}])
        state = self.session.game.state
        state.player_rankings = [0, 1]
        state.current_player_idx = 2
        self.play(2, {DRAGON})
        self.assertEqual(self.session.phase, "dragon")
        self.assertEqual(self.session.game.state.scores, [0, 0])
        self.manager.submit_play(
            self.game_id, 2, PlayActionRequest(action="dragon", argument=3)
        )
        self.assertTrue(self.session.game.state.round_scored)
        self.assertEqual(self.session.phase, "round_end")
        expected = self.session.game.scoring()
        self.assertEqual(self.session.game.state.scores, expected)
        self.assertEqual(self.session.last_round_scores, expected)
        for _ in range(3):
            self.manager.get_state(self.game_id, 0)
        self.assertEqual(self.session.game.state.scores, expected)

    def test_engine_rejection_does_not_publish_events(self):
        """A bad wish in a combined HTTP request rolls back both cards and notifications."""
        self.setup_play(
            [
                {MAH_JONG, DRAGON},
                {Card(Color.STAR, 8)},
                {Card(Color.SWORDS, 9)},
                {Card(Color.PAGODE, 7)},
            ]
        )
        state = self.session.game.state
        revision = self.session.revision
        events = self.session.events[:]
        with self.assertRaises(HTTPException):
            self.play(0, {MAH_JONG}, 99)
        self.assertIs(self.session.game.state, state)
        self.assertEqual(self.session.events, events)
        self.assertEqual(self.session.revision, revision)
        self.assertIn(MAH_JONG, state.player_states[0].hand)

    def test_phoenix_snapshot_and_play_use_the_same_strongest_rank(self):
        """The frontend receives one interpretation and the engine applies that same value."""
        cards = {PHOENIX, *(Card(Color.JADE, rank) for rank in range(3, 7))}
        self.setup_play(
            [
                cards | {DRAGON},
                {Card(Color.STAR, 8)},
                {Card(Color.SWORDS, 9)},
                {Card(Color.PAGODE, 7)},
            ]
        )
        hand = self.session.game.state.player_states[0].get_sorted_hand()
        indices = sorted(hand.index(card) for card in cards)
        snapshot = self.manager.get_state(self.game_id, 0)
        options = [
            entry
            for entry in snapshot.play_interpretations
            if list(entry["indices"]) == indices
        ]
        self.assertEqual([entry["value"] for entry in options], [7])
        self.play(0, cards)
        self.assertEqual(self.session.game.state.current_combination.value, 7)
        self.assertEqual(self.session.phase, "play")

    def test_bot_wish_is_requested_in_engine_wish_state(self):
        """Resolve a bot's wish using the new strategy method after Mah Jong is played."""
        self.setup_play(
            [
                {MAH_JONG, DRAGON},
                {Card(Color.STAR, 8)},
                {Card(Color.SWORDS, 9)},
                {Card(Color.PAGODE, 7)},
            ]
        )
        self.session.player_kinds[0] = PlayerKind.RANDOM
        bot = self.session.game.players[0]
        with (
            patch.object(bot, "get_card_play", return_value=({MAH_JONG}, 2)),
            patch.object(bot, "get_wish", return_value=None) as wish,
        ):
            self.manager._advance_bot(self.session)
            wish.assert_called_once()
        self.assertIsNone(self.session.game.state.current_wish)
        self.assertEqual(self.session.phase, "play")
        self.assertNotIn(MAH_JONG, self.session.game.state.player_states[0].hand)


if __name__ == "__main__":
    unittest.main()
