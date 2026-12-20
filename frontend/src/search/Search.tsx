import { useEffect, useState } from "react";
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
import { Notice } from "../ui/Notice";
import { CriteriaView } from "./CriteriaView";
import { failureMessage, unavailableMessage } from "./messages";
import { detectQueryLanguage } from "./queryLanguage";
import { QueryForm } from "./QueryForm";
import { QueryText } from "./QueryText";
import { SearchSteps } from "./SearchSteps";
import { Shortlist } from "./Shortlist";

type State =
  | { step: "idle" }
  | { step: "searching" }
  | { step: "failed"; problem: Problem | null }
  | { step: "done"; result: SearchResult };

export function Search() {
  const t = useTexts();
  const [availability, setAvailability] = useState<Availability>();
  /** The query of the search that is shown, which may have been edited since. */
  const [searched, setSearched] = useState("");
  const [state, setState] = useState<State>({ step: "idle" });
  const [searchNumber, setSearchNumber] = useState(0);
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
  const ranked = steps.find((step) => step.type === "ranked");
  const result = state.step === "done" ? state.result : undefined;
  const criteria = result?.criteria ?? interpreted?.criteria;
  const notAvailable =
    state.step === "failed" && state.problem?.code === "nothing_to_search_for"
      ? state.problem.not_applied
      : [];
  const queryLanguage = detectQueryLanguage([
    searched,
    ...(interpreted?.criteria.wishes.map(({ wish }) => wish) ?? []),
    ...(interpreted?.criteria.not_applied ?? notAvailable),
    ...(result ? rationaleTexts(result) : []),
  ]);

  function start(query: string) {
    setState({ step: "searching" });
    setSteps([]);
    setSearchNumber((before) => before + 1);
    setSearched(query);
    search(query, (step) => setSteps((finished) => [...finished, step])).then(
      (result) => setState({ step: "done", result }),
      (error: SearchError) => setState({ step: "failed", problem: error.problem }),
    );
  }

  return (
    <div className="grid grid-cols-1 gap-6">
      {unavailable && <Notice role="alert">{unavailableMessage(availability.reason, t)}</Notice>}
      <QueryForm
        maxLength={availability?.max_query_length}
        unavailable={unavailable}
        searching={searching}
        showStart={state.step === "idle"}
        onSearch={start}
      />
      <p role="status" className="text-muted empty:hidden">
        {searching && t.search.searching}
      </p>
      {state.step === "failed" && (
        <Notice role="alert">
          {failureMessage(state.problem, t)}
          {notAvailable.length > 0 && (
            <>
              {" "}
              {t.search.notAvailable}{" "}
              <QueryText language={queryLanguage}>{notAvailable.join("; ")}</QueryText>.
            </>
          )}
        </Notice>
      )}
      {interpreted && (
        <CriteriaView criteria={interpreted.criteria} queryLanguage={queryLanguage} />
      )}
      {(searching || steps.length > 0) && (
        <SearchSteps
          key={searchNumber}
          steps={steps}
          running={searching}
          collapsed={ranked !== undefined || result !== undefined}
          queryLanguage={queryLanguage}
        />
      )}
      {criteria && (ranked || result) && (
        <Shortlist
          criteria={criteria}
          ranked={ranked}
          result={result}
          running={searching}
          queryLanguage={queryLanguage}
        />
      )}
    </div>
  );
}

function rationaleTexts(result: SearchResult): string[] {
  return result.shortlist.flatMap((player) => player.rationale?.map(({ text }) => text) ?? []);
}
