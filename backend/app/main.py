from __future__ import annotations

from functools import lru_cache
import os

from fastapi import Depends, FastAPI, HTTPException, status

from app.auth import (
    AuthenticatedPlayer,
    TokenService,
    get_token_service,
    require_authenticated_player,
)
from app.game_manager import GameManager
from app.storage import configured_store
from redis.exceptions import RedisError
from fastapi.responses import JSONResponse
from app.models import (
    CreateGameRequest,
    CreateGameResponse,
    JoinGameRequest,
    JoinGameResponse,
    PlayActionRequest,
    PushCardsRequest,
)


@lru_cache
def get_game_manager() -> GameManager:
    """Construct the singleton game manager instance.

    Parameters:
        None.
    Returns:
        GameManager: Manager using the configured session repository.
    Exceptions raised:
        None.
    """

    public_base_url = os.getenv("TICHU_PUBLIC_BASE_URL", "http://localhost:8000")
    return GameManager(public_base_url=public_base_url, store=configured_store())


app = FastAPI(title="Tichu Web API", version="0.2.0")


@app.get("/health")
def health() -> dict[str, str]:
    """Return a basic health status response.

    Parameters:
        None.
    Returns:
        dict[str, str]: Health status payload.
    Exceptions raised:
        None.
    """

    return {"status": "ok"}


@app.post("/games", response_model=CreateGameResponse)
def create_game(
    request: CreateGameRequest,
    manager: GameManager = Depends(get_game_manager),
    token_service: TokenService = Depends(get_token_service),
) -> CreateGameResponse:
    """Create a new game lobby and return host token plus activation code.

    Parameters:
        request: Game creation request body.
        manager: Game manager dependency.
        token_service: Token service dependency.
    Returns:
        CreateGameResponse: Lobby creation payload.
    Exceptions raised:
        HTTPException: If request is invalid.
    """

    session, host_player_idx = manager.create_game(request)
    token = token_service.create_access_token(
        game_id=session.game_id, player_idx=host_player_idx
    )
    open_human_seats = len(
        [
            idx
            for idx, kind in enumerate(session.player_kinds)
            if kind.value == "human" and idx not in session.claimed_human_seats
        ]
    )
    return CreateGameResponse(
        game_id=session.game_id,
        player_idx=host_player_idx,
        access_token=token,
        token_type="bearer",
        activation_code=session.activation_code if open_human_seats > 0 else None,
        open_human_seats=open_human_seats,
    )


@app.post("/games/join", response_model=JoinGameResponse)
def join_game(
    request: JoinGameRequest,
    manager: GameManager = Depends(get_game_manager),
    token_service: TokenService = Depends(get_token_service),
) -> JoinGameResponse:
    """Join a game lobby with an activation code.

    Parameters:
        request: Join game request body.
        manager: Game manager dependency.
        token_service: Token service dependency.
    Returns:
        JoinGameResponse: Player token and seat assignment.
    Exceptions raised:
        HTTPException: If activation code is invalid or lobby is full.
    """

    session, player_idx = manager.join_game(request)
    token = token_service.create_access_token(
        game_id=session.game_id, player_idx=player_idx
    )
    return JoinGameResponse(
        game_id=session.game_id,
        player_idx=player_idx,
        access_token=token,
        token_type="bearer",
    )


@app.post("/games/{game_id}/start")
def start_game(
    game_id: str,
    auth: AuthenticatedPlayer = Depends(require_authenticated_player),
    manager: GameManager = Depends(get_game_manager),
) -> dict[str, str]:
    """Start a lobby game once all human seats are filled.

    Parameters:
        game_id: Game identifier.
        auth: Authenticated identity dependency.
        manager: Game manager dependency.
    Returns:
        dict[str, str]: Operation status payload.
    Exceptions raised:
        HTTPException: If token does not match requested game or lobby preconditions fail.
    """

    if auth.game_id != game_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Token does not belong to this game.",
        )
    manager.start_game(game_id=game_id, player_idx=auth.player_idx)
    return {"status": "ok"}


@app.get("/games/{game_id}/state")
def get_game_state(
    game_id: str,
    auth: AuthenticatedPlayer = Depends(require_authenticated_player),
    manager: GameManager = Depends(get_game_manager),
):
    """Return the authenticated player-specific state view for a game.

    Parameters:
        game_id: Game identifier.
        auth: Authenticated identity dependency.
        manager: Game manager dependency.
    Returns:
        GameStateResponse: State payload for authenticated player.
    Exceptions raised:
        HTTPException: If token does not match requested game.
    """

    if auth.game_id != game_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Token does not belong to this game.",
        )
    return manager.get_state(game_id=game_id, player_idx=auth.player_idx)


@app.post("/games/{game_id}/actions/push")
def push_cards(
    game_id: str,
    request: PushCardsRequest,
    auth: AuthenticatedPlayer = Depends(require_authenticated_player),
    manager: GameManager = Depends(get_game_manager),
) -> dict[str, str]:
    """Submit push card selection for the authenticated player.

    Parameters:
        game_id: Game identifier.
        request: Push selection payload.
        auth: Authenticated identity dependency.
        manager: Game manager dependency.
    Returns:
        dict[str, str]: Operation status payload.
    Exceptions raised:
        HTTPException: If token does not match requested game or request is invalid.
    """

    if auth.game_id != game_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Token does not belong to this game.",
        )
    manager.submit_push(
        game_id=game_id, player_idx=auth.player_idx, card_indices=request.card_indices
    )
    return {"status": "ok"}


@app.post("/games/{game_id}/actions/play")
def play_action(
    game_id: str,
    request: PlayActionRequest,
    auth: AuthenticatedPlayer = Depends(require_authenticated_player),
    manager: GameManager = Depends(get_game_manager),
) -> dict[str, str]:
    """Submit a play action for the authenticated player.

    Parameters:
        game_id: Game identifier.
        request: Play action payload.
        auth: Authenticated identity dependency.
        manager: Game manager dependency.
    Returns:
        dict[str, str]: Operation status payload.
    Exceptions raised:
        HTTPException: If token does not match requested game or request is invalid.
    """

    if auth.game_id != game_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Token does not belong to this game.",
        )
    manager.submit_play(game_id=game_id, player_idx=auth.player_idx, request=request)
    return {"status": "ok"}


@app.exception_handler(RedisError)
async def storage_unavailable(request, error):
    """Return a retryable failure without exposing Redis credentials.

    Parameters:
        request: Failed HTTP request.
        error: Redis connection or command failure.
    Returns:
        Service-unavailable JSON response.
    """
    return JSONResponse(
        status_code=503, content={"detail": "Game storage unavailable. Please retry."}
    )


@app.get("/ready")
def ready(manager: GameManager = Depends(get_game_manager)):
    """Check that the configured storage is reachable.

    Parameters:
        manager: Configured game manager.
    Returns:
        Readiness status.
    Raises:
        RedisError: Redis is unavailable, translated to HTTP 503.
    """
    manager.store.ping()
    return {"status": "ready"}
