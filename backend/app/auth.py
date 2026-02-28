from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
import os

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer


@dataclass
class AuthenticatedPlayer:
    """Authenticated player identity extracted from a bearer token.

    Parameters:
        game_id: Game identifier bound to token.
        player_idx: Player seat bound to token.
    Returns:
        None.
    Exceptions raised:
        None.
    """

    game_id: str
    player_idx: int


class TokenService:
    """JWT token service for game/player scoped access tokens.

    Parameters:
        secret_key: Symmetric key used to sign and verify JWTs.
        algorithm: JWT signing algorithm.
        expires_minutes: Access token lifetime in minutes.
    Returns:
        None.
    Exceptions raised:
        None.
    """

    def __init__(
        self,
        secret_key: str,
        algorithm: str = "HS256",
        expires_minutes: int = 60 * 12,
    ) -> None:
        """Create a token service instance.

        Parameters:
            secret_key: Symmetric key used to sign and verify JWTs.
            algorithm: JWT signing algorithm.
            expires_minutes: Access token lifetime in minutes.
        Returns:
            None.
        Exceptions raised:
            None.
        """

        self.secret_key = secret_key
        self.algorithm = algorithm
        self.expires_minutes = expires_minutes

    def create_access_token(self, game_id: str, player_idx: int) -> str:
        """Create a signed player-scoped access token.

        Parameters:
            game_id: Game identifier to encode.
            player_idx: Player seat index to encode.
        Returns:
            str: Signed JWT string.
        Exceptions raised:
            None.
        """

        expires_at = datetime.now(UTC) + timedelta(minutes=self.expires_minutes)
        payload = {
            "sub": "tichu-player",
            "game_id": game_id,
            "player_idx": player_idx,
            "exp": expires_at,
            "iat": datetime.now(UTC),
        }
        return jwt.encode(payload, self.secret_key, algorithm=self.algorithm)

    def parse_access_token(self, token: str) -> AuthenticatedPlayer:
        """Parse and validate an access token.

        Parameters:
            token: Bearer token.
        Returns:
            AuthenticatedPlayer: Parsed identity.
        Exceptions raised:
            HTTPException: If token is invalid or expired.
        """

        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
        except jwt.InvalidTokenError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired token.",
            ) from exc
        game_id = payload.get("game_id")
        player_idx = payload.get("player_idx")
        if not isinstance(game_id, str) or not isinstance(player_idx, int):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token payload is invalid.",
            )
        return AuthenticatedPlayer(game_id=game_id, player_idx=player_idx)


def get_token_service() -> TokenService:
    """Build the singleton token service from environment configuration.

    Parameters:
        None.
    Returns:
        TokenService: Configured token service.
    Exceptions raised:
        RuntimeError: If required secret key is missing.
    """

    secret_key = os.getenv("TICHU_JWT_SECRET", "")
    if not secret_key:
        raise RuntimeError("TICHU_JWT_SECRET environment variable must be set.")
    return TokenService(secret_key=secret_key)


bearer_scheme = HTTPBearer(auto_error=False)


def require_authenticated_player(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    token_service: TokenService = Depends(get_token_service),
) -> AuthenticatedPlayer:
    """FastAPI dependency that enforces bearer authentication.

    Parameters:
        credentials: Authorization header credentials.
        token_service: Token service dependency.
    Returns:
        AuthenticatedPlayer: Parsed authenticated player identity.
    Exceptions raised:
        HTTPException: If no valid token is provided.
    """

    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token.",
        )
    return token_service.parse_access_token(credentials.credentials)
