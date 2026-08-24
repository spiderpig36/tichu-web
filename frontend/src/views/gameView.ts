import { GameState } from "../types";

/**
 * Game view callback contract.
 *
 * Parameters:
 *     None.
 * Returns:
 *     None.
 * Exceptions raised:
 *     None.
 */
export interface GameViewHandlers {
  onSubmitPush: () => Promise<void>;
  onSubmitPlay: () => Promise<void>;
  onSubmitPass: () => Promise<void>;
  onSubmitTichu: () => Promise<void>;
  onExit: () => void;
}

/**
 * Render game screen.
 *
 * Parameters:
 *     root: Root app element.
 *     state: Current game state.
 *     statusMessage: Optional status text.
 *     selectedHandIndices: Selected hand indices.
 *     handlers: UI action callbacks.
 * Returns:
 *     HTMLElement | null: Scene host element.
 * Exceptions raised:
 *     None.
 */
export function renderGameView(
  root: HTMLElement,
  state: GameState,
  statusMessage: string | null,
  handlers: GameViewHandlers
): HTMLElement | null {
  const playersHtml = state.players
    .map((player) => {
      return `<div class="small">Seat ${player.player_idx} (${state.player_kinds[player.player_idx]}): hand ${player.hand_count}, stack ${player.card_stack_count}</div>`;
    })
    .join("");

  root.innerHTML = `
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
      <div class="small">Select cards directly in the 3D scene.</div>
      <div class="small">Possible plays: ${state.your_possible_plays.map((play) => `[${play.join(",")}]`).join(" ")}</div>
      <div class="game-actions">
        <button id="submit-push" ${state.phase === "push" ? "" : "disabled"}>Push selected</button>
        <button id="submit-play" ${state.your_possible_actions.includes("play") ? "" : "disabled"}>Play selected</button>
        <button id="submit-pass" ${state.your_possible_actions.includes("pass") ? "" : "disabled"}>Pass</button>
        <button id="submit-tichu" ${state.your_possible_actions.includes("tichu") ? "" : "disabled"}>Call Tichu</button>
        <button id="exit-game" class="secondary">Exit</button>
      </div>
      ${statusMessage ? `<div class="status">${statusMessage}</div>` : ""}
    </div>
    <div id="scene"></div>
  `;

  (document.getElementById("submit-push") as HTMLButtonElement).addEventListener("click", () => {
    void handlers.onSubmitPush();
  });
  (document.getElementById("submit-play") as HTMLButtonElement).addEventListener("click", () => {
    void handlers.onSubmitPlay();
  });
  (document.getElementById("submit-pass") as HTMLButtonElement).addEventListener("click", () => {
    void handlers.onSubmitPass();
  });
  (document.getElementById("submit-tichu") as HTMLButtonElement).addEventListener("click", () => {
    void handlers.onSubmitTichu();
  });
  (document.getElementById("exit-game") as HTMLButtonElement).addEventListener("click", handlers.onExit);

  return document.getElementById("scene");
}
