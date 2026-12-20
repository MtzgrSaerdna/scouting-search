import type {
  LanguageModelProblem,
  Problem,
  RationaleProblem,
  Source,
  Unavailability,
  Warning,
} from "./api";

/** The backend may be newer than this page and send codes that it does not know. */
function text<Code extends string>(
  texts: Record<Code, string>,
  code: Code,
  ifUnknown: string,
): string {
  return (texts as Partial<Record<string, string>>)[code] ?? ifUnknown;
}

const UNAVAILABLE: Record<Unavailability, string> = {
  no_api_key: "Search is unavailable, because no API key for the language model is configured.",
  no_reports: "Search is unavailable, because no synthetic reports have been loaded yet.",
};

export function unavailableMessage(reason: Unavailability): string {
  return text(UNAVAILABLE, reason, "Search is unavailable.");
}

const LANGUAGE_MODEL: Record<LanguageModelProblem, string> = {
  budget_spent: "The daily budget for the language model is spent. It is renewed at midnight UTC.",
  unusable_answer: "The language model gave an unusable answer. Trying again may help.",
  language_model_unavailable: "The language model is unavailable at the moment. Try again later.",
};

/** Why a search failed. The problem is null if the backend gave no reason. */
export function failureMessage(problem: Problem | null): string {
  if (problem === null) return "Search failed. Try again later.";
  switch (problem.code) {
    case "rate_limited": {
      const { minutes } = problem;
      const wait = `${minutes} ${minutes === 1 ? "minute" : "minutes"}`;
      return `Too many searches from your address. Try again in ${wait}.`;
    }
    case "nothing_to_search_for": {
      const message =
        "The query contains nothing to search for. Describe a player by position, age, " +
        "competition, minutes, preferred foot, height or playing style.";
      const { not_applied } = problem;
      return not_applied.length > 0
        ? `${message} Not available: ${not_applied.join("; ")}.`
        : message;
    }
    case "no_api_key":
    case "no_reports":
      return unavailableMessage(problem.code);
    default:
      return `Search failed. ${text(LANGUAGE_MODEL, problem.code, "Try again later.")}`;
  }
}

/** Why nobody on the shortlist has a rationale. */
export function justificationErrorMessage(error: LanguageModelProblem): string {
  return `The rationales are missing. ${text(LANGUAGE_MODEL, error, "")}`.trim();
}

const RATIONALE: Record<RationaleProblem, string> = {
  not_written: "No rationale was written for this player.",
  claim_without_evidence:
    "The rationale was rejected, because it contains a claim without evidence.",
  unknown_evidence:
    "The rationale was rejected, because it refers to evidence that was not supplied.",
  number_as_word:
    "The rationale was rejected, because it states a number as a word, which cannot be checked.",
  unsupported_number:
    "The rationale was rejected, because it states a number that its evidence does not contain in this form.",
};

export function rationaleProblemMessage(problem: RationaleProblem): string {
  return text(RATIONALE, problem, "There is no rationale for this player.");
}

const WARNINGS: Record<Warning, string> = {
  ranked_by_style_alone:
    "This order is less reliable. No statistic shows directly what the query asks for, so the players are only ranked by how similar their synthetic reports are to the playing style.",
};

export function warningMessage(warning: Warning): string {
  return text(WARNINGS, warning, "This order is less reliable.");
}

const SOURCES: Record<Source, string> = {
  synthetic_report: "Synthetic report, generated from match statistics. Not written by a scout.",
};

/** Must be shown with every passage, see ADR 0002. */
export function sourceLabel(source: Source): string {
  return text(SOURCES, source, "Source unknown. The text may be synthetic.");
}
