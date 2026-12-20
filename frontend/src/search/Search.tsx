import { useEffect, useState, type FormEvent } from "react";
import {
  fetchAvailability,
  search,
  type Availability,
  type Problem,
  type SearchError,
  type SearchResult,
  type SearchStep,
} from "./api";
import { useTexts } from "../i18n/context";
import { CriteriaView } from "./CriteriaView";
import { failureMessage, unavailableMessage } from "./messages";
import { detectQueryLanguage } from "./queryLanguage";
import { QueryText } from "./QueryText";
import { SearchSteps } from "./SearchSteps";
import { Shortlist } from "./Shortlist";
import "./search.css";

type State =
  | { step: "idle" }
  | { step: "searching" }
  | { step: "failed"; problem: Problem | null }
  | { step: "done"; result: SearchResult };

export function Search() {
  const t = useTexts();
  const [availability, setAvailability] = useState<Availability>();
  const [query, setQuery] = useState("");
  /** The query of the search that is shown, which may have been edited since. */
  const [searched, setSearched] = useState("");
  const [state, setState] = useState<State>({ step: "idle" });
  const [steps, setSteps] = useState<SearchStep[]>([]);

  useEffect(() => {
    const controller = new AbortController();
    fetchAvailability(controller.signal).then(setAvailability, () => {
      // Searching stays possible, and says itself what is wrong.
    });
    return () => controller.abort();
  }, []);

  const unavailable = availability?.available === false;
  const searching = state.step === "searching";

  const interpreted = steps.find((step) => step.type === "interpreted");
  const notAvailable =
    state.step === "failed" && state.problem?.code === "nothing_to_search_for"
      ? state.problem.not_applied
      : [];
  const queryLanguage = detectQueryLanguage([
    searched,
    ...(interpreted?.criteria.wishes.map(({ wish }) => wish) ?? []),
    ...(interpreted?.criteria.not_applied ?? notAvailable),
    ...(state.step === "done" ? rationaleTexts(state.result) : []),
  ]);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (searching || !query.trim()) return;
    setState({ step: "searching" });
    setSteps([]);
    setSearched(query);
    search(query, (step) => setSteps((finished) => [...finished, step])).then(
      (result) => setState({ step: "done", result }),
      (error: SearchError) => setState({ step: "failed", problem: error.problem }),
    );
  }

  return (
    <div className="search">
      <form onSubmit={submit}>
        <label htmlFor="query">{t.search.label}</label>
        <textarea
          id="query"
          rows={3}
          required
          maxLength={availability?.max_query_length}
          placeholder={t.search.example}
          aria-describedby="query-hint"
          disabled={unavailable}
          value={query}
          onChange={(event) => {
            event.target.setCustomValidity("");
            setQuery(event.target.value);
          }}
          // The browser would say it in its own language.
          onInvalid={(event) => event.currentTarget.setCustomValidity(t.search.missing)}
        />
        <p id="query-hint" className="hint">
          {t.search.hint}
        </p>
        <button type="submit" disabled={unavailable || searching}>
          {t.search.submit}
        </button>
      </form>
      {unavailable && (
        <p role="alert" className="notice">
          {unavailableMessage(availability.reason, t)}
        </p>
      )}
      <p role="status">{searching && t.search.searching}</p>
      {state.step === "failed" && (
        <p role="alert" className="notice">
          {failureMessage(state.problem, t)}
          {notAvailable.length > 0 && (
            <>
              {" "}
              {t.search.notAvailable}{" "}
              <QueryText language={queryLanguage}>{notAvailable.join("; ")}</QueryText>.
            </>
          )}
        </p>
      )}
      {(searching || steps.length > 0) && (
        <SearchSteps steps={steps} running={searching} queryLanguage={queryLanguage} />
      )}
      {interpreted && (
        <CriteriaView criteria={interpreted.criteria} queryLanguage={queryLanguage} />
      )}
      {state.step === "done" && <Shortlist result={state.result} queryLanguage={queryLanguage} />}
    </div>
  );
}

function rationaleTexts(result: SearchResult): string[] {
  return result.shortlist.flatMap((player) => player.rationale?.map(({ text }) => text) ?? []);
}
