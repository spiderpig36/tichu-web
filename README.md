# Tichu · The Garden

A playable four-seat Tichu game with a FastAPI rules server and a Three.js WebGL frontend. The table, cards, opponents' hidden hands and special-card effects are rendered in 3D. The garden is authored in Blender; creature models use reproducible geometry and animation definitions with optional Blender copies.

## Play locally

The easiest way to start both services is to run this from `tichu-web/`:

```sh
make dev
```

Open `http://localhost:5173`. Press **Ctrl+C** in that terminal to stop both services.
The launcher installs missing dependencies on first use, creates `.env` with a random
signing key if absent, and leaves existing configuration intact. It uses the sibling
engine source directly, so no package reinstall is needed after engine edits.
Frontend changes update automatically; backend and engine edits restart the backend.
By default games are in memory, so backend restarts clear active games. Enable Redis below to retain them.
If a port is already occupied, the launcher reports it instead of starting a second server.

For separate terminals, use the commands below.

Run the backend from `backend/`:

```sh
uv sync
PYTHONPATH=../../tichu/src uv run --env-file ../.env uvicorn app.main:app --host 0.0.0.0 --port 8000
```

The `.env` file must define a private `TICHU_JWT_SECRET`. The existing `.env.example` describes the configuration. Keep the signing key private and stable across restarts.

Run the frontend from `frontend/`:

```sh
npm ci
npm run dev
```

Open `http://localhost:5173`. Create a table, choose friends or computer players, copy its invitation link and wait for every human seat to join. Only the host can start.

For friends on the same network, open the **Network** address printed by Vite before creating/copying the invitation. A `localhost` link refers to each visitor's own computer and cannot reach your table from another device. Internet play requires hosting the frontend and Python backend at a reachable address; this implementation has not been publicly deployed.

Each browser tab stores its own seat credentials in session storage. Reloading reconnects that tab. Separate tabs can claim separate seats for local testing. Exiting a table clears the local session, cards, animations and camera. It does not release or transfer the occupied seat on the server.

## Controls and game flow

- Choose Grand Tichu with only eight cards visible, then receive the remaining six.
- Exchange three distinct cards by selecting them in this order: left opponent, partner, right opponent. The server waits for all four submissions before exchanging them.
- Tap 3D cards to select them. **Play selected** becomes available only when the server considers that exact selection legal. Swipe upward to play, or press Enter.
- Pass with the button or P. Passing is disallowed when leading an empty table or when the Mah Jong wish must be fulfilled.
- Call Tichu before playing your first card, including before your ordinary turn.
- Choose a rank or no wish when playing the Mah Jong, including inside a straight.
- Phoenix automatically uses the strongest valid interpretation of your selected cards.
- Choose an opponent to receive a Dragon trick only after that trick is won.
- Bombs can interrupt another player's turn. Four-of-a-kind and straight bombs use their own strength ordering.
- **Look around** enables orbit and zoom; **↺** or Escape restores the seated view.
- **Keyboard hand** offers labeled selection buttons as an alternative to pointer picking.
- The current combination, its rank, the player who played it, turn, wish and team scores are displayed above the table.

Dragon, Phoenix, Dog and Mah Jong plays trigger their corresponding 3D creature effects; bombs trigger an expanding particle explosion. Public event IDs prevent polling from replaying the same effect repeatedly. Opponent hands remain face down and are not included in API responses.

## Computer players

The web app uses the engine’s lightweight strategies while MiniMax remains experimental:

- **Casual** calls the engine’s `RandomPlayer.get_card_play()` directly. The adapter converts its chosen cards into hand indices and validates the same move; it does not select a replacement.
- **Strategic** calls the engine’s `GreedyPlayer.get_card_play()`. It prefers the combination that sheds the most cards, breaking ties in favor of a lower value. This is a greedy heuristic, not MiniMax.

New strategic seats use API kind `greedy`. The legacy API kind `minimax` also maps to the engine GreedyPlayer for compatibility. Existing player classes are reused for setup decisions. The web adapter validates returned moves. An invalid engine proposal is reported instead of silently replaced. Both strategies choose their moves in the engine; the web adapter handles timing, transport and validation. Bots wait briefly between turns to make their plays visible and allow human bomb interruptions.

## Architecture and limits

- `backend/app/game_manager.py`: authoritative lobby and round lifecycle; ordered exchanges; turn, wish, Dragon and scoring decisions; private snapshots; public animation events.
- The `tichu` engine owns combination classification, legal moves, action availability, decision phases, exchanges, trick resolution and scoring. The backend translates HTTP requests into engine methods and publishes private snapshots and animation events.
- `frontend/src/appController.ts`: invitations, polling, decisions, selection and UI.
- `frontend/src/rendering/tableRenderer.ts`: persistent WebGL renderer, asset loading, picking, cards, camera and effects.
- State updates use short HTTP polling intervals and server locking. Optional revision checks reject stale play submissions.
- Sessions use configurable memory or Redis storage. Memory mode needs one worker; Redis supports shared state across backend workers and replicas.
- The original `tichu` project is a separate educational library. Only explicitly approved fixes have been made there; additional original-engine changes require approval.

## Blender assets

`assets/garden-detailed.blend` is the editable garden: pond, lotus flowers, arched bridge, golden tiled pavilion with painted brackets and lattice screens, wooden table, benches, white and lilac flowering shrubs, branching trees with individual leaves, a crimson maple, willows, lanterns and an open stone moon gate. A narrow curved flagstone walk connects the gate to the table terrace; a strip of bank separates the pond from that terrace. The supplied garden photographs guide the architecture and planting. The creature GLBs in `frontend/public/models/` are generated from `assets/build_specials.mjs`. The existing creature `.blend` files are earlier editable snapshots; regenerate them with `assets/build_specials.py` in a working Blender runtime to match the latest GLBs.

Regenerate the creatures without a graphics context using `node assets/build_specials.mjs` (requires `npm ci` in `frontend`). To also regenerate editable Blender copies, ensure Node.js is on PATH and use a working Blender installation:

```sh
blender --background --python assets/build_garden.py
blender --background --python assets/build_specials.py
blender --background --python assets/export_web.py
```

The final step groups meshes by material and parent to reduce browser draw calls while preserving articulated parts. The scripts share geometry helpers in `assets/garden_geometry.py` and garden details in `assets/garden_details.py`. Each creature includes a looping `CreatureLoop` clip, played with a Three.js AnimationMixer. Their colors and silhouettes follow the special-card artwork: emerald dragon with yellow belly and white whiskers, multicolored phoenix, turquoise guardian dog with a white mane, and green Mah Jong bird with a red head.

On this machine, Blender 5.2.1 crashed during Metal initialization. The assets were generated using an isolated official Blender 3.6.23 runtime with `--gpu-backend opengl`; the installed application was not changed. A render is saved as `assets/garden-detailed-preview.png`.

The 56 scanned card faces and card back are local PNGs. Their original source and attribution are documented in `assets/CARD_ATTRIBUTION.md`. No explicit image reuse license was found at the source; the images are not claimed as original or freely licensed artwork.

## Original garden music

**♫ Music** starts *Moon Gate*, an original 80-second stereo composition. **♫ Mute** stops playback; the volume slider remembers its setting. Music starts only after a click, and continues across lobby/table UI updates. Web Audio loops the decoded buffer without adding a playback gap.

The track uses synthesized plucked strings inspired by guzheng, pipa and guqin, with pentatonic melodies, pitch inflections, tremolo and light stereo ambience. It contains no sampled recordings or borrowed melodies. It is an interpretation of those timbres, not a recording of acoustic instruments.

`frontend/public/audio/moon-gate.mp3` is ready to play. Regenerate using Python with NumPy and FFmpeg on PATH:

```sh
python assets/compose_music.py
```

## Verification

From the project root:

```sh
PYTHONPATH=../tichu/src:backend backend/.venv/bin/python -m unittest discover -s backend/tests -v
npm --prefix frontend run build
```

The web tests cover HTTP authorization, hand redaction, invitation capacity, eight-card Grand Tichu decisions, simultaneous recipient-ordered exchange, wishes, Dog, Dragon settlement, bomb interruption, Phoenix substitutions and stale actions. Three complete seeded rounds were additionally simulated and checked for point conservation. After connecting the real RandomPlayer, three further rounds completed using its actual get_card_play decisions.

The sibling `tichu` engine and combination tests, including approved regression cases, pass: 228 tests. See `assets/ENGINE_NOTES.md` for the approval scope and remaining observations.

## Special-card sounds

Original synthesized cues accompany Dragon (growl), Phoenix (rising shimmer), Dog (double bark), and Mah Jong (chirps). Every special card in a played combination is detected, including a straight containing both Phoenix and Mah Jong. Existing event IDs prevent replay during polling, and joining a table skips historical cues. **Sounds on/off** controls effects independently of music and remembers the preference. Audio unlocks after an initial click or key press; leaving a table stops active cues. Regenerate the four local WAV files with `python3 assets/compose_card_sounds.py` (standard library only).

## Scenery beyond the garden

The garden, table, pond and pavilion always remain visible. **Background** changes only the scenery outside the walls: Open sky, Mountain, or Cityscape. Your choice is saved locally, and changing it preserves the camera and game state. A visible sun supplies directional light in every view.

The open front boundary is closed by a rock formation joining both side walls. A waterfall runs down its face into a curved stream feeding the pond. The water surfaces are authored in Blender; animated highlights and downstream ripples are added by `frontend/src/gardenAtmosphere.ts`.

`assets/garden-detailed.blend` contains the permanent garden. `assets/mountain.blend` and `assets/cityscape.blend` contain distant scenery only. Regenerate the garden with `assets/build_garden.py` and the distant models with `assets/build_backgrounds.py`. `assets/garden_waterfall.py` defines the rocks and watercourse.

Render previews of the combined garden and scenery with `blender --background --python assets/render_background_previews.py`.


## Game storage

`make dev` defaults to `TICHU_STORAGE=memory`. This needs no database and is
intended for one backend process. To persist games locally:

```sh
docker compose up -d redis
```

Set `TICHU_STORAGE=redis` and `TICHU_REDIS_URL=redis://127.0.0.1:6379/0` in
`.env`, then run `make dev`. `TICHU_REDIS_PREFIX` (default `tichu:`) isolates
independent installations sharing a database. Switching storage does not migrate
already running memory games. Unknown storage modes fail instead of silently
falling back to memory.

`make docker-rebuild` starts frontend, backend and Redis; Docker defaults to Redis
independently of the local storage setting. Set `TICHU_DOCKER_STORAGE=memory` to
opt out. Redis uses a named volume and append-only persistence with an every-second
fsync. `docker compose down` keeps data; `docker compose down -v` deletes it.
A hard host failure can lose approximately the last second of writes. Back up the
Redis volume; this single Redis instance is not a high-availability deployment.
The local Redis port is bound only to loopback. Use an authenticated `rediss://`
endpoint when connecting across an untrusted network.

The adapter stores versioned JSON for the entire session: engine state, hands,
exchanges, pending wishes/Dragon choices, strategies, shuffle state, invitations,
public events and bot deadlines. No Python pickle or arbitrary type imports are
used. Games have no expiry yet. Engine schema changes may require a storage
migration; keep compatible images during rolling updates. Existing sessions
continue after backend restarts if the JWT signing secret remains unchanged;
player tokens still expire after 12 hours and require their existing browser
session. Persistence does not add account-based recovery or extend tokens.

Every Redis mutation uses an optimistic transaction per game. Concurrent changes
return HTTP 409 for the losing request; refresh before retrying the action. Polls
load fresh state and can advance bots, so all backend replicas see the same game.
Redis outages return HTTP 503, with no memory fallback. `/health` is liveness;
`/ready` verifies storage connectivity. JWT secrets are runtime configuration,
not embedded in the image.

Run backend checks with `cd backend && uv sync --group dev && uv run pytest`.
Storage tests use an isolated Redis-compatible fake by default. Set
`TICHU_TEST_REDIS_URL=redis://127.0.0.1:6379/15` to additionally run against a real
Redis instance; tests use unique key prefixes and remove only their own keys.

## Kubernetes

Kubernetes manifests, secrets provisioning, persistent Redis, ingress, and cluster
configuration are maintained in the private
[infrastructure repository](https://github.com/spiderpig36/infrastructure).
Render Tichu from that repository with
`kubectl kustomize kubernetes/apps/tichu`. Dockerfiles and image-building
workflows remain here and build independently of the Kubernetes manifests.


## Special-card creature presentation

Special creatures render on a transparent, pointer-transparent foreground canvas
above the table labels. The main garden keeps its original renderer. The dragon
has a continuous tapered body with two animated morph targets; its scale rings,
limbs and detailed head follow the same travelling wave. Its original synthesized
roar now includes a descending low growl and a 27 Hz rumble, with a bounded peak
and faded ends. Bass reproduction depends on the playback speakers.

The Mah Jong bird folds its wings, walks between three corn kernels on the
table, and eats one at each stop. Its animation lasts about five seconds. Special
creatures disappear with a quick 180 ms opacity fade while retaining their size. Player labels hide during
look-around mode and return with the seated camera. Dragon claws are vermilion red. The guardian dog walks from the acting
player's side toward their opposite partner and lowers its carried stick at the
end. Phoenix feather shafts, eye highlights, claws, layered feathers, dragon
antlers and whiskers, and the dog's mane provide additional small details. Local
seat rotation determines the dog route for every viewer. Leaving the table clears
creatures, corn, animation mixers and active sounds.


Confirmed Tichu calls display a large, queued announcement naming the caller and
showing the 100-point stake. Grand Tichu uses a red-and-gold banner, a two-strike
gong and the 200-point stake. Opponent badges retain the call highlight until
the round ends. Calls from humans and bots use public events; polling does not
repeat announcements, and reconnecting does not replay old calls. The synthesized
gong respects the existing effects mute setting and browser audio unlock rules.
Leaving a table cancels queued announcements and sounds.

## Automatic production deployment

Pushing to `main` runs `.github/workflows/deploy.yml`: backend tests, frontend
type checks, Linux AMD64 image builds, and deployment to
<https://tichu.nic-dorner.ch>. Pull requests test and build without deploying.
The workflow checks out the engine commit pinned in `.github/engine-revision`.
Pushing engine changes to `spiderpig36/tichu` automatically advances that file
and triggers this build; no manual dependency update is required.

Images are published to the public GHCR packages `spiderpig36/tichu-backend`
and `spiderpig36/tichu-frontend`. Once both images build successfully, CI advances
their `stable` tags. The cluster's Argo CD Image Updater watches those tags and
records exact image digests in the private infrastructure repository. Argo CD
then performs the rollout. This repo's workflow only publishes images and has
no infrastructure repository access. Actions reports publication status; rollout
health is shown in Argo CD. Cluster configuration and workflow generation are
maintained in the infrastructure repository.
