import type { Position, Source } from "../search/api";

/** Player and competition identify a profile. Names are not unique, so show the clubs too. */
export interface PlayerSummary {
  player_id: number;
  name: string;
  clubs: string[];
  position: Position;
  competition: string;
}

export interface Trait {
  name: string;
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
