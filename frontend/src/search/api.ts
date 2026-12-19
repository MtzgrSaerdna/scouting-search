export type Position =
  "goalkeeper" | "left_back" | "right_back" | "centre_back" | "midfielder" | "forward";

export interface Criteria {
  positions: Position[];
  competitions: string[];
  feet: string[];
  min_age: number | null;
  max_age: number | null;
  min_height_cm: number | null;
  max_height_cm: number | null;
  min_minutes: number | null;
  max_minutes: number | null;
  style: string;
  statistics: { statistic: string; preferred: "high" | "low" }[];
  not_applied: string[];
}

export type Evidence =
  | { type: "statistic"; statistic: string; value: number; is_rate: boolean; percentile: number }
  | { type: "passage"; text: string; label: string };

export interface Claim {
  text: string;
  evidence: Evidence[];
}

export interface Player {
  id: number;
  name: string;
  clubs: string[];
  competition: string;
  position: Position;
  age: number;
  foot: string | null;
  height_cm: number | null;
  minutes: number;
  rationale: Claim[] | null;
  /** Why there is no rationale for this player. */
  problem: string | null;
}

export interface SearchResult {
  criteria: Criteria;
  shortlist: Player[];
  /** Why there are no rationales at all. */
  message: string | null;
}

export interface Availability {
  available: boolean;
  message: string | null;
  max_query_length: number;
}

const FAILED = "Search failed. Try again later.";

/** Its message can be shown to the scout. */
export class SearchError extends Error {}

export async function fetchAvailability(signal: AbortSignal): Promise<Availability> {
  const response = await fetch("/api/search", { signal });
  if (!response.ok) throw new SearchError(FAILED);
  return (await response.json()) as Availability;
}

export async function search(query: string): Promise<SearchResult> {
  let response: Response;
  let body: unknown;
  try {
    response = await fetch("/api/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query }),
    });
    body = await response.json();
  } catch {
    throw new SearchError(FAILED);
  }
  if (response.ok) return body as SearchResult;
  const detail = (body as { detail?: unknown } | null)?.detail;
  throw new SearchError(typeof detail === "string" ? detail : FAILED);
}
