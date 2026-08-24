import { GameState } from "../types";

/**
 * Lobby view callback contract.
 *
 * Parameters:
 *     None.
 * Returns:
 *     None.
 * Exceptions raised:
 *     None.
 */
export interface LobbyViewHandlers {
  onStartGame: () => Promise<void>;
  onLeave: () => void;
  onCopyActivationCode: (activationCode: string) => Promise<void>;
}

/**
 * Render lobby screen.
 *
 * Parameters:
 *     root: Root app element.
 *     state: Current game state.
 *     statusMessage: Optional status text.
 *     handlers: UI action callbacks.
 * Returns:
 *     None.
 * Exceptions raised:
 *     None.
 */
export function renderLobbyView(
  root: HTMLElement,
  state: GameState,
  statusMessage: string | null,
  handlers: LobbyViewHandlers
): void {
  const seatRows = state.player_kinds
    .map((kind, idx) => {
      const filled = !state.human_seats.includes(idx) || state.occupied_human_seats.includes(idx);
      return `<div class="small">Seat ${idx}: ${kind} (${filled ? "ready" : "open"})</div>`;
    })
    .join("");

  root.innerHTML = `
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
        ${statusMessage ? `<div class="status">${statusMessage}</div>` : ""}
      </div>
    </div>
  `;

  (document.getElementById("start-game") as HTMLButtonElement).addEventListener("click", () => {
    void handlers.onStartGame();
  });
  (document.getElementById("leave-lobby") as HTMLButtonElement).addEventListener("click", handlers.onLeave);

  if (state.activation_code !== null) {
    (document.getElementById("copy-activation-code") as HTMLButtonElement).addEventListener("click", () => {
      void handlers.onCopyActivationCode(state.activation_code as string);
    });
  }
}
