export type Position =
  "goalkeeper" | "left_back" | "right_back" | "centre_back" | "midfielder" | "forward";

export type Foot = "left" | "right" | "both";

export type Statistic =
  | "goals_per_90"
  | "shots_per_90"
  | "shot_accuracy"
  | "assists_per_90"
  | "key_passes_per_90"
  | "passes_per_90"
  | "pass_accuracy"
  | "progressive_passes_per_90"
  | "long_passes_per_90"
  | "long_pass_accuracy"
  | "through_balls_per_90"
  | "crosses_per_90"
  | "cross_accuracy"
  | "dribbles_per_90"
  | "dribble_success_rate"
  | "accelerations_per_90"
  | "dangerous_losses_per_90"
  | "defensive_duels_per_90"
  | "defensive_duel_win_rate"
  | "aerial_duels_per_90"
  | "aerial_duel_win_rate"
  | "interceptions_per_90"
  | "sliding_tackles_per_90"
  | "clearances_per_90"
  | "fouls_per_90"
  | "saves_per_90"
  | "save_rate"
  | "goals_conceded_per_90"
  | "goalkeeper_exits_per_90";

export interface Wish {
  /** In the language of the query. */
  wish: string;
  /** Empty only if no statistic covers any wish, so that the style ranks alone. */
  statistics: { statistic: Statistic; preferred: "high" | "low" }[];
}

export interface Criteria {
  positions: Position[];
  competitions: string[];
  feet: Foot[];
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

/** Where a passage comes from. */
export type Source = "synthetic_report";

/** Why searching is not possible at all. */
export type Unavailability = "no_api_key" | "no_reports";

export type LanguageModelProblem =
  "budget_spent" | "unusable_answer" | "language_model_unavailable";

/** Why a search failed. The codes are put into words in messages.ts, with the texts in i18n. */
export type Problem =
  | { code: Unavailability | LanguageModelProblem }
  | { code: "rate_limited"; minutes: number }
  | { code: "nothing_to_search_for"; not_applied: string[] };

/** Why a player has no rationale, although the language model answered. */
export type RationaleProblem =
  | "not_written"
  | "claim_without_evidence"
  | "unknown_evidence"
  | "number_as_word"
  | "unsupported_number";

export type Warning = "ranked_by_style_alone";

export type Evidence =
  | { type: "statistic"; statistic: Statistic; value: number; is_rate: boolean; percentile: number }
  | { type: "passage"; text: string; source: Source };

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
  foot: Foot | null;
  height_cm: number | null;
  minutes: number;
  rationale: Claim[] | null;
  /** Why there is no rationale for this player. */
  problem: RationaleProblem | null;
}

export interface SearchResult {
  criteria: Criteria;
  shortlist: Player[];
  /** Why there are no rationales at all. */
  justification_error: LanguageModelProblem | null;
  /** Why the order is less reliable than usual. */
  warning: Warning | null;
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

type Ending = { type: "finished"; result: SearchResult } | { type: "failed"; error: Problem };

export type Availability = { max_query_length: number } & (
  { available: true; reason: null } | { available: false; reason: Unavailability }
);

export class SearchError extends Error {
  /** Null if the backend gave no reason. */
  readonly problem: Problem | null;

  constructor(problem: Problem | null) {
    super(problem?.code ?? "The backend gave no reason");
    this.problem = problem;
  }
}

export async function fetchAvailability(signal: AbortSignal): Promise<Availability> {
  const response = await fetch("/api/search", { signal });
  if (!response.ok) throw new SearchError(null);
  return (await response.json()) as Availability;
}

/** Calls onStep as soon as a step of the search is finished. Throws only SearchError. */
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
        if (message.type === "failed") throw new SearchError(message.error);
        onStep(message);
      }
      throw new SearchError(null);
    }
  } catch (error) {
    throw error instanceof SearchError ? error : new SearchError(null);
  }
  const body = (await response.json().catch(() => null)) as { detail?: unknown } | null;
  throw new SearchError(isProblem(body?.detail) ? body.detail : null);
}

/** For an invalid request, the detail is a list instead. */
function isProblem(detail: unknown): detail is Problem {
  return typeof detail === "object" && detail !== null && "code" in detail;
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
