import { CreateGameResponse, GameState, JoinGameResponse, PlayerKind, Action } from "./types";

const API_BASE_URL = "/api";

/**
 * API client for backend requests.
 *
 * Parameters:
 *     None.
 * Returns:
 *     None.
 * Exceptions raised:
 *     None.
 */
export class ApiClient {
  /**
   * Create a lobby with selected player kinds.
   *
   * Parameters:
   *     playerKinds: Seat configuration.
   * Returns:
   *     Promise<CreateGameResponse>: Backend response payload.
   * Exceptions raised:
   *     Error: If request fails.
   */
  async createGame(playerKinds: PlayerKind[]): Promise<CreateGameResponse> {
    return this.post<CreateGameResponse>("/games", { player_kinds: playerKinds });
  }

  /**
   * Join a lobby by activation code.
   *
   * Parameters:
   *     activationCode: Lobby activation code.
   * Returns:
   *     Promise<JoinGameResponse>: Backend response payload.
   * Exceptions raised:
   *     Error: If request fails.
   */
  async joinGame(activationCode: string): Promise<JoinGameResponse> {
    return this.post<JoinGameResponse>("/games/join", { activation_code: activationCode });
  }

  /**
   * Start an existing lobby game.
   *
   * Parameters:
   *     gameId: Game identifier.
   *     token: Bearer access token.
   * Returns:
   *     Promise<void>: Completion promise.
   * Exceptions raised:
   *     Error: If request fails.
   */
  async startGame(gameId: string, token: string): Promise<void> {
    await this.post(`/games/${gameId}/start`, {}, token);
  }

  /**
   * Fetch current game state.
   *
   * Parameters:
   *     gameId: Game identifier.
   *     token: Bearer access token.
   * Returns:
   *     Promise<GameState>: Backend state payload.
   * Exceptions raised:
   *     Error: If request fails.
   */
  async getState(gameId: string, token: string): Promise<GameState> {
    return this.get<GameState>(`/games/${gameId}/state`, token);
  }

  /**
   * Submit push card indices.
   *
   * Parameters:
   *     gameId: Game identifier.
   *     token: Bearer access token.
   *     cardIndices: Three card indices.
   * Returns:
   *     Promise<void>: Completion promise.
   * Exceptions raised:
   *     Error: If request fails.
   */
  async submitPush(gameId: string, token: string, cardIndices: number[]): Promise<void> {
    await this.post(`/games/${gameId}/actions/push`, { card_indices: cardIndices }, token);
  }

  /**
   * Submit play/pass/tichu action.
   *
   * Parameters:
   *     gameId: Game identifier.
   *     token: Bearer access token.
   *     payload: Action payload.
   * Returns:
   *     Promise<void>: Completion promise.
   * Exceptions raised:
   *     Error: If request fails.
   */
  async submitPlay(
    gameId: string,
    token: string,
    payload: { action: Action; card_indices: number[]; argument?: number | null; revision?: number; phoenix_value?: number }
  ): Promise<void> {
    await this.post(`/games/${gameId}/actions/play`, payload, token);
  }

  /**
   * Execute authenticated GET request.
   *
   * Parameters:
   *     path: API path.
   *     token: Bearer access token.
   * Returns:
   *     Promise<T>: Decoded response payload.
   * Exceptions raised:
   *     Error: If request fails.
   */
  private async get<T>(path: string, token: string): Promise<T> {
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
   * Execute POST request.
   *
   * Parameters:
   *     path: API path.
   *     payload: Request body payload.
   *     token: Optional bearer access token.
   * Returns:
   *     Promise<T>: Decoded response payload.
   * Exceptions raised:
   *     Error: If request fails.
   */
  private async post<T>(path: string, payload: unknown, token?: string): Promise<T> {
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
   * Decode backend error response.
   *
   * Parameters:
   *     response: HTTP response.
   * Returns:
   *     Promise<string>: Error message.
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
}
