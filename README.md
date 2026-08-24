# Tichu Web Application

## Overview

This folder contains:

- A secured FastAPI backend that wraps the existing `tichu` game logic.
- A staged frontend with welcome, create, join, lobby, and gameplay pages.
- A WebGPU 3D game scene rendered with Three.js.
- A docker compose setup to launch both services.

## Flow

1. Welcome page: choose create or join.
2. Create page: select player types and create a lobby.
3. Join page: enter activation code.
4. Lobby page: host can start when all human seats are filled.
5. Game page: 3D scene and playable controls.

## Security behavior

- `POST /games` creates a lobby and returns host bearer token.
- `POST /games/join` claims an open human seat with activation code and returns bearer token.
- `POST /games/{game_id}/start` starts the game from lobby.
- All game state/action endpoints require bearer auth.
- Only the authenticated player's own hand is returned in full; other players only expose counts.
- Browser requests are same-origin through `/api` proxy paths; backend does not allow open CORS.

## Run with Docker Compose

```bash
cd tichu-web
cp .env.example .env
docker compose up --build
```

Frontend: `http://localhost:5173`

Backend: `http://localhost:8000`

In Docker, frontend proxies `/api/*` to backend.

## Run Backend Standalone With uv

```bash
cd tichu-web/backend
cp ../.env.example ../.env
./run_backend.sh
```

You can also use:

```bash
cd tichu-web/backend
set -a
source ../.env
set +a
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## Run Frontend Standalone

```bash
cd tichu-web/frontend
npm install
set -a
source ../.env
set +a
npm run dev
```

Frontend dev URL: `http://localhost:5173`

In local development, Vite proxies `/api/*` to `http://localhost:8000`.
You can change this via `VITE_PROXY_TARGET` in `.env`.
