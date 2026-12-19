export type Position =
  "goalkeeper" | "left_back" | "right_back" | "centre_back" | "midfielder" | "forward";

export interface Wish {
  /** In the language of the query. */
  wish: string;
  /** Empty only if no statistic covers any wish, so that the style ranks alone. */
  statistics: { statistic: string; preferred: "high" | "low" }[];
}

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
  wishes: Wish[];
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
  /** Why the order is less reliable than usual. */
  warning: string | null;
}

interface Usage {
  model: string;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
}

export type FilterName = "position" | "competition" | "age" | "height" | "foot" | "minutes";

/** What a finished step of the search did. */
export type SearchStep = { seconds: number } & (
  | { type: "interpreted"; criteria: Criteria; usage: Usage }
  | {
      type: "filtered";
      searchable: number;
      /** Each filter is applied on top of those before it. */
      filters: { filter: FilterName; remaining: number }[];
    }
  | {
      type: "ranked";
      /** Null if no style is wanted. */
      embedder: string | null;
      weakest_wish_weight: number;
      mean_weight: number;
      /** Points are between 0 and 1. The wishes are in the order of the criteria, and empty if the
       * style ranks alone. */
      players: {
        name: string;
        competition: string;
        total: number;
        style: number | null;
        wishes: { total: number; statistics: number[] }[];
      }[];
    }
  | { type: "justified"; usage: Usage; accepted: number }
);

type Ending = { type: "finished"; result: SearchResult } | { type: "failed"; message: string };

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

/** Calls onStep as soon as a step of the search is finished. */
export async function search(
  query: string,
  onStep: (step: SearchStep) => void,
): Promise<SearchResult> {
  let response: Response;
  try {
    response = await fetch("/api/search/steps", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query }),
    });
    if (response.ok && response.body) {
      for await (const line of lines(response.body)) {
        const message = JSON.parse(line) as SearchStep | Ending;
        if (message.type === "finished") return message.result;
        if (message.type === "failed") throw new SearchError(message.message);
        onStep(message);
      }
      throw new SearchError(FAILED);
    }
  } catch (error) {
    throw error instanceof SearchError ? error : new SearchError(FAILED);
  }
  const body = (await response.json().catch(() => null)) as { detail?: unknown } | null;
  throw new SearchError(typeof body?.detail === "string" ? body.detail : FAILED);
}

async function* lines(body: ReadableStream<Uint8Array>): AsyncGenerator<string> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let rest = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) {
      if (rest) yield rest;
      return;
    }
    const parts = (rest + decoder.decode(value, { stream: true })).split("\n");
    rest = parts.pop() ?? "";
    yield* parts;
  }
}
