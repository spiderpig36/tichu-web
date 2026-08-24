from __future__ import annotations

from dataclasses import dataclass, field
import secrets
from threading import RLock
from uuid import uuid4

from fastapi import HTTPException, status

from tichu import HAND_SIZE, NUM_PLAYERS
from tichu.card import Card
from tichu.combination import Combination
from tichu.players.human_player import HumanPlayer
from tichu.players.minimax_player import MiniMaxPlayer
from tichu.players.player import Player
from tichu.players.random_player import RandomPlayer
from tichu.states.player_state import PlayerState
from tichu.tichu import InvalidPlayError, Tichu

from app.models import (
    CardDTO,
    CreateGameRequest,
    GameStateResponse,
    JoinGameRequest,
    PlayerKind,
    PlayActionRequest,
    VisiblePlayerState,
)


class ApiHumanPlayer(HumanPlayer):
    """Non-interactive human player implementation for API-managed games.

    Parameters:
        name: Display name of the player.
    Returns:
        None.
    Exceptions raised:
        None.
    """

    def get_card_play(self, game_state):
        """Disallow direct engine card input for API human players.

        Parameters:
            game_state: Current game state.
        Returns:
            None.
        Exceptions raised:
            RuntimeError: Always, because API receives moves through endpoints.
        """

        raise RuntimeError("API human players must play through HTTP endpoints.")

    def get_grand_tichu_play(self, game_state):
        """Decline grand tichu automatically for API human players.

        Parameters:
            game_state: Current game state.
        Returns:
            str: Always returns "pass".
        Exceptions raised:
            None.
        """

        return "pass"

    def get_push_play(self, game_state):
        """Disallow direct engine push input for API human players.

        Parameters:
            game_state: Current game state.
        Returns:
            None.
        Exceptions raised:
            RuntimeError: Always, because API receives pushes through endpoints.
        """

        raise RuntimeError("API human players must push through HTTP endpoints.")


@dataclass
class GameSession:
    """In-memory session object holding one active game state.

    Parameters:
        game_id: Unique game identifier.
        game: Engine game instance.
        player_kinds: Seat configuration.
        phase: Current lifecycle phase.
        host_player_idx: Host seat index.
        activation_code: Lobby activation code.
        claimed_human_seats: Claimed human seats.
    Returns:
        None.
    Exceptions raised:
        None.
    """

    game_id: str
    game: Tichu
    player_kinds: list[PlayerKind]
    phase: str = "lobby"
    host_player_idx: int = 0
    activation_code: str | None = None
    claimed_human_seats: set[int] = field(default_factory=set)


class GameManager:
    """Thread-safe in-memory orchestration for API game sessions.

    Parameters:
        public_base_url: Public backend URL.
    Returns:
        None.
    Exceptions raised:
        None.
    """

    def __init__(self, public_base_url: str) -> None:
        """Initialize a new game manager.

        Parameters:
            public_base_url: Public backend URL.
        Returns:
            None.
        Exceptions raised:
            None.
        """

        self.public_base_url = public_base_url.rstrip("/")
        self.sessions: dict[str, GameSession] = {}
        self._lock = RLock()

    def create_game(self, request: CreateGameRequest) -> tuple[GameSession, int]:
        """Create a new lobby and claim the first human seat for the creator.

        Parameters:
            request: Game creation request.
        Returns:
            tuple[GameSession, int]: Session and host player index.
        Exceptions raised:
            HTTPException: If no human seat exists in the requested setup.
        """

        with self._lock:
            players = [self._build_player(kind, idx) for idx, kind in enumerate(request.player_kinds)]
            human_seats = [idx for idx, kind in enumerate(request.player_kinds) if kind == PlayerKind.HUMAN]
            if not human_seats:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="At least one human seat is required.",
                )
            host_player_idx = human_seats[0]
            game = Tichu(seed=request.seed)
            game.new_game(players)
            game_id = str(uuid4())
            activation_code = secrets.token_urlsafe(8)
            session = GameSession(
                game_id=game_id,
                game=game,
                player_kinds=list(request.player_kinds),
                phase="lobby",
                host_player_idx=host_player_idx,
                activation_code=activation_code,
                claimed_human_seats={host_player_idx},
            )
            self.sessions[game_id] = session
            return session, host_player_idx

    def join_game(self, request: JoinGameRequest) -> tuple[GameSession, int]:
        """Join a lobby by activation code and claim an open human seat.

        Parameters:
            request: Join request containing activation code.
        Returns:
            tuple[GameSession, int]: Session and claimed player index.
        Exceptions raised:
            HTTPException: If code is invalid, lobby is unavailable, or no seats remain.
        """

        with self._lock:
            session = self._get_session_by_activation_code(request.activation_code)
            if session.phase != "lobby":
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Game has already started.",
                )
            open_seats = self._open_human_seats(session)
            if not open_seats:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="No open human seats available.",
                )
            claimed_idx = open_seats[0]
            session.claimed_human_seats.add(claimed_idx)
            return session, claimed_idx

    def start_game(self, game_id: str, player_idx: int) -> None:
        """Start gameplay from the lobby when all human seats are filled.

        Parameters:
            game_id: Game identifier.
            player_idx: Authenticated player seat.
        Returns:
            None.
        Exceptions raised:
            HTTPException: If lobby preconditions are not met.
        """

        with self._lock:
            session = self._get_session(game_id)
            self._assert_claimed_human_seat(session, player_idx)
            if session.phase != "lobby":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Game is not in lobby phase.",
                )
            if player_idx != session.host_player_idx:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Only the host can start the game.",
                )
            if self._open_human_seats(session):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="All human seats must be filled before starting.",
                )
            session.game.start_new_round()
            session.phase = "push"
            self._apply_bot_setup_and_turns(session)

    def get_state(self, game_id: str, player_idx: int) -> GameStateResponse:
        """Build a redacted state view for an authenticated player.

        Parameters:
            game_id: Game identifier.
            player_idx: Authenticated player seat.
        Returns:
            GameStateResponse: Player-scoped state payload.
        Exceptions raised:
            HTTPException: If game or player is invalid.
        """

        with self._lock:
            session = self._get_session(game_id)
            self._assert_claimed_human_seat(session, player_idx)
            game_state = session.game.state
            players = [
                self._serialize_player_state(idx, player_state, include_hand=idx == player_idx)
                for idx, player_state in enumerate(game_state.player_states)
            ]
            current_play_player_idx, current_play_cards = self._get_current_play(game_state.play_log)
            human_seats = [idx for idx, kind in enumerate(session.player_kinds) if kind == PlayerKind.HUMAN]
            occupied_human_seats = sorted(session.claimed_human_seats)
            open_human_seats = len(human_seats) - len(occupied_human_seats)
            activation_code = session.activation_code if open_human_seats > 0 else None
            return GameStateResponse(
                game_id=game_id,
                player_idx=player_idx,
                host_player_idx=session.host_player_idx,
                player_kinds=session.player_kinds,
                human_seats=human_seats,
                occupied_human_seats=occupied_human_seats,
                open_human_seats=open_human_seats,
                activation_code=activation_code,
                can_start=(
                    session.phase == "lobby"
                    and player_idx == session.host_player_idx
                    and open_human_seats == 0
                ),
                scores=list(game_state.scores),
                current_round=game_state.current_round,
                current_player_idx=game_state.current_player_idx,
                winning_player_idx=game_state.winning_player_idx,
                current_wish=game_state.current_wish,
                current_combination=(
                    str(game_state.current_combination)
                    if game_state.current_combination is not None
                    else None
                ),
                current_play_player_idx=current_play_player_idx,
                current_play_cards=current_play_cards,
                card_stack_count=len(game_state.card_stack),
                player_rankings=list(game_state.player_rankings),
                phase=session.phase,
                players=players,
                your_possible_actions=self._possible_actions(session, player_idx),
                your_possible_plays=self._possible_plays(session, player_idx),
            )

    def _get_current_play(self, play_log) -> tuple[int | None, list[CardDTO]]:
        """Extract the latest non-pass non-tichu play from the play log.

        Parameters:
            play_log: Sequence of logged plays.
        Returns:
            tuple[int | None, list[CardDTO]]: Current play owner and serialized cards.
        Exceptions raised:
            None.
        """

        for player_idx, play in reversed(play_log):
            if play == "pass" or play == "tichu":
                continue
            cards, _ = play
            ordered_cards = sorted(list(cards), key=lambda card: (card.value, card.color.value))
            return player_idx, [self._serialize_card(card) for card in ordered_cards]
        return None, []

    def submit_push(self, game_id: str, player_idx: int, card_indices: list[int]) -> None:
        """Submit push cards for one authenticated human player.

        Parameters:
            game_id: Game identifier.
            player_idx: Authenticated player seat.
            card_indices: Exactly three hand indices to push.
        Returns:
            None.
        Exceptions raised:
            HTTPException: If request is invalid for game phase, seat, or indices.
        """

        with self._lock:
            session = self._get_session(game_id)
            self._assert_claimed_human_seat(session, player_idx)
            if session.phase != "push":
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Push phase is complete.")
            if len(set(card_indices)) != NUM_PLAYERS - 1:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Push requires exactly three distinct card indices.")
            player_state = session.game.state.get_player_state(player_idx)
            if not all(0 <= idx < len(player_state.hand) for idx in card_indices):
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Push card index is out of range.")
            is_push_complete = session.game.push_cards(player_idx, set(card_indices))
            if is_push_complete:
                session.phase = "play"
            self._apply_bot_setup_and_turns(session)

    def submit_play(self, game_id: str, player_idx: int, request: PlayActionRequest) -> None:
        """Submit a gameplay action for one authenticated human player.

        Parameters:
            game_id: Game identifier.
            player_idx: Authenticated player seat.
            request: Play action payload.
        Returns:
            None.
        Exceptions raised:
            HTTPException: If action is invalid for current state.
        """

        with self._lock:
            session = self._get_session(game_id)
            self._assert_claimed_human_seat(session, player_idx)
            if session.phase != "play":
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Game is not in play phase.")
            if session.game.state.current_player_idx != player_idx:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="It is not your turn.")
            try:
                if request.action == "pass":
                    session.game.next_turn(player_idx, "pass")
                elif request.action == "tichu":
                    session.game.next_turn(player_idx, "tichu")
                else:
                    player_state = session.game.state.get_player_state(player_idx)
                    if len(set(request.card_indices)) != len(request.card_indices):
                        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Play card indices must be distinct.")
                    if not request.card_indices:
                        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Play requires one or more card indices.")
                    if not all(0 <= idx < len(player_state.hand) for idx in request.card_indices):
                        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Play card index is out of range.")
                    cards = {player_state.hand[idx] for idx in request.card_indices}
                    session.game.next_turn(player_idx, (cards, request.argument))
            except InvalidPlayError as exc:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
            self._apply_bot_setup_and_turns(session)

    def _apply_bot_setup_and_turns(self, session: GameSession) -> None:
        """Advance bots through push and turn execution until human input is required.

        Parameters:
            session: Active game session.
        Returns:
            None.
        Exceptions raised:
            RuntimeError: If bot repeatedly produces invalid moves.
        """

        if session.phase == "lobby":
            return
        if session.phase == "push":
            for idx, kind in enumerate(session.player_kinds):
                if kind != PlayerKind.HUMAN:
                    player_state = session.game.state.get_player_state(idx)
                    if len(player_state.push_selection) == 0:
                        push_selection = session.game.players[idx].get_push_play(session.game.state)
                        is_push_complete = session.game.push_cards(idx, push_selection)
                        if is_push_complete:
                            session.phase = "play"
                            break
            if session.phase == "push":
                return
        while session.phase == "play":
            if session.game.end_of_round:
                session.game.end_round_scoring()
                if max(session.game.state.scores) >= session.game.goal_score:
                    session.phase = "ended"
                else:
                    session.game.start_new_round()
                    session.phase = "push"
                    self._apply_bot_setup_and_turns(session)
                return
            current_idx = session.game.state.current_player_idx
            current_kind = session.player_kinds[current_idx]
            if current_kind == PlayerKind.HUMAN:
                return
            bot_player = session.game.players[current_idx]
            invalid_attempts = 0
            while True:
                play = bot_player.get_card_play(session.game.state)
                try:
                    session.game.next_turn(current_idx, play)
                    break
                except InvalidPlayError:
                    invalid_attempts += 1
                    if invalid_attempts >= 3:
                        raise RuntimeError("Bot could not produce a valid move.")
                    session.game.next_turn(current_idx, "pass")
                    break

    def _possible_actions(self, session: GameSession, player_idx: int) -> list[str]:
        """Compute currently available high-level actions for a player.

        Parameters:
            session: Active game session.
            player_idx: Player seat index.
        Returns:
            list[str]: Available action identifiers.
        Exceptions raised:
            None.
        """

        if session.phase == "lobby":
            if player_idx == session.host_player_idx and not self._open_human_seats(session):
                return ["start"]
            return []
        if session.phase == "ended":
            return []
        if session.phase == "push":
            if session.player_kinds[player_idx] == PlayerKind.HUMAN:
                return ["push"]
            return []
        if session.game.state.current_player_idx != player_idx:
            return []
        actions = ["play", "pass"]
        player_state = session.game.state.get_player_state(player_idx)
        if len(player_state.hand) == HAND_SIZE and not player_state.tichu_called and not player_state.grand_tichu_called:
            actions.append("tichu")
        return actions

    def _possible_plays(self, session: GameSession, player_idx: int) -> list[list[int]]:
        """Compute playable card index sets for the authenticated player.

        Parameters:
            session: Active game session.
            player_idx: Player seat index.
        Returns:
            list[list[int]]: Play options as index lists.
        Exceptions raised:
            None.
        """

        if session.phase != "play" or session.game.state.current_player_idx != player_idx:
            return []
        player_state = session.game.state.get_player_state(player_idx)
        combos = Combination.possible_plays(
            session.game.state.current_combination,
            player_state.hand,
            session.game.state.current_wish,
        )
        index_sets: list[list[int]] = []
        for combo in combos:
            card_to_indices = self._build_card_to_indices(player_state)
            mapped = [card_to_indices[card].pop(0) for card in combo]
            mapped.sort()
            index_sets.append(mapped)
        normalized = sorted(index_sets)
        deduped: list[list[int]] = []
        previous: list[int] | None = None
        for option in normalized:
            if option != previous:
                deduped.append(option)
            previous = option
        return deduped

    def _build_card_to_indices(self, player_state: PlayerState) -> dict[Card, list[int]]:
        """Create a stable map from card objects to index positions in hand.

        Parameters:
            player_state: Player state whose hand should be indexed.
        Returns:
            dict[Card, list[int]]: Mapping from card object to index list.
        Exceptions raised:
            None.
        """

        mapping: dict[Card, list[int]] = {}
        for idx, card in enumerate(player_state.hand):
            mapping.setdefault(card, []).append(idx)
        return mapping

    def _serialize_player_state(
        self,
        player_idx: int,
        player_state: PlayerState,
        include_hand: bool,
    ) -> VisiblePlayerState:
        """Serialize a player state with optional hand redaction.

        Parameters:
            player_idx: Player seat index.
            player_state: Player state object.
            include_hand: Whether to include full hand card data.
        Returns:
            VisiblePlayerState: API representation.
        Exceptions raised:
            None.
        """

        hand = [self._serialize_card(card) for card in player_state.hand] if include_hand else None
        return VisiblePlayerState(
            player_idx=player_idx,
            hand_count=len(player_state.hand),
            card_stack_count=len(player_state.card_stack),
            has_passed=player_state.has_passed,
            tichu_called=player_state.tichu_called,
            grand_tichu_called=player_state.grand_tichu_called,
            hand=hand,
        )

    def _serialize_card(self, card: Card) -> CardDTO:
        """Serialize one engine card object for API output.

        Parameters:
            card: Card object.
        Returns:
            CardDTO: Serializable card payload.
        Exceptions raised:
            None.
        """

        return CardDTO(color=card.color.name.lower(), value=card.value, label=str(card))

    def _build_player(self, kind: PlayerKind, player_idx: int) -> Player:
        """Instantiate a player implementation for a seat.

        Parameters:
            kind: Requested player kind.
            player_idx: Seat index.
        Returns:
            Player: Player implementation instance.
        Exceptions raised:
            ValueError: If kind is unsupported.
        """

        if kind == PlayerKind.HUMAN:
            return ApiHumanPlayer(name=f"Human {player_idx}")
        if kind == PlayerKind.RANDOM:
            return RandomPlayer(name=f"Random {player_idx}")
        if kind == PlayerKind.MINIMAX:
            return MiniMaxPlayer(name=f"MiniMax {player_idx}")
        raise ValueError(f"Unsupported player kind: {kind}")

    def _get_session(self, game_id: str) -> GameSession:
        """Lookup a game session by identifier.

        Parameters:
            game_id: Game identifier.
        Returns:
            GameSession: Located session.
        Exceptions raised:
            HTTPException: If game is not found.
        """

        session = self.sessions.get(game_id)
        if session is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Game not found.")
        return session

    def _get_session_by_activation_code(self, activation_code: str) -> GameSession:
        """Lookup a lobby session by activation code.

        Parameters:
            activation_code: Activation code.
        Returns:
            GameSession: Located session.
        Exceptions raised:
            HTTPException: If no session matches the activation code.
        """

        for session in self.sessions.values():
            if session.activation_code == activation_code:
                return session
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Activation code is invalid.")

    def _open_human_seats(self, session: GameSession) -> list[int]:
        """Compute open human seat indices for a lobby session.

        Parameters:
            session: Game session.
        Returns:
            list[int]: Open human seat indices in ascending order.
        Exceptions raised:
            None.
        """

        return [
            idx
            for idx, kind in enumerate(session.player_kinds)
            if kind == PlayerKind.HUMAN and idx not in session.claimed_human_seats
        ]

    def _assert_claimed_human_seat(self, session: GameSession, player_idx: int) -> None:
        """Ensure authenticated identity belongs to a claimed human seat.

        Parameters:
            session: Game session.
            player_idx: Seat index.
        Returns:
            None.
        Exceptions raised:
            HTTPException: If seat is out of range, non-human, or not claimed.
        """

        self._assert_valid_player_idx(player_idx)
        if session.player_kinds[player_idx] != PlayerKind.HUMAN:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This seat is not configured as a human player.")
        if player_idx not in session.claimed_human_seats:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This human seat has not joined the lobby.")

    def _assert_valid_player_idx(self, player_idx: int) -> None:
        """Validate seat index bounds.

        Parameters:
            player_idx: Seat index to validate.
        Returns:
            None.
        Exceptions raised:
            HTTPException: If index is out of bounds.
        """

        if not 0 <= player_idx < NUM_PLAYERS:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Player index is out of bounds.")
