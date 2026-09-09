from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class PlayerKind(str, Enum):
    """Supported player implementations for a game seat.

    Parameters:
        None.
    Returns:
        None.
    Exceptions raised:
        None.
    """

    HUMAN = "human"
    RANDOM = "random"
    GREEDY = "greedy"
    MINIMAX = "minimax"


class CreateGameRequest(BaseModel):
    """Request body for creating a new Tichu game.

    Parameters:
        player_kinds: Exactly four player kinds in seat order 0-3.
        seed: Optional random seed for deterministic dealing.
    Returns:
        None.
    Exceptions raised:
        ValidationError: If input does not satisfy schema constraints.
    """

    player_kinds: list[PlayerKind] = Field(min_length=4, max_length=4)
    seed: int | None = None


class CreateGameResponse(BaseModel):
    """Response payload after game creation.

    Parameters:
        game_id: Unique identifier of the created game.
        player_idx: Seat assigned to the creating player.
        access_token: Bearer token for the creating player.
        token_type: Token type string.
        activation_code: Shared activation code used by additional players to join.
        open_human_seats: Number of unclaimed human seats.
    Returns:
        None.
    Exceptions raised:
        None.
    """

    game_id: str
    player_idx: int
    access_token: str
    token_type: Literal["bearer"]
    activation_code: str | None
    open_human_seats: int


class JoinGameRequest(BaseModel):
    """Request payload for joining a lobby by activation code.

    Parameters:
        activation_code: Shared activation code.
    Returns:
        None.
    Exceptions raised:
        ValidationError: If schema constraints are not met.
    """

    activation_code: str


class JoinGameResponse(BaseModel):
    """Response payload after joining a lobby.

    Parameters:
        game_id: Game identifier.
        player_idx: Claimed player seat.
        access_token: Bearer token for API requests.
        token_type: Token type string.
    Returns:
        None.
    Exceptions raised:
        None.
    """

    game_id: str
    player_idx: int
    access_token: str
    token_type: Literal["bearer"]


class CardDTO(BaseModel):
    """Serializable card representation.

    Parameters:
        color: Card color identifier.
        value: Card numeric value.
        label: Human readable card text.
    Returns:
        None.
    Exceptions raised:
        None.
    """

    color: str
    value: int
    label: str


class VisiblePlayerState(BaseModel):
    """Player state visible through the API.

    Parameters:
        player_idx: Seat index.
        hand_count: Number of cards in hand.
        card_stack_count: Number of captured cards.
        has_passed: Whether the player has passed in current trick.
        tichu_called: Whether the player called Tichu.
        grand_tichu_called: Whether the player called Grand Tichu.
        hand: Full hand cards if and only if requesting authenticated player owns this seat.
    Returns:
        None.
    Exceptions raised:
        None.
    """

    player_idx: int
    hand_count: int
    card_stack_count: int
    has_passed: bool
    tichu_called: bool
    grand_tichu_called: bool
    hand: list[CardDTO] | None = None


class GameStateResponse(BaseModel):
    """Game and player state payload returned to authenticated clients.

    Parameters:
        game_id: Game identifier.
        player_idx: Authenticated player seat.
        host_player_idx: Host seat index.
        player_kinds: Seat configuration.
        human_seats: Human seat indices.
        occupied_human_seats: Claimed human seat indices.
        open_human_seats: Number of unclaimed human seats.
        activation_code: Lobby activation code while game has open human seats.
        can_start: Whether authenticated player can start the game.
        scores: Team score array.
        current_round: Current round number.
        current_player_idx: Seat whose turn it is.
        winning_player_idx: Current trick winner seat.
        current_wish: Current Mah Jong wish value.
        current_combination: Current trick combination summary.
        current_play_player_idx: Player index of the currently leading play.
        current_play_cards: Cards in the currently leading play.
        card_stack_count: Number of cards in table stack.
        player_rankings: Finished players in order.
        phase: Current game phase.
        players: Redacted or full per-player states.
        your_possible_actions: Allowed top-level actions for authenticated player.
        your_possible_plays: Play options for authenticated player when it is their turn.
    Returns:
        None.
    Exceptions raised:
        None.
    """

    game_id: str
    player_idx: int
    host_player_idx: int
    player_kinds: list[PlayerKind]
    human_seats: list[int]
    occupied_human_seats: list[int]
    open_human_seats: int
    activation_code: str | None
    can_start: bool
    scores: list[int]
    current_round: int
    current_player_idx: int
    winning_player_idx: int
    current_wish: int | None
    current_combination: str | None
    current_play_player_idx: int | None
    current_play_cards: list[CardDTO]
    card_stack_count: int
    player_rankings: list[int]
    phase: Literal[
        "lobby", "grand", "push", "play", "wish", "dragon", "round_end", "ended"
    ]
    players: list[VisiblePlayerState]
    your_possible_actions: list[str]
    your_possible_plays: list[list[int]]
    play_interpretations: list[dict] = Field(default_factory=list)
    revision: int = 0
    events: list[dict] = Field(default_factory=list)
    dragon_winner: int | None = None
    ready_players: list[int] = Field(default_factory=list)
    last_round_scores: list[int] = Field(default_factory=list)


class PushCardsRequest(BaseModel):
    """Request payload for push phase selection.

    Parameters:
        card_indices: Exactly three hand indices to push.
    Returns:
        None.
    Exceptions raised:
        ValidationError: If index list length differs from three.
    """

    card_indices: list[int] = Field(min_length=3, max_length=3)


class PlayActionRequest(BaseModel):
    """Request payload for gameplay actions.

    Parameters:
        action: Action type.
        card_indices: Hand indices for play action.
        argument: Optional dragon recipient or Mah Jong wish value.
    Returns:
        None.
    Exceptions raised:
        ValidationError: If schema constraints are not met.
    """

    action: Literal[
        "play",
        "pass",
        "tichu",
        "grand_tichu",
        "decline_grand",
        "wish",
        "dragon",
        "next_round",
    ]
    card_indices: list[int] = Field(default_factory=list)
    argument: int | None = None

    revision: int | None = None
