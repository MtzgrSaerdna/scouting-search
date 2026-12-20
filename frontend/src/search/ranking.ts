import type { Criteria, Player, SearchResult, SearchStep, Wish } from "./api";

export type Ranked = Extract<SearchStep, { type: "ranked" }>;

/** Points are whole numbers from 0 to 100, and more always fits better. */
export interface WishPoints {
  wish: Wish;
  points: number;
  /** The points before rounding, from 0 to 1. */
  share: number;
  /** In the order of the statistics of the wish. */
  statistics: number[];
  /** By the rounded points, so that wishes that look equal are treated as equal. */
  isWeakest: boolean;
}

/** A player on the shortlist. The profile follows later than the points. */
export interface Entry {
  name: string;
  competition: string;
  profile: Player | null;
  wishes: WishPoints[];
  /** Null if no statistic covers a wish, or if the points are not known. */
  fit: number | null;
}

export function toPoints(share: number): number {
  return Math.round(100 * share);
}

/** Only these have points, in this order. */
export function coveredWishes(criteria: Criteria): Wish[] {
  return criteria.wishes.filter((wish) => wish.statistics.length > 0);
}

/** The result has the players in the order in which they were ranked. */
export function entriesOf(
  criteria: Criteria,
  ranked: Ranked | undefined,
  result: SearchResult | undefined,
): Entry[] {
  const covered = coveredWishes(criteria);
  return (result?.shortlist ?? ranked?.players ?? []).map(({ name, competition }, index) => {
    const rankedPlayer = ranked?.players[index];
    const points = rankedPlayer?.wishes.map(({ total }) => toPoints(total)) ?? [];
    const min = Math.min(...points);
    const areEqual = points.every((other) => other === min);
    const wishes = covered.flatMap((wish, position) => {
      const total = points[position];
      if (total === undefined) return [];
      const statistics = rankedPlayer?.wishes[position]?.statistics.map(toPoints) ?? [];
      const share = rankedPlayer?.wishes[position]?.total ?? 0;
      return { wish, points: total, share, statistics, isWeakest: !areEqual && total === min };
    });
    return {
      name,
      competition,
      profile: result?.shortlist[index] ?? null,
      wishes,
      fit: rankedPlayer && wishes.length > 0 ? toPoints(rankedPlayer.total) : null,
    };
  });
}

/** The wishes with the fewest points, in their usual order so that players can be compared. */
export function weakest(wishes: WishPoints[], count: number): WishPoints[] {
  const kept = new Set([...wishes].sort((a, b) => a.share - b.share).slice(0, count));
  return wishes.filter((wish) => kept.has(wish));
}
