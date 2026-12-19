import { useSyncExternalStore } from "react";

const START = "#/traits";

/** Where the traits of a player are shown, for links from anywhere in the app. */
export function traitsHref(player: { player_id: number; competition: string }): string {
  return `${START}/${player.player_id}/${encodeURIComponent(player.competition)}`;
}

export const allTraitsHref = START;
export const searchHref = "#/";

export interface TraitRoute {
  /** Null for the list of all players. */
  player: { id: string; competition: string } | null;
}

/** Null if the address does not belong to the traits. */
export function useTraitRoute(): TraitRoute | null {
  const hash = useSyncExternalStore(subscribe, () => window.location.hash);
  const [start, name, id, competition] = hash.split("/");
  if (`${start}/${name}` !== START) return null;
  return { player: id && competition ? { id, competition: decode(competition) } : null };
}

function subscribe(onChange: () => void): () => void {
  window.addEventListener("hashchange", onChange);
  return () => window.removeEventListener("hashchange", onChange);
}

function decode(text: string): string {
  try {
    return decodeURIComponent(text);
  } catch {
    return text;
  }
}
