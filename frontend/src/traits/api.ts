import type { Position, Source } from "../search/api";

/** Player and competition identify a profile. Names are not unique, so show the clubs too. */
export interface PlayerSummary {
  player_id: number;
  name: string;
  clubs: string[];
  position: Position;
  competition: string;
}

/** The controlled vocabulary of the backend. */
export type TraitName =
  | "goalscoring"
  | "assisting"
  | "chance_creation"
  | "progressive_passing"
  | "through_balls"
  | "accurate_shooting"
  | "inaccurate_shooting"
  | "accurate_passing"
  | "inaccurate_passing"
  | "accurate_long_passing"
  | "inaccurate_long_passing"
  | "accurate_crossing"
  | "inaccurate_crossing"
  | "successful_dribbling"
  | "unsuccessful_dribbling"
  | "few_dangerous_losses"
  | "many_dangerous_losses"
  | "wins_defensive_duels"
  | "loses_defensive_duels"
  | "wins_aerial_duels"
  | "loses_aerial_duels"
  | "few_fouls"
  | "many_fouls"
  | "high_save_rate"
  | "low_save_rate";

export interface Trait {
  name: TraitName;
  kind: "strength" | "weakness";
  /** Part of a synthetic report. Show it together with the source. */
  passage: string;
  shared_by: PlayerSummary[];
}

export interface TraitsOfPlayer {
  player: PlayerSummary;
  /** Of all passages. */
  source: Source;
  traits: Trait[];
}

export function fetchPlayersWithTraits(signal: AbortSignal): Promise<PlayerSummary[]> {
  return fetchJson("/api/traits", signal);
}

/** Null if no traits are known for this player in this competition. */
export async function fetchTraits(
  playerId: string,
  competition: string,
  signal: AbortSignal,
): Promise<TraitsOfPlayer | null> {
  const path = `${encodeURIComponent(playerId)}/${encodeURIComponent(competition)}`;
  return fetchJson(`/api/traits/${path}`, signal, null);
}

async function fetchJson<T>(url: string, signal: AbortSignal, notFound?: T): Promise<T> {
  const response = await fetch(url, { signal });
  if (response.status === 404 && notFound !== undefined) return notFound;
  if (!response.ok) throw new Error(`The backend answered with status ${response.status}`);
  return (await response.json()) as T;
}
