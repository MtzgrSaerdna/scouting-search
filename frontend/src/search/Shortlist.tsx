import { useState } from "react";
import { useTexts } from "../i18n/context";
import type { Language } from "../i18n/language";
import { Notice } from "../ui/Notice";
import { useIsWide } from "../ui/useIsWide";
import type { Criteria, SearchResult } from "./api";
import { activeFilters, orderLabel } from "./labels";
import { justificationErrorMessage, warningMessage } from "./messages";
import { PlayerDetails } from "./PlayerDetails";
import { PlayerRow, WISHES_IN_LIST } from "./PlayerRow";
import { coveredWishes, entriesOf, type Entry, type Ranked } from "./ranking";

interface Props {
  criteria: Criteria;
  /** Known before the result. */
  ranked: Ranked | undefined;
  result: SearchResult | undefined;
  /** Whether the result may still come. */
  running: boolean;
  queryLanguage: Language | null;
}

export function Shortlist({ criteria, ranked, result, running, queryLanguage }: Props) {
  const t = useTexts();
  const entries = entriesOf(criteria, ranked, result);
  const covered = coveredWishes(criteria).length;
  const hasFit = entries.some((entry) => entry.fit !== null);
  return (
    <section aria-labelledby="shortlist" className="grid gap-4">
      <div className="flex flex-wrap items-baseline justify-between gap-x-6">
        <h2 id="shortlist" className="display text-2xl sm:text-3xl">
          {t.shortlist.title}
        </h2>
        {hasFit && <p className="text-sm text-muted">{t.shortlist.fitHint}</p>}
      </div>
      {entries.length === 0 ? (
        <NoMatch criteria={criteria} />
      ) : (
        <>
          {result?.warning && <Notice role="alert">{warningMessage(result.warning, t)}</Notice>}
          {result?.justification_error && (
            <Notice role="alert">{justificationErrorMessage(result.justification_error, t)}</Notice>
          )}
          {ranked && covered === 0 && !result?.warning && <p>{orderLabel(ranked, covered, t)}</p>}
          {hasFit && covered > WISHES_IN_LIST && (
            <p className="text-sm text-muted">{t.shortlist.weakestOf(covered)}</p>
          )}
          <Players
            entries={entries}
            hasFit={hasFit}
            running={running}
            queryLanguage={queryLanguage}
          />
          <p className="max-w-[75ch] text-sm text-muted">{t.shortlist.hint}</p>
        </>
      )}
    </section>
  );
}

function Players({
  entries,
  hasFit,
  running,
  queryLanguage,
}: {
  entries: Entry[];
  hasFit: boolean;
  running: boolean;
  queryLanguage: Language | null;
}) {
  const t = useTexts();
  const isWide = useIsWide();
  const [selected, setSelected] = useState<number | null>(null);
  // Next to the list there is always room for one, while on a phone it would tear the list apart.
  const shown = selected ?? (isWide ? 0 : null);
  const entry = shown === null ? undefined : entries[shown];
  const details = entry && (
    <PlayerDetails entry={entry} pending={running} queryLanguage={queryLanguage} />
  );

  return (
    <div className="grid items-start gap-6 wide:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
      <div>
        {hasFit && (
          // Each row repeats it for screen readers.
          <p aria-hidden="true" className="px-3 pb-1 text-right text-sm text-muted">
            {t.shortlist.fit}
          </p>
        )}
        <ol aria-label={t.shortlist.players} className="border-b border-line">
          {entries.map((entry, index) => (
            // The order never changes while a shortlist is shown.
            <li key={index} className="border-t border-line">
              <button
                type="button"
                aria-current={isWide && index === shown ? "true" : undefined}
                aria-expanded={isWide ? undefined : index === shown}
                onClick={() => setSelected(!isWide && index === shown ? null : index)}
                className={`w-full border-l-4 px-3 py-3 text-left ${
                  index === shown ? "border-accent bg-raised" : "border-transparent hover:bg-panel"
                }`}
              >
                <PlayerRow entry={entry} rank={index + 1} queryLanguage={queryLanguage} />
              </button>
              {!isWide && index === shown && details}
            </li>
          ))}
        </ol>
      </div>
      {isWide && entry && (
        // Stays in view next to a long list. A new player starts at the top again.
        <div
          key={shown}
          // Can be focused, so that the keyboard can scroll it.
          role="group"
          aria-label={t.shortlist.detailsOf(entry.name)}
          tabIndex={0}
          className="sticky top-4 max-h-[calc(100dvh-2rem)] overflow-y-auto rounded-card"
        >
          {details}
        </div>
      )}
    </div>
  );
}

function NoMatch({ criteria }: { criteria: Criteria }) {
  const t = useTexts();
  return (
    <Notice>
      <p>{t.shortlist.nobody}</p>
      <ul className="mt-2 list-disc pl-5">
        {activeFilters(criteria, t).map(({ name, label, value }) => (
          <li key={name}>
            {label}: {value}
          </li>
        ))}
      </ul>
    </Notice>
  );
}
