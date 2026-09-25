"""Memory and Redis repositories with atomic session updates."""

from contextlib import contextmanager
import os
from threading import RLock

from fastapi import HTTPException
from redis import Redis
from redis.exceptions import WatchError
from app.session_codec import dumps, loads


class MemoryStore:
    """Retain local development sessions for the lifetime of one process."""

    def __init__(self):
        """Initialize empty storage and a process-local transaction lock."""
        self.sessions = {}
        self.lock = RLock()

    def create(self, session):
        """Save a new session.

        Parameters:
            session: Newly created game.
        """
        with self.lock:
            self.sessions[session.game_id] = session

    def find_invitation(self, code):
        """Resolve an invitation.

        Parameters:
            code: Invitation token.
        Returns:
            Matching game ID or None.
        """
        with self.lock:
            return next(
                (
                    s.game_id
                    for s in self.sessions.values()
                    if s.activation_code == code
                ),
                None,
            )

    @contextmanager
    def transaction(self, game_id):
        """Lock a session while applying a request.

        Parameters:
            game_id: Requested game ID.
        Yields:
            Live session or None.
        """
        with self.lock:
            yield self.sessions.get(game_id)

    def ping(self):
        """Return storage readiness.

        Returns:
            True for available in-process storage.
        """
        return True


class RedisStore:
    """Persist sessions across processes with optimistic per-game transactions."""

    def __init__(self, client, prefix="tichu:"):
        """Configure the repository.

        Parameters:
            client: Redis-compatible client.
            prefix: Key namespace separating applications.
        """
        self.client = client
        self.prefix = prefix

    def create(self, session):
        """Atomically save the game and invitation index.

        Parameters:
            session: New game session.
        Raises:
            RedisError: Persistence is unavailable.
        """
        with self.client.pipeline() as pipe:
            pipe.set(self.prefix + "game:" + session.game_id, dumps(session))
            pipe.set(self.prefix + "invite:" + session.activation_code, session.game_id)
            pipe.execute()

    def find_invitation(self, code):
        """Resolve a persisted invitation.

        Parameters:
            code: Invitation token.
        Returns:
            Game ID or None.
        Raises:
            RedisError: Storage is unavailable.
        """
        result = self.client.get(self.prefix + "invite:" + code)
        return result.decode() if isinstance(result, bytes) else result

    @contextmanager
    def transaction(self, game_id):
        """Load fresh state and commit only if no concurrent request changed it.

        Parameters:
            game_id: Requested game ID.
        Yields:
            Independent session or None.
        Raises:
            HTTPException: A concurrent update requires refreshing and retrying.
            RedisError: Persistence is unavailable.
        """
        key = self.prefix + "game:" + game_id
        try:
            with self.client.pipeline() as pipe:
                pipe.watch(key)
                payload = pipe.get(key)
                session = loads(payload) if payload else None
                yield session
                if session is not None:
                    updated = dumps(session)
                    original = (
                        payload.decode() if isinstance(payload, bytes) else payload
                    )
                    if updated != original:
                        pipe.multi()
                        pipe.set(key, updated)
                        pipe.execute()
        except WatchError as error:
            raise HTTPException(
                409, "Game changed concurrently. Refresh and retry."
            ) from error

    def ping(self):
        """Check the Redis connection.

        Returns:
            True when Redis responds.
        Raises:
            RedisError: Storage is unavailable.
        """
        return self.client.ping()


def configured_store():
    """Build storage from environment, defaulting to local memory.

    Returns:
        Configured session repository.
    Raises:
        ValueError: Storage mode or required Redis URL is invalid.
    """
    mode = os.getenv("TICHU_STORAGE", "memory")
    if mode == "memory":
        return MemoryStore()
    if mode != "redis":
        raise ValueError("TICHU_STORAGE must be memory or redis")
    url = os.environ.get("TICHU_REDIS_URL")
    if not url:
        raise ValueError("TICHU_REDIS_URL is required for Redis storage")
    return RedisStore(
        Redis.from_url(url, socket_connect_timeout=3, socket_timeout=3),
        os.getenv("TICHU_REDIS_PREFIX", "tichu:"),
    )
