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
import { CriteriaView } from "./CriteriaView";
import { failureMessage, unavailableMessage } from "./messages";
import { SearchSteps } from "./SearchSteps";
import { Shortlist } from "./Shortlist";
import "./search.css";

type State =
  | { step: "idle" }
  | { step: "searching" }
  | { step: "failed"; problem: Problem | null }
  | { step: "done"; result: SearchResult };

export function Search() {
  const [availability, setAvailability] = useState<Availability>();
  const [query, setQuery] = useState("");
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

  function submit(event: FormEvent) {
    event.preventDefault();
    if (searching || !query.trim()) return;
    setState({ step: "searching" });
    setSteps([]);
    search(query, (step) => setSteps((finished) => [...finished, step])).then(
      (result) => setState({ step: "done", result }),
      (error: SearchError) => setState({ step: "failed", problem: error.problem }),
    );
  }

  return (
    <div className="search">
      <form onSubmit={submit}>
        <label htmlFor="query">Which player are you looking for?</label>
        <textarea
          id="query"
          rows={3}
          required
          maxLength={availability?.max_query_length}
          placeholder="Left-back under 23 who crosses a lot and is comfortable in build-up play"
          aria-describedby="query-hint"
          disabled={unavailable}
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
        <p id="query-hint" className="hint">
          In English or German. The query is sent to Claude, a language model by Anthropic.
        </p>
        <button type="submit" disabled={unavailable || searching}>
          Search
        </button>
      </form>
      {unavailable && (
        <p role="alert" className="notice">
          {unavailableMessage(availability.reason)}
        </p>
      )}
      <p role="status">{searching && "Searching. This can take up to a minute or two."}</p>
      {state.step === "failed" && (
        <p role="alert" className="notice">
          {failureMessage(state.problem)}
        </p>
      )}
      {(searching || steps.length > 0) && <SearchSteps steps={steps} running={searching} />}
      {interpreted && <CriteriaView criteria={interpreted.criteria} />}
      {state.step === "done" && <Shortlist result={state.result} />}
    </div>
  );
}
