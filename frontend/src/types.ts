/**
 * Supported player kinds.
 *
 * Parameters:
 *     None.
 * Returns:
 *     None.
 * Exceptions raised:
 *     None.
 */
export type PlayerKind = "human" | "random" | "greedy" | "minimax";

/**
 * Backend game phases.
 *
 * Parameters:
 *     None.
 * Returns:
 *     None.
 * Exceptions raised:
 *     None.
 */
export type Phase = "lobby" | "grand" | "push" | "play" | "wish" | "dragon" | "round_end" | "ended";

/**
 * Frontend views.
 *
 * Parameters:
 *     None.
 * Returns:
 *     None.
 * Exceptions raised:
 *     None.
 */
export type View = "welcome" | "create" | "join" | "lobby" | "game";

/**
 * Serialized card payload.
 *
 * Parameters:
 *     None.
 * Returns:
 *     None.
 * Exceptions raised:
 *     None.
 */
export interface CardDTO {
  color: string;
  value: number;
  label: string;
}

/**
 * Player state payload.
 *
 * Parameters:
 *     None.
 * Returns:
 *     None.
 * Exceptions raised:
 *     None.
 */
export interface VisiblePlayerState {
  player_idx: number;
  hand_count: number;
  card_stack_count: number;
  has_passed: boolean;
  tichu_called: boolean;
  grand_tichu_called: boolean;
  hand: CardDTO[] | null;
}

/**
 * Full game state payload.
 *
 * Parameters:
 *     None.
 * Returns:
 *     None.
 * Exceptions raised:
 *     None.
 */
export interface GameState {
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
  current_play_player_idx: number | null;
  current_play_cards: CardDTO[];
  card_stack_count: number;
  player_rankings: number[];
  phase: Phase;
  players: VisiblePlayerState[];
  your_possible_actions: string[];
  your_possible_plays: number[][];
  revision: number;
  events: GameEvent[];
  dragon_winner: number | null;
  ready_players: number[];
  last_round_scores: number[];
  play_interpretations: { indices: number[]; value: number; label: string }[];
}

/**
 * Create game response payload.
 *
 * Parameters:
 *     None.
 * Returns:
 *     None.
 * Exceptions raised:
 *     None.
 */
export interface CreateGameResponse {
  game_id: string;
  player_idx: number;
  access_token: string;
  token_type: "bearer";
  activation_code: string | null;
  open_human_seats: number;
}

/**
 * Join game response payload.
 *
 * Parameters:
 *     None.
 * Returns:
 *     None.
 * Exceptions raised:
 *     None.
 */
export interface JoinGameResponse {
  game_id: string;
  player_idx: number;
  access_token: string;
  token_type: "bearer";
}

/**
 * Stored authenticated session.
 *
 * Parameters:
 *     None.
 * Returns:
 *     None.
 * Exceptions raised:
 *     None.
 */
export interface SessionData {
  token: string;
  gameId: string;
  playerIdx: number;
}

/** Public event for synchronized table animation. */
export interface GameEvent {
  id: number;
  kind: string;
  player_idx: number | null;
  cards: CardDTO[];
}
/** Server decision names. */
export type Action = "play" | "pass" | "tichu" | "grand_tichu" | "decline_grand" | "dragon" | "next_round";
