import type { Texts } from "../i18n/en";
import { textOf } from "../i18n/textOf";
import type {
  LanguageModelProblem,
  Problem,
  RationaleProblem,
  Source,
  Unavailability,
  Warning,
} from "./api";

export function unavailableMessage(reason: Unavailability, t: Texts): string {
  return textOf(t.unavailable, reason, t.unknown.unavailable);
}

/** Why a search failed. The problem is null if the backend gave no reason. */
export function failureMessage(problem: Problem | null, t: Texts): string {
  if (problem === null) return `${t.search.failed} ${t.search.tryLater}`;
  switch (problem.code) {
    case "rate_limited":
      return t.search.rateLimited(problem.minutes);
    case "nothing_to_search_for":
      return t.search.nothingToSearchFor;
    case "no_api_key":
    case "no_reports":
      return unavailableMessage(problem.code, t);
    default:
      return `${t.search.failed} ${textOf(t.languageModel, problem.code, t.search.tryLater)}`;
  }
}

/** Why nobody on the shortlist has a rationale. */
export function justificationErrorMessage(error: LanguageModelProblem, t: Texts): string {
  return `${t.search.rationalesMissing} ${textOf(t.languageModel, error, "")}`.trim();
}

export function rationaleProblemMessage(problem: RationaleProblem, t: Texts): string {
  return textOf(t.rationaleProblems, problem, t.unknown.rationaleProblem);
}

export function warningMessage(warning: Warning, t: Texts): string {
  return textOf(t.warnings, warning, t.unknown.warning);
}

/** Must be shown with every passage, see ADR 0002. */
export function sourceLabel(source: Source, t: Texts): string {
  return textOf(t.sources, source, t.unknown.source);
}
