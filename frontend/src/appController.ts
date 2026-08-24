import { ApiClient } from "./api";
import { TableRenderer } from "./rendering/tableRenderer";
import { GameState, SessionData, View } from "./types";
import { renderGameView } from "./views/gameView";
import { renderLobbyView } from "./views/lobbyView";
import { renderCreateView, renderJoinView, renderWelcomeView } from "./views/menuView";

/**
 * Application controller coordinating views, API calls, and state polling.
 *
 * Parameters:
 *     None.
 * Returns:
 *     None.
 * Exceptions raised:
 *     None.
 */
export class AppController {
  private readonly root: HTMLElement;
  private readonly api: ApiClient;
  private view: View = "welcome";
  private session: SessionData | null = null;
  private state: GameState | null = null;
  private statusMessage: string | null = null;
  private pollTimer: number | null = null;
  private renderer: TableRenderer | null = null;
  private selectedHandIndices: Set<number> = new Set();

  /**
   * Create a new app controller.
   *
   * Parameters:
   *     root: Root app element.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  constructor(root: HTMLElement) {
    this.root = root;
    this.api = new ApiClient();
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
   *     SessionData | null: Stored session.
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
   * Persist current session.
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
   * Clear session and local app state.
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
   * Fetch latest game state and update active view.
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
      this.state = await this.api.getState(this.session.gameId, this.session.token);
      this.syncSelectedHandIndicesWithHand();
      const nextView: View = this.state.phase === "lobby" ? "lobby" : "game";
      if (nextView !== this.view) {
        this.view = nextView;
        this.render();
        return;
      }
      if (this.view === "game" && this.renderer !== null) {
        this.renderer.update(this.state, this.selectedHandIndices, (index: number) => {
          this.toggleCardSelection(index);
        });
      }
    } catch {
      this.statusMessage = "Connection to backend failed. Retrying...";
      if (this.view === "lobby" || this.view === "game") {
        this.render();
      }
    }
  }

  /**
   * Keep hand selection valid after state updates.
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
      Array.from(this.selectedHandIndices).filter((index) => index >= 0 && index <= maxIndex)
    );
  }

  /**
   * Return selected hand indices in sorted order.
   *
   * Parameters:
   *     None.
   * Returns:
   *     number[]: Selected indices.
   * Exceptions raised:
   *     None.
   */
  private getSelectedHandIndices(): number[] {
    return Array.from(this.selectedHandIndices).sort((a, b) => a - b);
  }

  /**
   * Toggle selected state for one card index.
   *
   * Parameters:
   *     index: Hand index to toggle.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  private toggleCardSelection(index: number): void {
    if (this.selectedHandIndices.has(index)) {
      this.selectedHandIndices.delete(index);
    } else {
      this.selectedHandIndices.add(index);
    }
    if (this.state !== null && this.renderer !== null) {
      this.renderer.update(this.state, this.selectedHandIndices, (cardIndex: number) => {
        this.toggleCardSelection(cardIndex);
      });
    }
  }

  /**
   * Convert unknown error value to string.
   *
   * Parameters:
   *     error: Unknown error object.
   * Returns:
   *     string: User-facing message.
   * Exceptions raised:
   *     None.
   */
  private toErrorMessage(error: unknown): string {
    if (error instanceof Error) {
      return error.message;
    }
    return "Unexpected error";
  }

  /**
   * Dispose renderer when leaving game screen.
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
   * Render current view.
   *
   * Parameters:
   *     None.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  private render(): void {
    if (this.view !== "game") {
      this.destroyRenderer();
    }

    if (this.view === "welcome") {
      this.renderWelcome();
      return;
    }
    if (this.view === "create") {
      this.renderCreate();
      return;
    }
    if (this.view === "join") {
      this.renderJoin();
      return;
    }
    if (this.view === "lobby") {
      this.renderLobby();
      return;
    }
    this.renderGame();
  }

  /**
   * Render welcome screen.
   *
   * Parameters:
   *     None.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  private renderWelcome(): void {
    renderWelcomeView(this.root, this.statusMessage, {
      onGoCreate: () => {
        this.statusMessage = null;
        this.view = "create";
        this.render();
      },
      onGoJoin: () => {
        this.statusMessage = null;
        this.view = "join";
        this.render();
      },
      onCreate: async () => {},
      onJoin: async () => {},
      onBackHome: () => {}
    });
    this.statusMessage = null;
  }

  /**
   * Render create-game screen.
   *
   * Parameters:
   *     None.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  private renderCreate(): void {
    renderCreateView(this.root, this.statusMessage, {
      onGoCreate: () => {},
      onGoJoin: () => {},
      onCreate: async (playerKinds) => {
        try {
          const response = await this.api.createGame(playerKinds);
          this.session = {
            token: response.access_token,
            gameId: response.game_id,
            playerIdx: response.player_idx
          };
          this.storeSession(this.session);
          this.startPolling();
          this.view = "lobby";
          this.statusMessage = null;
          this.render();
        } catch (error: unknown) {
          this.statusMessage = this.toErrorMessage(error);
          this.render();
        }
      },
      onJoin: async () => {},
      onBackHome: () => {
        this.statusMessage = null;
        this.view = "welcome";
        this.render();
      }
    });
    this.statusMessage = null;
  }

  /**
   * Render join-game screen.
   *
   * Parameters:
   *     None.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  private renderJoin(): void {
    renderJoinView(this.root, this.statusMessage, {
      onGoCreate: () => {},
      onGoJoin: () => {},
      onCreate: async () => {},
      onJoin: async (activationCode) => {
        try {
          const response = await this.api.joinGame(activationCode);
          this.session = {
            token: response.access_token,
            gameId: response.game_id,
            playerIdx: response.player_idx
          };
          this.storeSession(this.session);
          this.startPolling();
          this.view = "lobby";
          this.statusMessage = null;
          this.render();
        } catch (error: unknown) {
          this.statusMessage = this.toErrorMessage(error);
          this.render();
        }
      },
      onBackHome: () => {
        this.statusMessage = null;
        this.view = "welcome";
        this.render();
      }
    });
    this.statusMessage = null;
  }

  /**
   * Render lobby screen.
   *
   * Parameters:
   *     None.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  private renderLobby(): void {
    if (this.state === null) {
      this.view = "welcome";
      this.render();
      return;
    }
    renderLobbyView(this.root, this.state, this.statusMessage, {
      onStartGame: async () => {
        const session = this.session;
        if (session === null) {
          this.statusMessage = "Session is not available.";
          this.render();
          return;
        }
        try {
          await this.api.startGame(session.gameId, session.token);
          await this.refreshState();
        } catch (error: unknown) {
          this.statusMessage = this.toErrorMessage(error);
          this.render();
        }
      },
      onLeave: () => {
        this.clearSession();
        this.view = "welcome";
        this.statusMessage = null;
        this.render();
      },
      onCopyActivationCode: async (activationCode: string) => {
        try {
          await navigator.clipboard.writeText(activationCode);
          this.statusMessage = "Activation code copied.";
        } catch {
          this.statusMessage = "Clipboard write failed.";
        }
        this.render();
      }
    });
    this.statusMessage = null;
  }

  /**
   * Render game screen.
   *
   * Parameters:
   *     None.
   * Returns:
   *     None.
   * Exceptions raised:
   *     None.
   */
  private renderGame(): void {
    if (this.state === null || this.session === null) {
      this.view = "welcome";
      this.render();
      return;
    }

    const sceneHost = renderGameView(this.root, this.state, this.statusMessage, {
      onSubmitPush: async () => {
        const session = this.session;
        if (session === null) {
          this.statusMessage = "Session is not available.";
          this.render();
          return;
        }
        try {
          await this.api.submitPush(session.gameId, session.token, this.getSelectedHandIndices());
          this.selectedHandIndices.clear();
          await this.refreshState();
        } catch (error: unknown) {
          this.statusMessage = this.toErrorMessage(error);
          this.render();
        }
      },
      onSubmitPlay: async () => {
        const session = this.session;
        if (session === null) {
          this.statusMessage = "Session is not available.";
          this.render();
          return;
        }
        try {
          const cardIndices = this.getSelectedHandIndices();
          const ownHand = this.state?.players.find((player) => player.player_idx === this.state?.player_idx)?.hand ?? [];
          const values = cardIndices.map((index) => ownHand[index]?.value);
          let argument: number | null = null;
          if (values.includes(100)) {
            const value = window.prompt("Dragon recipient player index");
            argument = value === null ? null : Number.parseInt(value, 10);
          }
          if (values.includes(1)) {
            const value = window.prompt("Mah Jong wish value (2-14)");
            argument = value === null ? null : Number.parseInt(value, 10);
          }
          await this.api.submitPlay(session.gameId, session.token, {
            action: "play",
            card_indices: cardIndices,
            argument
          });
          this.selectedHandIndices.clear();
          await this.refreshState();
        } catch (error: unknown) {
          this.statusMessage = this.toErrorMessage(error);
          this.render();
        }
      },
      onSubmitPass: async () => {
        const session = this.session;
        if (session === null) {
          this.statusMessage = "Session is not available.";
          this.render();
          return;
        }
        try {
          await this.api.submitPlay(session.gameId, session.token, {
            action: "pass",
            card_indices: []
          });
          await this.refreshState();
        } catch (error: unknown) {
          this.statusMessage = this.toErrorMessage(error);
          this.render();
        }
      },
      onSubmitTichu: async () => {
        const session = this.session;
        if (session === null) {
          this.statusMessage = "Session is not available.";
          this.render();
          return;
        }
        try {
          await this.api.submitPlay(session.gameId, session.token, {
            action: "tichu",
            card_indices: []
          });
          await this.refreshState();
        } catch (error: unknown) {
          this.statusMessage = this.toErrorMessage(error);
          this.render();
        }
      },
      onExit: () => {
        this.clearSession();
        this.statusMessage = null;
        this.view = "welcome";
        this.render();
      }
    });

    if (sceneHost !== null) {
      this.destroyRenderer();
      try {
        this.renderer = new TableRenderer(sceneHost);
        this.renderer.update(this.state, this.selectedHandIndices, (index: number) => {
          this.toggleCardSelection(index);
        });
      } catch (error: unknown) {
        this.statusMessage = this.toErrorMessage(error);
        this.destroyRenderer();
      }
    }

    this.statusMessage = null;
  }
}
