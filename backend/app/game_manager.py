"""Multiplayer transport, private snapshots and presentation events around the engine."""

from dataclasses import dataclass, field
import secrets
import copy
from app.storage import MemoryStore
import time
from uuid import uuid4

from fastapi import HTTPException
from tichu.card import Card, DOG, DRAGON, MAH_JONG, PHOENIX
from tichu.players.random_player import RandomPlayer
from tichu.players.greedy_player import GreedyPlayer
from tichu.states.tichu_state import PlayState
from tichu.tichu import Tichu, InvalidPlayError

from app.models import (
    CardDTO,
    CreateGameRequest,
    GameStateResponse,
    JoinGameRequest,
    PlayerKind,
    PlayActionRequest,
    VisiblePlayerState,
)
from tichu.combination import Combination, CombinationType

BOMBS = (CombinationType.BOMB, CombinationType.STRAIGHT_BOMB)


@dataclass
class GameSession:
    """Hold a lobby, private hands, pending decisions and ordered public events."""

    game_id: str
    game: Tichu
    player_kinds: list[PlayerKind]
    host_player_idx: int = 0
    activation_code: str | None = None
    claimed_human_seats: set[int] = field(default_factory=set)
    revision: int = 0
    events: list[dict] = field(default_factory=list)
    next_bot_at: float = 0
    last_round_scores: list[int] = field(default_factory=lambda: [0, 0])

    @property
    def phase(self) -> str:
        """Return the frontend phase corresponding to the engine's authoritative state."""
        return {
            PlayState.READY: "lobby",
            PlayState.GRAND_TICHU: "grand",
            PlayState.PUSH: "push",
            PlayState.CARD_PLAY: "play",
            PlayState.WISH: "wish",
            PlayState.DRAGON: "dragon",
            PlayState.ROUND_END: "round_end",
            PlayState.ENDED: "ended",
        }[self.game.state.play_state]

    @property
    def dragon_winner(self) -> int | None:
        """Return the pending Dragon decision owner, if any."""
        return self.game.state.decision_player_idx if self.phase == "dragon" else None


class GameManager:
    """Serialize game actions and expose only each authenticated player's hand."""

    def __init__(self, public_base_url: str, store=None):
        """Initialize session storage.

        Parameters:
            public_base_url: Public API base URL.
            store: Session repository; defaults to process-local memory.
        """
        self.public_base_url = public_base_url.rstrip("/")
        self.store = store if store is not None else MemoryStore()
        self.sessions = getattr(self.store, "sessions", {})

    def create_game(self, request: CreateGameRequest) -> tuple[GameSession, int]:
        """Create a lobby and reserve its host seat.

        Parameters:
            request: Four seat kinds and optional seed.
        Returns:
            Session and host index.
        Raises:
            HTTPException: No human seat was configured.
        """
        kinds = request.player_kinds
        if PlayerKind.HUMAN not in kinds:
            raise HTTPException(400, "At least one human seat is required.")
        host = kinds.index(PlayerKind.HUMAN)
        game = Tichu(seed=request.seed)
        game.new_game(
            [
                GreedyPlayer(name=f"Player {i + 1}")
                if kind in (PlayerKind.GREEDY, PlayerKind.MINIMAX)
                else RandomPlayer(name=f"Player {i + 1}")
                for i, kind in enumerate(kinds)
            ]
        )
        session = GameSession(
            str(uuid4()),
            game,
            kinds,
            host_player_idx=host,
            activation_code=secrets.token_urlsafe(12),
            claimed_human_seats={host},
        )
        self.store.create(session)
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
        game_id = self.store.find_invitation(request.activation_code)
        with self.store.transaction(game_id or "") as session:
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
        return [
            i
            for i, kind in enumerate(session.player_kinds)
            if kind == PlayerKind.HUMAN and i not in session.claimed_human_seats
        ]

    def _get_session(
        self, game_id: str, player_idx: int | None = None, session=None
    ) -> GameSession:
        """Look up and authorize a session.

        Parameters:
            game_id: Game identifier.
            player_idx: Optional authenticated seat.
            session: Session loaded by the repository transaction.
        Returns:
            Authorized session.
        Raises:
            HTTPException: Game or claimed human seat does not exist.
        """
        session = session if session is not None else self.sessions.get(game_id)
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
        with self.store.transaction(game_id) as session:
            session = self._get_session(game_id, player_idx, session)
            if (
                player_idx != session.host_player_idx
                or session.phase != "lobby"
                or self._open_human_seats(session)
            ):
                raise HTTPException(
                    409, "Only the host can start a fully seated lobby."
                )
            self._new_round(session)

    def _new_round(self, session: GameSession):
        """Deal eight cards and pause for Grand Tichu decisions.

        Parameters:
            session: Game beginning its next round.
        """
        session.game.start_new_round()
        self._event(session, "round", None)
        self._setup_bots(session)

    def _event(
        self,
        session: GameSession,
        kind: str,
        player: int | None,
        cards: list[Card] | None = None,
    ):
        """Append a public animation event and schedule bot thinking time.

        Parameters:
            session: Active session.
            kind: Event category.
            player: Acting seat.
            cards: Public cards only.
        """
        session.revision += 1
        session.events.append(
            {
                "id": session.revision,
                "kind": kind,
                "player_idx": player,
                "cards": [self._serialize_card(c).model_dump() for c in cards or []],
            }
        )
        session.events = session.events[-80:]
        session.next_bot_at = time.time() + 1.2

    def _setup_bots(self, session: GameSession):
        """Submit automatic setup decisions through the engine while humans are choosing.

        Parameters:
            session: Session whose bots may still owe Grand Tichu or exchange decisions.
        """
        game = session.game
        if game.state.play_state == PlayState.GRAND_TICHU:
            for seat, kind in enumerate(session.player_kinds):
                if kind != PlayerKind.HUMAN and seat not in game.state.grand_decisions:
                    called = (
                        game.players[seat].get_grand_tichu_play(game.state)
                        == "grand_tichu"
                    )
                    game.select_grand_tichu(seat, called)
                    if called:
                        self._event(session, "grand_tichu", seat)
        if game.state.play_state == PlayState.PUSH:
            for seat, kind in enumerate(session.player_kinds):
                if kind != PlayerKind.HUMAN and seat not in game.state.exchanges:
                    game.push_cards(
                        seat, list(game.players[seat].get_push_play(game.state))
                    )

    def submit_push(self, game_id: str, player_idx: int, card_indices: list[int]):
        """Submit ordered exchange indices to the engine.

        Parameters:
            game_id: Game identifier.
            player_idx: Authenticated seat.
            card_indices: Sorted-hand indices in left, partner, right order.
        Raises:
            HTTPException: The engine rejects the exchange.
        """
        with self.store.transaction(game_id) as session:
            session = self._get_session(game_id, player_idx, session)
            try:
                complete = session.game.push_cards(player_idx, card_indices)
            except InvalidPlayError as error:
                raise HTTPException(400, str(error)) from error
            self._event(
                session, "exchange" if complete else "exchange_ready", player_idx
            )

    def _options(self, session: GameSession, player_idx: int) -> list[tuple]:
        """Resolve legal plays for ordinary turns and bomb interruptions.

        Parameters:
            session: Active game.
            player_idx: Seat to evaluate.
        Returns:
            Legal index sets and resolved combinations.
        """
        state = session.game.state
        hand = state.player_states[player_idx].get_sorted_hand()
        return [
            (
                tuple(sorted(hand.index(card) for card in cards)),
                Combination.from_cards(list(cards), state.current_combination),
            )
            for cards in session.game.legal_plays(player_idx)
        ]

    def _actions(self, session: GameSession, player_idx: int) -> list[str]:
        """Expose engine actions while restricting the web host's next-round control.

        Parameters:
            session: Active session.
            player_idx: Requesting seat.
        Returns:
            Engine actions permitted by the lobby's host policy.
        """
        return [
            action
            for action in session.game.available_actions(player_idx)
            if action != "score_round"
            and (action != "next_round" or player_idx == session.host_player_idx)
        ]

    def submit_play(self, game_id: str, player_idx: int, request: PlayActionRequest):
        """Validate an action completely before mutating authoritative state.

        Parameters:
            game_id: Game identifier.
            player_idx: Authenticated seat.
            request: Action with optional rank or recipient.
        Raises:
            HTTPException: Action is stale or violates the rules.
        """
        with self.store.transaction(game_id) as session:
            session = self._get_session(game_id, player_idx, session)
            if request.revision is not None and request.revision != session.revision:
                raise HTTPException(
                    409, "The table changed. Review your selection and try again."
                )
            self._apply_action(session, player_idx, request)

    def _apply_action(
        self, session: GameSession, player_idx: int, request: PlayActionRequest
    ):
        """Apply an authorized human or bot decision.

        Parameters:
            session: Game to update.
            player_idx: Acting seat.
            request: Validated request structure.
        Raises:
            HTTPException: Action or arguments violate the rules.
        """
        original = session.game.state
        candidate = copy.copy(session.game)
        candidate.state = copy.deepcopy(original)
        action = request.action
        cards = []
        try:
            if action == "next_round":
                if player_idx != session.host_player_idx:
                    raise HTTPException(403, "Only the host may deal the next round.")
                candidate.start_new_round()
            elif action in ("grand_tichu", "decline_grand"):
                candidate.select_grand_tichu(player_idx, action == "grand_tichu")
            elif action == "tichu":
                candidate.call_tichu(player_idx)
            elif action == "pass":
                candidate.pass_turn(player_idx)
            elif action == "dragon":
                candidate.select_dragon_recipient(player_idx, request.argument)
            elif action == "wish":
                candidate.select_wish(player_idx, request.argument)
            elif action == "play":
                hand = original.player_states[player_idx].get_sorted_hand()
                indices = request.card_indices
                if len(set(indices)) != len(indices) or any(
                    i < 0 or i >= len(hand) for i in indices
                ):
                    raise HTTPException(400, "Invalid card indices.")
                cards = [hand[i] for i in indices]
                candidate.next_turn(player_idx, set(cards))
                if candidate.state.play_state == PlayState.WISH:
                    candidate.select_wish(
                        player_idx,
                        candidate.players[player_idx].get_wish(candidate.state)
                        if session.player_kinds[player_idx] != PlayerKind.HUMAN
                        else request.argument,
                    )
            else:
                raise HTTPException(400, "Unknown action.")
        except InvalidPlayError as error:
            raise HTTPException(400, str(error)) from error
        session.game.state = candidate.state
        kind = action
        if cards:
            combo = Combination.from_cards(cards, original.current_combination)
            kind = (
                "bomb"
                if combo and combo.combination_type in BOMBS
                else next(
                    (
                        name
                        for card, name in (
                            (DRAGON, "dragon"),
                            (PHOENIX, "phoenix"),
                            (DOG, "dog"),
                            (MAH_JONG, "bird"),
                        )
                        if card in cards
                    ),
                    "play",
                )
            )
        self._event(session, kind, player_idx, cards)
        state = session.game.state
        if (
            state.play_state == PlayState.DRAGON
            and original.play_state != PlayState.DRAGON
        ):
            self._event(session, "dragon_choice", state.decision_player_idx)
        if any(
            len(new.card_stack) > len(old.card_stack)
            for old, new in zip(original.player_states, state.player_states)
        ):
            recipient = next(
                i
                for i, (old, new) in enumerate(
                    zip(original.player_states, state.player_states)
                )
                if len(new.card_stack) > len(old.card_stack)
            )
            self._event(session, "collect", recipient)
        if state.play_state == PlayState.ROUND_END and not state.round_scored:
            before_scores = state.scores[:]
            session.game.end_round_scoring()
            session.last_round_scores = [
                new - old for old, new in zip(before_scores, state.scores)
            ]
            self._event(session, "round_end", state.player_rankings[0])
        self._setup_bots(session)
        if (
            original.play_state == PlayState.GRAND_TICHU
            and state.play_state == PlayState.PUSH
        ):
            self._event(session, "deal", None)

    def _advance_bot(self, session: GameSession):
        """Advance at most one timed bot action so humans can see and interrupt plays.

        Parameters:
            session: Active game session.
        """
        if time.time() < session.next_bot_at:
            return
        game = session.game
        state = game.state
        if session.phase in ("dragon", "wish"):
            seat = state.decision_player_idx
            if session.player_kinds[seat] != PlayerKind.HUMAN:
                player = game.players[seat]
                argument = (
                    player.get_dragon_recipient(state)
                    if session.phase == "dragon"
                    else player.get_wish(state)
                )
                self._apply_action(
                    session,
                    seat,
                    PlayActionRequest(action=session.phase, argument=argument),
                )
            return
        if session.phase != "play":
            return
        seat = state.current_player_idx
        if session.player_kinds[seat] == PlayerKind.HUMAN:
            return
        hand = state.player_states[seat].get_sorted_hand()
        play = game.players[seat].get_card_play(state)
        if isinstance(play, str):
            self._apply_action(session, seat, PlayActionRequest(action=play))
        else:
            cards, argument = play
            self._apply_action(
                session,
                seat,
                PlayActionRequest(
                    action="play",
                    card_indices=[hand.index(card) for card in cards],
                    argument=argument,
                ),
            )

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
        with self.store.transaction(game_id) as session:
            session = self._get_session(game_id, player_idx, session)
            self._advance_bot(session)
            state = session.game.state
            options = self._options(session, player_idx)
            open_seats = self._open_human_seats(session)
            current = (
                next(
                    (
                        entry
                        for entry in reversed(state.play_log)
                        if not isinstance(entry[1], str)
                    ),
                    None,
                )
                if state.current_combination
                else None
            )
            return GameStateResponse(
                game_id=game_id,
                player_idx=player_idx,
                host_player_idx=session.host_player_idx,
                player_kinds=session.player_kinds,
                human_seats=[
                    i
                    for i, kind in enumerate(session.player_kinds)
                    if kind == PlayerKind.HUMAN
                ],
                occupied_human_seats=sorted(session.claimed_human_seats),
                open_human_seats=len(open_seats),
                activation_code=session.activation_code
                if open_seats and session.phase == "lobby"
                else None,
                can_start=session.phase == "lobby"
                and player_idx == session.host_player_idx
                and not open_seats,
                scores=state.scores,
                current_round=state.current_round,
                current_player_idx=state.current_player_idx,
                winning_player_idx=state.winning_player_idx,
                current_wish=state.current_wish,
                current_combination=str(state.current_combination)
                if state.current_combination
                else None,
                current_play_player_idx=current[0] if current else None,
                current_play_cards=[
                    self._serialize_card(c)
                    for c in sorted(
                        current[1][0], key=lambda c: (c.value, c.color.value)
                    )
                ]
                if current
                else [],
                card_stack_count=len(state.card_stack),
                player_rankings=state.player_rankings,
                phase=session.phase,
                players=[
                    VisiblePlayerState(
                        player_idx=i,
                        hand_count=len(ps.hand),
                        card_stack_count=len(ps.card_stack),
                        has_passed=ps.has_passed,
                        tichu_called=ps.tichu_called,
                        grand_tichu_called=ps.grand_tichu_called,
                        hand=[self._serialize_card(c) for c in ps.get_sorted_hand()]
                        if i == player_idx
                        else None,
                    )
                    for i, ps in enumerate(state.player_states)
                ],
                your_possible_actions=self._actions(session, player_idx),
                your_possible_plays=list(dict.fromkeys(ids for ids, _ in options)),
                play_interpretations=[
                    {"indices": ids, "value": combo.value, "label": str(combo)}
                    for ids, combo in options
                ],
                revision=session.revision,
                events=session.events,
                dragon_winner=session.dragon_winner,
                ready_players=sorted(
                    session.game.state.grand_decisions
                    if session.phase == "grand"
                    else session.game.state.exchanges
                ),
                last_round_scores=session.last_round_scores,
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
