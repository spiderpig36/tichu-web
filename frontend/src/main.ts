import "./styles.css";
import * as THREE from "three/webgpu";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

type PlayerKind = "human" | "random" | "minimax";
type Phase = "lobby" | "push" | "play" | "ended";
type View = "welcome" | "create" | "join" | "lobby" | "game";

interface CardDTO {
  color: string;
  value: number;
  label: string;
}

interface VisiblePlayerState {
  player_idx: number;
  hand_count: number;
  card_stack_count: number;
  has_passed: boolean;
  tichu_called: boolean;
  grand_tichu_called: boolean;
  hand: CardDTO[] | null;
}

interface GameState {
  game_id: string;
  player_idx: number;
  host_player_idx: number;
  player_kinds: PlayerKind[];
  human_seats: number[];
  occupied_human_seats: number[];
  open_human_seats: number;
  activation_code: string | null;
  can_start: boolean;
  scores: number[];
  current_round: number;
  current_player_idx: number;
  winning_player_idx: number;
  current_wish: number | null;
  current_combination: string | null;
  card_stack_count: number;
  player_rankings: number[];
  phase: Phase;
  players: VisiblePlayerState[];
  your_possible_actions: string[];
  your_possible_plays: number[][];
}

interface CreateGameResponse {
  game_id: string;
  player_idx: number;
  access_token: string;
  token_type: "bearer";
  activation_code: string | null;
  open_human_seats: number;
}

interface JoinGameResponse {
  game_id: string;
  player_idx: number;
  access_token: string;
  token_type: "bearer";
}

interface SessionData {
  token: string;
  gameId: string;
  playerIdx: number;
}

/**
 * Render a 3D table and current player hand using WebGPU.
 *
 * Parameters:
 *     None.
 * Returns:
 *     None.
 * Exceptions raised:
 *     None.
 */
class TableRenderer {
  private readonly container: HTMLElement;
  private readonly scene: THREE.Scene;
  private readonly camera: THREE.PerspectiveCamera;
  private readonly renderer: THREE.WebGPURenderer;
  private readonly cardGroup: THREE.Group;
  private animationFrameId: number | null = null;

  /**
   * Create the renderer and scene graph.
   *
   * Parameters:
   *     container: Renderer host element.
   * Returns:
   *     None.
   * Exceptions raised:
   *     Error: If browser does not support WebGPU.
   */
  constructor(container: HTMLElement) {
    if (!("gpu" in navigator)) {
      throw new Error("WebGPU is not available in this browser.");
    }
    this.container = container;
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color("#0a1e1b");
    this.camera = new THREE.PerspectiveCamera(50, 1, 0.1, 100);
    this.camera.position.set(0, 8.5, 11.5);
    this.camera.lookAt(0, 0, 0);
    this.renderer = new THREE.WebGPURenderer({ antialias: true, alpha: false });
    this.cardGroup = new THREE.Group();
    this.scene.add(this.cardGroup);
    this.createStaticScene();
    this.container.appendChild(this.renderer.domElement);
    this.resize();
    window.addEventListener("resize", () => this.resize());
    this.animate();
  }

  /**
   * Construct table geometry and lights.
   *
   * Parameters:
   *     None.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  private createStaticScene(): void {
    const ambient = new THREE.AmbientLight(0xffffff, 0.7);
    const key = new THREE.DirectionalLight(0xfff5d8, 1.2);
    key.position.set(6, 12, 5);
    const fill = new THREE.DirectionalLight(0x95ffe0, 0.6);
    fill.position.set(-8, 6, -4);
    const table = new THREE.Mesh(
      new THREE.CylinderGeometry(8, 8, 0.5, 48),
      new THREE.MeshStandardMaterial({ color: 0x21584d, metalness: 0.1, roughness: 0.7 })
    );
    table.position.y = -0.4;
    const felt = new THREE.Mesh(
      new THREE.CylinderGeometry(7.8, 7.8, 0.08, 48),
      new THREE.MeshStandardMaterial({ color: 0x0c3a32, metalness: 0.05, roughness: 0.85 })
    );
    felt.position.y = -0.1;
    this.scene.add(ambient, key, fill, table, felt);
  }

  /**
   * Update dynamic objects from current game state.
   *
   * Parameters:
   *     state: Current authenticated game state.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  update(state: GameState): void {
    this.cardGroup.clear();
    const ownPlayer = state.players.find((player) => player.player_idx === state.player_idx);
    const hand = ownPlayer?.hand ?? [];
    hand.forEach((card, index) => {
      const mesh = this.createCardMesh(card.label, card.color);
      const offset = index - (hand.length - 1) / 2;
      mesh.position.set(offset * 0.9, 0.05, 4.4 - Math.abs(offset) * 0.06);
      mesh.rotation.x = -Math.PI / 2.2;
      mesh.rotation.z = -offset * 0.03;
      this.cardGroup.add(mesh);
    });
    for (let i = 0; i < state.card_stack_count; i += 1) {
      const centerCard = this.createCardMesh("Stack", "special");
      centerCard.position.set((i % 5) * 0.08 - 0.2, 0.02 + i * 0.002, -0.2 + (i % 3) * 0.05);
      centerCard.rotation.x = -Math.PI / 2;
      centerCard.rotation.z = i * 0.03;
      this.cardGroup.add(centerCard);
    }
  }

  /**
   * Create one card mesh with generated card-face texture.
   *
   * Parameters:
   *     label: Card label text.
   *     color: Card color identifier.
   * Returns:
   *     THREE.Mesh: Card mesh.
   * Exceptions raised:
   *     None.
   */
  private createCardMesh(label: string, color: string): THREE.Mesh {
    const texture = this.createCardTexture(label, color);
    const material = new THREE.MeshStandardMaterial({ map: texture, metalness: 0.05, roughness: 0.75 });
    return new THREE.Mesh(new THREE.BoxGeometry(0.72, 0.03, 1.05), material);
  }

  /**
   * Create card-face texture canvas.
   *
   * Parameters:
   *     label: Card label text.
   *     color: Card color identifier.
   * Returns:
   *     THREE.CanvasTexture: Texture object.
   * Exceptions raised:
   *     None.
   */
  private createCardTexture(label: string, color: string): THREE.CanvasTexture {
    const canvas = document.createElement("canvas");
    canvas.width = 360;
    canvas.height = 512;
    const ctx = canvas.getContext("2d");
    if (ctx === null) {
      return new THREE.CanvasTexture(canvas);
    }
    ctx.fillStyle = "#f7f2dd";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = this.getAccentColor(color);
    ctx.fillRect(24, 24, canvas.width - 48, 20);
    ctx.fillRect(24, canvas.height - 44, canvas.width - 48, 20);
    ctx.fillStyle = "#172524";
    ctx.font = "bold 42px Space Grotesk";
    ctx.textAlign = "center";
    ctx.fillText(label, canvas.width / 2, canvas.height / 2);
    const texture = new THREE.CanvasTexture(canvas);
    texture.needsUpdate = true;
    return texture;
  }

  /**
   * Resolve accent color for card type.
   *
   * Parameters:
   *     color: Card color identifier.
   * Returns:
   *     string: CSS color value.
   * Exceptions raised:
   *     None.
   */
  private getAccentColor(color: string): string {
    if (color === "jade") {
      return "#2f8f5b";
    }
    if (color === "swords") {
      return "#3667c9";
    }
    if (color === "pagode") {
      return "#ce4a2d";
    }
    if (color === "star") {
      return "#d4a028";
    }
    return "#7046d4";
  }

  /**
   * Resize renderer to host container.
   *
   * Parameters:
   *     None.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  private resize(): void {
    const width = this.container.clientWidth;
    const height = this.container.clientHeight;
    this.camera.aspect = Math.max(width / Math.max(height, 1), 0.5);
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(width, height);
  }

  /**
   * Run animation loop.
   *
   * Parameters:
   *     None.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  private animate(): void {
    this.animationFrameId = requestAnimationFrame(() => this.animate());
    this.cardGroup.rotation.y += 0.0015;
    this.renderer.render(this.scene, this.camera);
  }

  /**
   * Dispose renderer resources.
   *
   * Parameters:
   *     None.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  dispose(): void {
    if (this.animationFrameId !== null) {
      cancelAnimationFrame(this.animationFrameId);
      this.animationFrameId = null;
    }
    this.renderer.dispose();
  }
}

/**
 * Control staged frontend flow and game interactions.
 *
 * Parameters:
 *     None.
 * Returns:
 *     None.
 * Exceptions raised:
 *     None.
 */
class AppController {
  private readonly root: HTMLElement;
  private view: View = "welcome";
  private session: SessionData | null = null;
  private state: GameState | null = null;
  private statusMessage: string | null = null;
  private pollTimer: number | null = null;
  private renderer: TableRenderer | null = null;
  private selectedHandIndices: Set<number> = new Set();

  /**
   * Initialize controller and restore saved session.
   *
   * Parameters:
   *     root: Root app container.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  constructor(root: HTMLElement) {
    this.root = root;
    this.session = this.readStoredSession();
    if (this.session !== null) {
      this.startPolling();
    }
    this.render();
  }

  /**
   * Read persisted session from local storage.
   *
   * Parameters:
   *     None.
   * Returns:
   *     SessionData | null: Saved session data.
   * Exceptions raised:
   *     None.
   */
  private readStoredSession(): SessionData | null {
    const token = localStorage.getItem("tichu_token");
    const gameId = localStorage.getItem("tichu_game_id");
    const playerIdxRaw = localStorage.getItem("tichu_player_idx");
    if (token === null || gameId === null || playerIdxRaw === null) {
      return null;
    }
    const playerIdx = Number.parseInt(playerIdxRaw, 10);
    if (Number.isNaN(playerIdx)) {
      return null;
    }
    return { token, gameId, playerIdx };
  }

  /**
   * Persist session in local storage.
   *
   * Parameters:
   *     session: Session payload.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  private storeSession(session: SessionData): void {
    localStorage.setItem("tichu_token", session.token);
    localStorage.setItem("tichu_game_id", session.gameId);
    localStorage.setItem("tichu_player_idx", String(session.playerIdx));
  }

  /**
   * Clear session and polling state.
   *
   * Parameters:
   *     None.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  private clearSession(): void {
    if (this.pollTimer !== null) {
      window.clearInterval(this.pollTimer);
      this.pollTimer = null;
    }
    this.session = null;
    this.state = null;
    this.selectedHandIndices.clear();
    localStorage.removeItem("tichu_token");
    localStorage.removeItem("tichu_game_id");
    localStorage.removeItem("tichu_player_idx");
  }

  /**
   * Start periodic state polling.
   *
   * Parameters:
   *     None.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  private startPolling(): void {
    if (this.pollTimer !== null) {
      window.clearInterval(this.pollTimer);
    }
    void this.refreshState();
    this.pollTimer = window.setInterval(() => {
      void this.refreshState();
    }, 1200);
  }

  /**
   * Fetch latest game state and map it to the current page.
   *
   * Parameters:
   *     None.
   * Returns:
   *     Promise<void>: Completion promise.
   * Exceptions raised:
   *     None.
   */
  private async refreshState(): Promise<void> {
    if (this.session === null) {
      return;
    }
    try {
      this.state = await this.apiGet<GameState>(`/games/${this.session.gameId}/state`, this.session.token);
      this.syncSelectedHandIndicesWithHand();
      this.view = this.state.phase === "lobby" ? "lobby" : "game";
      this.render();
    } catch {
      this.clearSession();
      this.view = "welcome";
      this.statusMessage = "Session expired. Join or create a game again.";
      this.render();
    }
  }

  /**
   * Create a new lobby with selected player types.
   *
   * Parameters:
   *     None.
   * Returns:
   *     Promise<void>: Completion promise.
   * Exceptions raised:
   *     None.
   */
  private async createGame(): Promise<void> {
    const kinds = [0, 1, 2, 3].map((idx) => {
      const select = document.getElementById(`player-kind-${idx}`) as HTMLSelectElement;
      return select.value as PlayerKind;
    });
    const response = await this.apiPost<CreateGameResponse>("/games", { player_kinds: kinds });
    this.session = { token: response.access_token, gameId: response.game_id, playerIdx: response.player_idx };
    this.storeSession(this.session);
    this.startPolling();
  }

  /**
   * Join a lobby by activation code.
   *
   * Parameters:
   *     None.
   * Returns:
   *     Promise<void>: Completion promise.
   * Exceptions raised:
   *     None.
   */
  private async joinGame(): Promise<void> {
    const input = document.getElementById("activation-code") as HTMLInputElement;
    const activationCode = input.value.trim();
    const response = await this.apiPost<JoinGameResponse>("/games/join", {
      activation_code: activationCode
    });
    this.session = { token: response.access_token, gameId: response.game_id, playerIdx: response.player_idx };
    this.storeSession(this.session);
    this.startPolling();
  }

  /**
   * Start game from lobby if authenticated user is host.
   *
   * Parameters:
   *     None.
   * Returns:
   *     Promise<void>: Completion promise.
   * Exceptions raised:
   *     None.
   */
  private async startGame(): Promise<void> {
    if (this.session === null) {
      return;
    }
    await this.apiPost(`/games/${this.session.gameId}/start`, {}, this.session.token);
    await this.refreshState();
  }

  /**
   * Submit push action with selected cards.
   *
   * Parameters:
   *     None.
   * Returns:
   *     Promise<void>: Completion promise.
   * Exceptions raised:
   *     None.
   */
  private async submitPush(): Promise<void> {
    if (this.session === null) {
      return;
    }
    const cardIndices = this.getSelectedHandIndices();
    await this.apiPost(`/games/${this.session.gameId}/actions/push`, { card_indices: cardIndices }, this.session.token);
    this.selectedHandIndices.clear();
    await this.refreshState();
  }

  /**
   * Submit pass action.
   *
   * Parameters:
   *     None.
   * Returns:
   *     Promise<void>: Completion promise.
   * Exceptions raised:
   *     None.
   */
  private async submitPass(): Promise<void> {
    if (this.session === null) {
      return;
    }
    await this.apiPost(`/games/${this.session.gameId}/actions/play`, { action: "pass", card_indices: [] }, this.session.token);
    await this.refreshState();
  }

  /**
   * Submit tichu call action.
   *
   * Parameters:
   *     None.
   * Returns:
   *     Promise<void>: Completion promise.
   * Exceptions raised:
   *     None.
   */
  private async submitTichu(): Promise<void> {
    if (this.session === null) {
      return;
    }
    await this.apiPost(`/games/${this.session.gameId}/actions/play`, { action: "tichu", card_indices: [] }, this.session.token);
    await this.refreshState();
  }

  /**
   * Submit selected card play.
   *
   * Parameters:
   *     None.
   * Returns:
   *     Promise<void>: Completion promise.
   * Exceptions raised:
   *     None.
   */
  private async submitPlay(): Promise<void> {
    if (this.session === null || this.state === null) {
      return;
    }
    const cardIndices = this.getSelectedHandIndices();
    const ownHand = this.state.players.find((player) => player.player_idx === this.state?.player_idx)?.hand ?? [];
    let argument: number | null = null;
    const values = cardIndices.map((idx) => ownHand[idx]?.value);
    if (values.includes(100)) {
      const value = window.prompt("Dragon recipient player index");
      argument = value === null ? null : Number.parseInt(value, 10);
    }
    if (values.includes(1)) {
      const value = window.prompt("Mah Jong wish value (2-14)");
      argument = value === null ? null : Number.parseInt(value, 10);
    }
    await this.apiPost(
      `/games/${this.session.gameId}/actions/play`,
      { action: "play", card_indices: cardIndices, argument },
      this.session.token
    );
    this.selectedHandIndices.clear();
    await this.refreshState();
  }

  /**
   * Gather selected hand indices from checkbox controls.
   *
   * Parameters:
   *     None.
   * Returns:
   *     number[]: Selected card indices.
   * Exceptions raised:
   *     None.
   */
  private getSelectedHandIndices(): number[] {
    return Array.from(this.selectedHandIndices).sort((a, b) => a - b);
  }

  /**
   * Keep selected hand indices valid after each state refresh.
   *
   * Parameters:
   *     None.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  private syncSelectedHandIndicesWithHand(): void {
    const state = this.state;
    if (state === null) {
      this.selectedHandIndices.clear();
      return;
    }
    const ownHand = state.players.find((player) => player.player_idx === state.player_idx)?.hand ?? [];
    const maxIndex = ownHand.length - 1;
    this.selectedHandIndices = new Set(
      Array.from(this.selectedHandIndices).filter((idx) => idx >= 0 && idx <= maxIndex)
    );
  }

  /**
   * Render current page.
   *
   * Parameters:
   *     None.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  private render(): void {
    if (this.view === "welcome") {
      this.renderWelcomePage();
      return;
    }
    if (this.view === "create") {
      this.renderCreatePage();
      return;
    }
    if (this.view === "join") {
      this.renderJoinPage();
      return;
    }
    if (this.view === "lobby") {
      this.renderLobbyPage();
      return;
    }
    this.renderGamePage();
  }

  /**
   * Render welcome stage.
   *
   * Parameters:
   *     None.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  private renderWelcomePage(): void {
    this.destroyRenderer();
    this.root.innerHTML = `
      <div class="page page-center">
        <div class="panel panel-hero">
          <h1>Tichu Web</h1>
          <p>Choose whether to create a new game or join with an activation code.</p>
          <div class="game-actions">
            <button id="go-create">Create New Game</button>
            <button id="go-join" class="secondary">Join Existing Game</button>
          </div>
          ${this.statusMessage ? `<div class="status">${this.statusMessage}</div>` : ""}
        </div>
      </div>
    `;
    this.statusMessage = null;
    (document.getElementById("go-create") as HTMLButtonElement).addEventListener("click", () => {
      this.view = "create";
      this.render();
    });
    (document.getElementById("go-join") as HTMLButtonElement).addEventListener("click", () => {
      this.view = "join";
      this.render();
    });
  }

  /**
   * Render create-game stage.
   *
   * Parameters:
   *     None.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  private renderCreatePage(): void {
    this.destroyRenderer();
    this.root.innerHTML = `
      <div class="page page-center">
        <div class="panel panel-wide">
          <h2>Create Game</h2>
          <p>Select the player type for each seat.</p>
          <div class="row">
            ${[0, 1, 2, 3]
              .map((idx) => {
                return `<label>Seat ${idx}<select id="player-kind-${idx}"><option value="human">human</option><option value="random">random</option><option value="minimax">minimax</option></select></label>`;
              })
              .join("")}
          </div>
          <div class="game-actions">
            <button id="create-game">Create Lobby</button>
            <button id="back-home" class="secondary">Back</button>
          </div>
          ${this.statusMessage ? `<div class="status">${this.statusMessage}</div>` : ""}
        </div>
      </div>
    `;
    this.statusMessage = null;
    [0, 1, 2, 3].forEach((idx) => {
      const select = document.getElementById(`player-kind-${idx}`) as HTMLSelectElement;
      select.value = idx < 2 ? "human" : "random";
    });
    (document.getElementById("create-game") as HTMLButtonElement).addEventListener("click", () => {
      void this.createGame()
        .then(() => {
          this.view = "lobby";
          this.render();
        })
        .catch((error: unknown) => {
          this.statusMessage = this.toErrorMessage(error);
          this.render();
        });
    });
    (document.getElementById("back-home") as HTMLButtonElement).addEventListener("click", () => {
      this.view = "welcome";
      this.render();
    });
  }

  /**
   * Render join-game stage.
   *
   * Parameters:
   *     None.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  private renderJoinPage(): void {
    this.destroyRenderer();
    this.root.innerHTML = `
      <div class="page page-center">
        <div class="panel panel-wide">
          <h2>Join Game</h2>
          <p>Enter the activation code provided by the host.</p>
          <label>Activation code<input id="activation-code" autocomplete="off" /></label>
          <div class="game-actions">
            <button id="join-game">Join Lobby</button>
            <button id="back-home" class="secondary">Back</button>
          </div>
          ${this.statusMessage ? `<div class="status">${this.statusMessage}</div>` : ""}
        </div>
      </div>
    `;
    this.statusMessage = null;
    (document.getElementById("join-game") as HTMLButtonElement).addEventListener("click", () => {
      void this.joinGame()
        .then(() => {
          this.view = "lobby";
          this.render();
        })
        .catch((error: unknown) => {
          this.statusMessage = this.toErrorMessage(error);
          this.render();
        });
    });
    (document.getElementById("back-home") as HTMLButtonElement).addEventListener("click", () => {
      this.view = "welcome";
      this.render();
    });
  }

  /**
   * Render lobby stage.
   *
   * Parameters:
   *     None.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  private renderLobbyPage(): void {
    this.destroyRenderer();
    const state = this.state;
    if (state === null) {
      this.view = "welcome";
      this.render();
      return;
    }
    const seatRows = state.player_kinds
      .map((kind, idx) => {
        const filled = !state.human_seats.includes(idx) || state.occupied_human_seats.includes(idx);
        return `<div class="small">Seat ${idx}: ${kind} (${filled ? "ready" : "open"})</div>`;
      })
      .join("");
    this.root.innerHTML = `
      <div class="page page-center">
        <div class="panel panel-wide">
          <h2>Lobby</h2>
          <div class="small">Game ID: ${state.game_id}</div>
          <div class="small">Your seat: ${state.player_idx}</div>
          <div class="small">Host seat: ${state.host_player_idx}</div>
          <div class="small">Open human seats: ${state.open_human_seats}</div>
          ${
            state.activation_code
              ? `<div class="status"><label>Activation code<input id="activation-code-display" readonly value="${state.activation_code}" /></label><button id="copy-activation-code" class="secondary">Copy Code</button></div>`
              : ""
          }
          <h3>Seats</h3>
          ${seatRows}
          <div class="game-actions">
            <button id="start-game" ${state.can_start ? "" : "disabled"}>Start Game</button>
            <button id="leave-lobby" class="secondary">Leave</button>
          </div>
          ${this.statusMessage ? `<div class="status">${this.statusMessage}</div>` : ""}
        </div>
      </div>
    `;
    this.statusMessage = null;
    (document.getElementById("start-game") as HTMLButtonElement).addEventListener("click", () => {
      void this.startGame().catch((error: unknown) => {
        this.statusMessage = this.toErrorMessage(error);
        this.render();
      });
    });
    (document.getElementById("leave-lobby") as HTMLButtonElement).addEventListener("click", () => {
      this.clearSession();
      this.view = "welcome";
      this.render();
    });
    if (state.activation_code) {
      (document.getElementById("copy-activation-code") as HTMLButtonElement).addEventListener("click", () => {
        void navigator.clipboard
          .writeText(state.activation_code)
          .then(() => {
            this.statusMessage = "Activation code copied.";
            this.render();
          })
          .catch(() => {
            this.statusMessage = "Clipboard write failed.";
            this.render();
          });
      });
    }
  }

  /**
   * Render active gameplay stage.
   *
   * Parameters:
   *     None.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  private renderGamePage(): void {
    const state = this.state;
    if (state === null) {
      this.view = "welcome";
      this.render();
      return;
    }
    const ownPlayer = state.players.find((player) => player.player_idx === state.player_idx);
    const hand = ownPlayer?.hand ?? [];
    const handHtml = hand
      .map((card, index) => {
        const checked = this.selectedHandIndices.has(index) ? "checked" : "";
        return `<label class="hand-item"><input type="checkbox" name="hand-select" value="${index}" ${checked} />[${index}] ${card.label}</label>`;
      })
      .join("");
    const playersHtml = state.players
      .map((player) => {
        return `<div class="small">Seat ${player.player_idx} (${state.player_kinds[player.player_idx]}): hand ${player.hand_count}, stack ${player.card_stack_count}</div>`;
      })
      .join("");
    this.root.innerHTML = `
      <div class="panel">
        <h2>Game</h2>
        <div class="small">Round: ${state.current_round}</div>
        <div class="small">Phase: ${state.phase}</div>
        <div class="small">Scores: ${state.scores.join(" / ")}</div>
        <div class="small">Current player: ${state.current_player_idx}</div>
        <div class="small">Combination: ${state.current_combination ?? "-"}</div>
        <h3>Players</h3>
        ${playersHtml}
        <h3>Your hand</h3>
        <div class="hand">${handHtml || "<div class=\"small\">No cards available.</div>"}</div>
        <div class="small">Possible plays: ${state.your_possible_plays.map((play) => `[${play.join(",")}]`).join(" ")}</div>
        <div class="game-actions">
          <button id="submit-push" ${state.phase === "push" ? "" : "disabled"}>Push selected</button>
          <button id="submit-play" ${state.your_possible_actions.includes("play") ? "" : "disabled"}>Play selected</button>
          <button id="submit-pass" ${state.your_possible_actions.includes("pass") ? "" : "disabled"}>Pass</button>
          <button id="submit-tichu" ${state.your_possible_actions.includes("tichu") ? "" : "disabled"}>Call Tichu</button>
          <button id="exit-game" class="secondary">Exit</button>
        </div>
        ${this.statusMessage ? `<div class="status">${this.statusMessage}</div>` : ""}
      </div>
      <div id="scene"></div>
    `;
    this.statusMessage = null;
    (document.getElementById("submit-push") as HTMLButtonElement).addEventListener("click", () => {
      void this.submitPush().catch((error: unknown) => {
        this.statusMessage = this.toErrorMessage(error);
        this.render();
      });
    });
    (document.getElementById("submit-play") as HTMLButtonElement).addEventListener("click", () => {
      void this.submitPlay().catch((error: unknown) => {
        this.statusMessage = this.toErrorMessage(error);
        this.render();
      });
    });
    (document.getElementById("submit-pass") as HTMLButtonElement).addEventListener("click", () => {
      void this.submitPass().catch((error: unknown) => {
        this.statusMessage = this.toErrorMessage(error);
        this.render();
      });
    });
    (document.getElementById("submit-tichu") as HTMLButtonElement).addEventListener("click", () => {
      void this.submitTichu().catch((error: unknown) => {
        this.statusMessage = this.toErrorMessage(error);
        this.render();
      });
    });
    (document.getElementById("exit-game") as HTMLButtonElement).addEventListener("click", () => {
      this.clearSession();
      this.view = "welcome";
      this.render();
    });
    Array.from(document.querySelectorAll<HTMLInputElement>('input[name="hand-select"]')).forEach((checkbox) => {
      checkbox.addEventListener("change", () => {
        const index = Number.parseInt(checkbox.value, 10);
        if (Number.isNaN(index)) {
          return;
        }
        if (checkbox.checked) {
          this.selectedHandIndices.add(index);
          return;
        }
        this.selectedHandIndices.delete(index);
      });
    });
    const sceneHost = document.getElementById("scene");
    if (sceneHost !== null) {
      this.destroyRenderer();
      try {
        this.renderer = new TableRenderer(sceneHost);
        this.renderer.update(state);
      } catch (error: unknown) {
        this.statusMessage = this.toErrorMessage(error);
        this.destroyRenderer();
      }
    }
  }

  /**
   * Destroy active 3D renderer.
   *
   * Parameters:
   *     None.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  private destroyRenderer(): void {
    if (this.renderer !== null) {
      this.renderer.dispose();
      this.renderer = null;
    }
  }

  /**
   * Execute authenticated GET call.
   *
   * Parameters:
   *     path: API path.
   *     token: Bearer token.
   * Returns:
   *     Promise<T>: JSON response object.
   * Exceptions raised:
   *     Error: If request fails.
   */
  private async apiGet<T>(path: string, token: string): Promise<T> {
    const response = await fetch(`${API_BASE_URL}${path}`, {
      headers: {
        Authorization: `Bearer ${token}`
      }
    });
    if (!response.ok) {
      throw new Error(await this.readErrorDetail(response));
    }
    return (await response.json()) as T;
  }

  /**
   * Execute POST call.
   *
   * Parameters:
   *     path: API path.
   *     payload: Request body object.
   *     token: Optional bearer token.
   * Returns:
   *     Promise<T>: JSON response object.
   * Exceptions raised:
   *     Error: If request fails.
   */
  private async apiPost<T>(path: string, payload: unknown, token?: string): Promise<T> {
    const headers: Record<string, string> = { "Content-Type": "application/json" };
    if (token !== undefined) {
      headers.Authorization = `Bearer ${token}`;
    }
    const response = await fetch(`${API_BASE_URL}${path}`, {
      method: "POST",
      headers,
      body: JSON.stringify(payload)
    });
    if (!response.ok) {
      throw new Error(await this.readErrorDetail(response));
    }
    return (await response.json()) as T;
  }

  /**
   * Decode API error detail.
   *
   * Parameters:
   *     response: HTTP response.
   * Returns:
   *     Promise<string>: Message text.
   * Exceptions raised:
   *     None.
   */
  private async readErrorDetail(response: Response): Promise<string> {
    try {
      const payload = (await response.json()) as { detail?: string };
      return payload.detail ?? `Request failed with status ${response.status}`;
    } catch {
      return `Request failed with status ${response.status}`;
    }
  }

  /**
   * Convert unknown error values to display text.
   *
   * Parameters:
   *     error: Unknown error value.
   * Returns:
   *     string: Displayable message.
   * Exceptions raised:
   *     None.
   */
  private toErrorMessage(error: unknown): string {
    if (error instanceof Error) {
      return error.message;
    }
    return "Unexpected error";
  }
}

const root = document.getElementById("app");
if (root === null) {
  throw new Error("Root element was not found.");
}
new AppController(root);
