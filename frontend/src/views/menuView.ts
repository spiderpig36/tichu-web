import { PlayerKind } from "../types";

/**
 * Menu view callback contract.
 *
 * Parameters:
 *     None.
 * Returns:
 *     None.
 * Exceptions raised:
 *     None.
 */
export interface MenuViewHandlers {
  onGoCreate: () => void;
  onGoJoin: () => void;
  onCreate: (playerKinds: PlayerKind[]) => Promise<void>;
  onJoin: (activationCode: string) => Promise<void>;
  onBackHome: () => void;
}

/**
 * Render welcome screen.
 *
 * Parameters:
 *     root: Root app element.
 *     statusMessage: Optional status text.
 *     handlers: UI action callbacks.
 * Returns:
 *     None.
 * Exceptions raised:
 *     None.
 */
export function renderWelcomeView(
  root: HTMLElement,
  statusMessage: string | null,
  handlers: MenuViewHandlers
): void {
  root.innerHTML = `
    <div class="page page-center">
      <div class="panel panel-hero">
        <h1>Tichu Web</h1>
        <p>Choose whether to create a new game or join with an activation code.</p>
        <div class="game-actions">
          <button id="go-create">Create New Game</button>
          <button id="go-join" class="secondary">Join Existing Game</button>
        </div>
        ${statusMessage ? `<div class="status">${statusMessage}</div>` : ""}
      </div>
    </div>
  `;
  (document.getElementById("go-create") as HTMLButtonElement).addEventListener("click", handlers.onGoCreate);
  (document.getElementById("go-join") as HTMLButtonElement).addEventListener("click", handlers.onGoJoin);
}

/**
 * Render create-game screen.
 *
 * Parameters:
 *     root: Root app element.
 *     statusMessage: Optional status text.
 *     handlers: UI action callbacks.
 * Returns:
 *     None.
 * Exceptions raised:
 *     None.
 */
export function renderCreateView(
  root: HTMLElement,
  statusMessage: string | null,
  handlers: MenuViewHandlers
): void {
  root.innerHTML = `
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
        ${statusMessage ? `<div class="status">${statusMessage}</div>` : ""}
      </div>
    </div>
  `;
  [0, 1, 2, 3].forEach((idx) => {
    const select = document.getElementById(`player-kind-${idx}`) as HTMLSelectElement;
    select.value = idx < 2 ? "human" : "random";
  });
  (document.getElementById("create-game") as HTMLButtonElement).addEventListener("click", () => {
    const playerKinds = [0, 1, 2, 3].map((idx) => {
      const select = document.getElementById(`player-kind-${idx}`) as HTMLSelectElement;
      return select.value as PlayerKind;
    });
    void handlers.onCreate(playerKinds);
  });
  (document.getElementById("back-home") as HTMLButtonElement).addEventListener("click", handlers.onBackHome);
}

/**
 * Render join-game screen.
 *
 * Parameters:
 *     root: Root app element.
 *     statusMessage: Optional status text.
 *     handlers: UI action callbacks.
 * Returns:
 *     None.
 * Exceptions raised:
 *     None.
 */
export function renderJoinView(
  root: HTMLElement,
  statusMessage: string | null,
  handlers: MenuViewHandlers
): void {
  root.innerHTML = `
    <div class="page page-center">
      <div class="panel panel-wide">
        <h2>Join Game</h2>
        <p>Enter the activation code provided by the host.</p>
        <label>Activation code<input id="activation-code" autocomplete="off" /></label>
        <div class="game-actions">
          <button id="join-game">Join Lobby</button>
          <button id="back-home" class="secondary">Back</button>
        </div>
        ${statusMessage ? `<div class="status">${statusMessage}</div>` : ""}
      </div>
    </div>
  `;
  (document.getElementById("join-game") as HTMLButtonElement).addEventListener("click", () => {
    const activationCode = (document.getElementById("activation-code") as HTMLInputElement).value.trim();
    void handlers.onJoin(activationCode);
  });
  (document.getElementById("back-home") as HTMLButtonElement).addEventListener("click", handlers.onBackHome);
}
