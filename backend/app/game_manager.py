"""Authoritative multiplayer lifecycle using the unchanged educational tichu model."""

from dataclasses import dataclass, field
import secrets
from threading import RLock
import time
from uuid import uuid4

from fastapi import HTTPException
from tichu.card import Card, DOG, DRAGON, MAH_JONG, PHOENIX, build_full_deck
from tichu.players.random_player import RandomPlayer
from tichu.players.greedy_player import GreedyPlayer
from tichu.states.player_state import PlayerState
from tichu.tichu import Tichu

from app.models import CardDTO, CreateGameRequest, GameStateResponse, JoinGameRequest, PlayerKind, PlayActionRequest, VisiblePlayerState
from app.rules import BOMBS, legal_plays


@dataclass
class GameSession:
    """Hold a lobby, private hands, pending decisions and ordered public events."""

    game_id: str
    game: Tichu
    player_kinds: list[PlayerKind]
    phase: str = "lobby"
    host_player_idx: int = 0
    activation_code: str | None = None
    claimed_human_seats: set[int] = field(default_factory=set)
    grand_decisions: set[int] = field(default_factory=set)
    exchanges: dict[int, list[int]] = field(default_factory=dict)
    remainder: list[Card] = field(default_factory=list)
    dragon_winner: int | None = None
    bot_dragon_recipient: int | None = None
    revision: int = 0
    events: list[dict] = field(default_factory=list)
    next_bot_at: float = 0
    last_round_scores: list[int] = field(default_factory=lambda: [0, 0])


class GameManager:
    """Serialize game actions and expose only each authenticated player's hand."""

    def __init__(self, public_base_url: str):
        """Initialize session storage.

        Parameters:
            public_base_url: Public API base URL.
        """
        self.public_base_url = public_base_url.rstrip("/")
        self.sessions: dict[str, GameSession] = {}
        self._lock = RLock()

    def create_game(self, request: CreateGameRequest) -> tuple[GameSession, int]:
        """Create a lobby and reserve its host seat.

        Parameters:
            request: Four seat kinds and optional seed.
        Returns:
            Session and host index.
        Raises:
            HTTPException: No human seat was configured.
        """
        with self._lock:
            kinds = request.player_kinds
            if PlayerKind.HUMAN not in kinds:
                raise HTTPException(400, "At least one human seat is required.")
            host = kinds.index(PlayerKind.HUMAN)
            game = Tichu(seed=request.seed)
            game.new_game([GreedyPlayer(name=f"Player {i + 1}") if kind in (PlayerKind.GREEDY, PlayerKind.MINIMAX) else RandomPlayer(name=f"Player {i + 1}") for i, kind in enumerate(kinds)])
            session = GameSession(str(uuid4()), game, kinds, host_player_idx=host, activation_code=secrets.token_urlsafe(12), claimed_human_seats={host})
            self.sessions[session.game_id] = session
            return session, host

    def join_game(self, request: JoinGameRequest) -> tuple[GameSession, int]:
        """Atomically claim a free human seat from an invitation.

        Parameters:
            request: Invitation code.
        Returns:
            Session and assigned seat.
        Raises:
            HTTPException: Invitation is invalid, full or started.
        """
        with self._lock:
            session = next((s for s in self.sessions.values() if secrets.compare_digest(s.activation_code or "", request.activation_code)), None)
            if session is None:
                raise HTTPException(404, "Invitation not found.")
            seats = self._open_human_seats(session)
            if session.phase != "lobby" or not seats:
                raise HTTPException(409, "This table is full or has already started.")
            session.claimed_human_seats.add(seats[0])
            session.revision += 1
            return session, seats[0]

    def _open_human_seats(self, session: GameSession) -> list[int]:
        """Find unclaimed human seats.

        Parameters:
            session: Lobby.
        Returns:
            Available seat indices.
        """
        return [i for i, kind in enumerate(session.player_kinds) if kind == PlayerKind.HUMAN and i not in session.claimed_human_seats]

    def _get_session(self, game_id: str, player_idx: int | None = None) -> GameSession:
        """Look up and authorize a session.

        Parameters:
            game_id: Game identifier.
            player_idx: Optional authenticated seat.
        Returns:
            Authorized session.
        Raises:
            HTTPException: Game or claimed human seat does not exist.
        """
        session = self.sessions.get(game_id)
        if session is None:
            raise HTTPException(404, "Game not found. The server may have restarted.")
        if player_idx is not None and player_idx not in session.claimed_human_seats:
            raise HTTPException(403, "This seat has not joined the table.")
        return session

    def start_game(self, game_id: str, player_idx: int):
        """Start a fully seated lobby.

        Parameters:
            game_id: Lobby identifier.
            player_idx: Authenticated host.
        Raises:
            HTTPException: Lobby cannot be started by this seat.
        """
        with self._lock:
            session = self._get_session(game_id, player_idx)
            if player_idx != session.host_player_idx or session.phase != "lobby" or self._open_human_seats(session):
                raise HTTPException(409, "Only the host can start a fully seated lobby.")
            self._new_round(session)

    def _new_round(self, session: GameSession):
        """Deal eight cards and pause for Grand Tichu decisions.

        Parameters:
            session: Game beginning its next round.
        """
        state = session.game.state
        state.current_round += 1
        state.player_states = [PlayerState() for _ in range(4)]
        state.current_combination = None
        state.current_wish = None
        state.card_stack.clear()
        state.player_rankings.clear()
        state.play_log.clear()
        session.grand_decisions.clear()
        session.exchanges.clear()
        session.dragon_winner = None
        session.bot_dragon_recipient = None
        deck = build_full_deck()
        session.game.random.shuffle(deck)
        for i, card in enumerate(deck[:32]):
            state.player_states[i % 4].hand.add(card)
        session.remainder = deck[32:]
        session.phase = "grand"
        for i, kind in enumerate(session.player_kinds):
            if kind != PlayerKind.HUMAN:
                session.grand_decisions.add(i)
                state.player_states[i].grand_tichu_called = session.game.players[i].get_grand_tichu_play(state) == "grand_tichu"
        self._event(session, "round", None)

    def _event(self, session: GameSession, kind: str, player: int | None, cards: list[Card] | None = None):
        """Append a public animation event and schedule bot thinking time.

        Parameters:
            session: Active session.
            kind: Event category.
            player: Acting seat.
            cards: Public cards only.
        """
        session.revision += 1
        session.events.append({"id": session.revision, "kind": kind, "player_idx": player, "cards": [self._serialize_card(c).model_dump() for c in cards or []]})
        session.events = session.events[-80:]
        session.next_bot_at = time.monotonic() + 1.2

    def _finish_grand(self, session: GameSession):
        """Complete dealing once all four Grand Tichu decisions exist.

        Parameters:
            session: Session in the Grand Tichu phase.
        """
        if len(session.grand_decisions) != 4:
            return
        for i, card in enumerate(session.remainder):
            session.game.state.player_states[i % 4].hand.add(card)
        session.remainder.clear()
        session.phase = "push"
        for i, kind in enumerate(session.player_kinds):
            if kind != PlayerKind.HUMAN:
                session.exchanges[i] = sorted(session.game.players[i].get_push_play(session.game.state))
        self._event(session, "deal", None)

    def submit_push(self, game_id: str, player_idx: int, card_indices: list[int]):
        """Reserve cards in left, partner, right order and exchange simultaneously.

        Parameters:
            game_id: Game identifier.
            player_idx: Authenticated seat.
            card_indices: Three distinct sorted-hand indices in recipient order.
        Raises:
            HTTPException: Phase, indices or duplicate submission is invalid.
        """
        with self._lock:
            session = self._get_session(game_id, player_idx)
            if session.phase != "push" or player_idx in session.exchanges:
                raise HTTPException(409, "Your exchange has already been submitted.")
            hand = session.game.state.player_states[player_idx].get_sorted_hand()
            if len(card_indices) != 3 or len(set(card_indices)) != 3 or any(i < 0 or i >= len(hand) for i in card_indices):
                raise HTTPException(400, "Choose one distinct card for each other player.")
            session.exchanges[player_idx] = card_indices
            self._event(session, "exchange_ready", player_idx)
            if len(session.exchanges) == 4:
                outgoing = {i: [session.game.state.player_states[i].get_sorted_hand()[j] for j in choices] for i, choices in session.exchanges.items()}
                for i, cards in outgoing.items():
                    for card in cards:
                        session.game.state.player_states[i].hand.remove(card)
                for i, cards in outgoing.items():
                    for offset, card in zip((-1, 2, 1), cards):
                        session.game.state.player_states[(i + offset) % 4].hand.add(card)
                state = session.game.state
                state.current_player_idx = next(i for i, ps in enumerate(state.player_states) if MAH_JONG in ps.hand)
                state.winning_player_idx = state.current_player_idx
                session.phase = "play"
                self._event(session, "exchange", None)

    def _options(self, session: GameSession, player_idx: int) -> list[tuple]:
        """Resolve legal plays for ordinary turns and bomb interruptions.

        Parameters:
            session: Active game.
            player_idx: Seat to evaluate.
        Returns:
            Legal index sets and resolved combinations.
        """
        if session.phase != "play":
            return []
        state = session.game.state
        return legal_plays(state.player_states[player_idx].get_sorted_hand(), state.current_combination, state.current_wish, player_idx == state.current_player_idx)

    def _actions(self, session: GameSession, player_idx: int, options: list) -> list[str]:
        """Describe legal decisions without revealing other hands.

        Parameters:
            session: Active session.
            player_idx: Seat to inspect.
            options: Already resolved legal plays.
        Returns:
            Action names.
        """
        state = session.game.state
        ps = state.player_states[player_idx]
        if session.phase == "grand":
            return [] if player_idx in session.grand_decisions else ["grand_tichu", "decline_grand"]
        if session.phase == "push":
            actions = [] if player_idx in session.exchanges else ["push"]
        elif session.phase == "dragon":
            return ["dragon"] if player_idx == session.dragon_winner else []
        elif session.phase == "round_end":
            return ["next_round"] if player_idx == session.host_player_idx else []
        elif session.phase == "play":
            actions = ["play"] if options else []
            hand = ps.get_sorted_hand()
            must_wish = state.current_wish and any(any(hand[i].value == state.current_wish for i in indices) for indices, _ in options)
            if player_idx == state.current_player_idx and state.current_combination and not must_wish:
                actions.append("pass")
        else:
            return []
        if len(ps.hand) == 14 and not ps.tichu_called and not ps.grand_tichu_called:
            actions.append("tichu")
        return actions

    def submit_play(self, game_id: str, player_idx: int, request: PlayActionRequest):
        """Validate an action completely before mutating authoritative state.

        Parameters:
            game_id: Game identifier.
            player_idx: Authenticated seat.
            request: Action with optional rank or recipient.
        Raises:
            HTTPException: Action is stale or violates the rules.
        """
        with self._lock:
            session = self._get_session(game_id, player_idx)
            if request.revision is not None and request.revision != session.revision:
                raise HTTPException(409, "The table changed. Review your selection and try again.")
            self._apply_action(session, player_idx, request)

    def _apply_action(self, session: GameSession, player_idx: int, request: PlayActionRequest):
        """Apply an authorized human or bot decision.

        Parameters:
            session: Game to update.
            player_idx: Acting seat.
            request: Validated request structure.
        Raises:
            HTTPException: Action or arguments violate the rules.
        """
        state = session.game.state
        ps = state.player_states[player_idx]
        options = self._options(session, player_idx)
        if request.action not in self._actions(session, player_idx, options):
            raise HTTPException(400, "This action is not available now.")
        action = request.action
        if action in ("grand_tichu", "decline_grand"):
            ps.grand_tichu_called = action == "grand_tichu"
            session.grand_decisions.add(player_idx)
            self._event(session, action, player_idx)
            self._finish_grand(session)
        elif action == "next_round":
            self._new_round(session)
        elif action == "tichu":
            ps.tichu_called = True
            self._event(session, "tichu", player_idx)
        elif action == "dragon":
            if request.argument not in ((player_idx + 1) % 4, (player_idx + 3) % 4):
                raise HTTPException(400, "Give the Dragon trick to an opponent.")
            self._collect(session, request.argument)
        elif action == "pass":
            ps.has_passed = True
            self._event(session, "pass", player_idx)
            if all(p.has_passed or not p.hand for i, p in enumerate(state.player_states) if i != state.winning_player_idx):
                self._finish_trick(session)
            else:
                state.current_player_idx = self._next_active(session, player_idx)
        else:
            indices = tuple(sorted(request.card_indices))
            matching = [combo for ids, combo in options if ids == indices]
            if not matching or len(indices) != len(set(indices)):
                raise HTTPException(400, "These cards cannot be played on the current trick.")
            hand = ps.get_sorted_hand()
            cards = [hand[i] for i in indices]
            if MAH_JONG in cards and request.argument is not None and request.argument not in range(2, 15):
                raise HTTPException(400, "Choose a wish from 2 to Ace, or no wish.")
            if request.phoenix_value is not None:
                matching = [combo for combo in matching if combo.value == request.phoenix_value]
                if not matching:
                    raise HTTPException(400, "That Phoenix interpretation is not legal.")
            combo = matching[0]
            for p in state.player_states:
                p.has_passed = False
            if state.current_wish and any(c.value == state.current_wish for c in cards):
                state.current_wish = None
            if MAH_JONG in cards:
                state.current_wish = request.argument
            for card in cards:
                ps.hand.remove(card)
            if not ps.hand:
                state.player_rankings.append(player_idx)
            state.current_combination = combo
            state.winning_player_idx = player_idx
            state.card_stack.extend(cards)
            state.play_log.append((player_idx, (set(cards), request.argument)))
            kind = "bomb" if combo.combination_type in BOMBS else next((name for card, name in ((DRAGON, "dragon"), (PHOENIX, "phoenix"), (DOG, "dog"), (MAH_JONG, "bird")) if card in cards), "play")
            self._event(session, kind, player_idx, cards)
            if session.game.end_of_round:
                if len(state.player_rankings) == 2:
                    self._score_round(session)
                else:
                    self._finish_trick(session)
            elif DOG in cards:
                state.card_stack.clear()
                state.current_combination = None
                partner = (player_idx + 2) % 4
                state.current_player_idx = partner if state.player_states[partner].hand else self._next_active(session, partner)
            else:
                state.current_player_idx = self._next_active(session, player_idx)

    def _next_active(self, session: GameSession, after: int) -> int:
        """Find the next player still holding cards.

        Parameters:
            session: Game state.
            after: Seat before the candidate.
        Returns:
            Next active seat clockwise.
        """
        return next((after + offset) % 4 for offset in range(1, 5) if session.game.state.player_states[(after + offset) % 4].hand)

    def _finish_trick(self, session: GameSession):
        """Resolve a completed trick, pausing for a winning Dragon's recipient.

        Parameters:
            session: Active game.
        """
        state = session.game.state
        if state.current_combination and state.current_combination.value == DRAGON.value and state.current_combination.combination_type.name == "SINGLE":
            session.phase = "dragon"
            session.dragon_winner = state.winning_player_idx
            self._event(session, "dragon_choice", state.winning_player_idx)
        else:
            self._collect(session, state.winning_player_idx)

    def _collect(self, session: GameSession, recipient: int):
        """Award the trick and restore the winner's lead.

        Parameters:
            session: Active game.
            recipient: Seat collecting the points.
        """
        state = session.game.state
        state.player_states[recipient].card_stack.update(state.card_stack)
        state.card_stack.clear()
        state.current_combination = None
        for p in state.player_states:
            p.has_passed = False
        winner = state.winning_player_idx
        state.current_player_idx = winner if state.player_states[winner].hand else self._next_active(session, winner)
        session.phase = "play"
        session.dragon_winner = None
        self._event(session, "collect", recipient)
        if session.game.end_of_round:
            self._score_round(session)

    def _score_round(self, session: GameSession):
        """Score calls, double wins and the last player's cards exactly once.

        Parameters:
            session: Completed round.
        """
        state = session.game.state
        scores = [0, 0]
        first = state.player_rankings[0]
        for i, ps in enumerate(state.player_states):
            stake = 200 if ps.grand_tichu_called else 100 if ps.tichu_called else 0
            scores[i % 2] += stake if i == first else -stake
        if len(state.player_rankings) == 2:
            scores[first % 2] += 200
        else:
            last = next(i for i in range(4) if i not in state.player_rankings)
            for i, ps in enumerate(state.player_states):
                scores[first % 2 if i == last else i % 2] += Card.count_card_scores(ps.card_stack)
            scores[(last + 1) % 2] += Card.count_card_scores(state.player_states[last].hand)
        session.last_round_scores = scores
        state.scores = [a + b for a, b in zip(state.scores, scores)]
        session.phase = "ended" if max(state.scores) >= session.game.goal_score and state.scores[0] != state.scores[1] else "round_end"
        self._event(session, "round_end", first)

    def _advance_bot(self, session: GameSession):
        """Advance at most one timed bot action so humans can see and interrupt plays.

        Parameters:
            session: Active game session.
        """
        if time.monotonic() < session.next_bot_at:
            return
        if session.phase == "dragon":
            seat = session.dragon_winner
            if session.player_kinds[seat] != PlayerKind.HUMAN:
                self._apply_action(session, seat, PlayActionRequest(action="dragon", argument=session.bot_dragon_recipient if session.bot_dragon_recipient is not None else (seat + 1) % 4))
            return
        if session.phase != "play":
            return
        seat = session.game.state.current_player_idx
        kind = session.player_kinds[seat]
        if kind == PlayerKind.HUMAN:
            return
        hand = session.game.state.player_states[seat].get_sorted_hand()
        play = session.game.players[seat].get_card_play(session.game.state)
        if isinstance(play, str):
            self._apply_action(session, seat, PlayActionRequest(action=play))
            return
        cards, argument = play
        indices = [hand.index(card) for card in cards]
        self._apply_action(session, seat, PlayActionRequest(action="play", card_indices=indices, argument=argument))
        if DRAGON in cards:
            session.bot_dragon_recipient = argument

    def get_state(self, game_id: str, player_idx: int) -> GameStateResponse:
        """Return a redacted snapshot and durable event cursor for one player.

        Parameters:
            game_id: Game identifier.
            player_idx: Authenticated seat.
        Returns:
            Player-specific game snapshot.
        Raises:
            HTTPException: Game or seat does not exist.
        """
        with self._lock:
            session = self._get_session(game_id, player_idx)
            self._advance_bot(session)
            state = session.game.state
            options = self._options(session, player_idx)
            open_seats = self._open_human_seats(session)
            current = state.play_log[-1] if state.play_log and state.current_combination else None
            return GameStateResponse(
                game_id=game_id, player_idx=player_idx, host_player_idx=session.host_player_idx,
                player_kinds=session.player_kinds, human_seats=[i for i, kind in enumerate(session.player_kinds) if kind == PlayerKind.HUMAN],
                occupied_human_seats=sorted(session.claimed_human_seats), open_human_seats=len(open_seats),
                activation_code=session.activation_code if open_seats and session.phase == "lobby" else None,
                can_start=session.phase == "lobby" and player_idx == session.host_player_idx and not open_seats,
                scores=state.scores, current_round=state.current_round, current_player_idx=state.current_player_idx,
                winning_player_idx=state.winning_player_idx, current_wish=state.current_wish,
                current_combination=str(state.current_combination) if state.current_combination else None,
                current_play_player_idx=current[0] if current else None,
                current_play_cards=[self._serialize_card(c) for c in sorted(current[1][0], key=lambda c: (c.value, c.color.value))] if current else [],
                card_stack_count=len(state.card_stack), player_rankings=state.player_rankings, phase=session.phase,
                players=[VisiblePlayerState(player_idx=i, hand_count=len(ps.hand), card_stack_count=len(ps.card_stack), has_passed=ps.has_passed, tichu_called=ps.tichu_called, grand_tichu_called=ps.grand_tichu_called, hand=[self._serialize_card(c) for c in ps.get_sorted_hand()] if i == player_idx else None) for i, ps in enumerate(state.player_states)],
                your_possible_actions=self._actions(session, player_idx, options), your_possible_plays=list(dict.fromkeys(ids for ids, _ in options)),
                play_interpretations=[{"indices": ids, "value": combo.value, "label": str(combo)} for ids, combo in options],
                revision=session.revision, events=session.events, dragon_winner=session.dragon_winner,
                ready_players=sorted(session.grand_decisions if session.phase == "grand" else session.exchanges), last_round_scores=session.last_round_scores,
            )

    @staticmethod
    def _serialize_card(card: Card) -> CardDTO:
        """Serialize a visible card.

        Parameters:
            card: Card exposed to this player.
        Returns:
            Card identity and readable label.
        """
        return CardDTO(color=card.color.name, value=card.value, label=str(card))
