import { useRef, useState, type FormEvent } from "react";
import { useTexts } from "../i18n/context";

interface Props {
  maxLength: number | undefined;
  /** Whether searching is not possible at all. */
  unavailable: boolean;
  searching: boolean;
  /** Whether to help with the first query. */
  showStart: boolean;
  onSearch: (query: string) => void;
}

export function QueryForm({ maxLength, unavailable, searching, showStart, onSearch }: Props) {
  const t = useTexts();
  const [query, setQuery] = useState("");
  const field = useRef<HTMLTextAreaElement>(null);

  function change(changed: string) {
    field.current?.setCustomValidity("");
    setQuery(changed);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!searching && query.trim()) onSearch(query);
  }

  return (
    <div className="grid grid-cols-1 gap-4">
      <form onSubmit={submit} className="grid gap-2">
        <label
          htmlFor="query"
          className={showStart ? "display text-2xl sm:text-3xl" : "text-muted"}
        >
          {t.search.label}
        </label>
        <div className="grid gap-2 rounded-card border border-edge bg-panel p-2 focus-within:border-accent sm:grid-cols-[minmax(0,1fr)_auto]">
          <textarea
            ref={field}
            id="query"
            rows={2}
            required
            maxLength={maxLength}
            aria-describedby="query-hint"
            disabled={unavailable}
            value={query}
            onChange={(event) => change(event.target.value)}
            // The browser would say it in its own language.
            onInvalid={(event) => event.currentTarget.setCustomValidity(t.search.missing)}
            className="w-full resize-y rounded-control px-3 py-2 text-lg"
          />
          <button
            type="submit"
            disabled={unavailable || searching}
            className="min-h-12 rounded-control bg-accent px-7 font-semibold text-on-accent hover:brightness-110 disabled:bg-raised disabled:text-muted disabled:brightness-100"
          >
            {t.search.submit}
          </button>
        </div>
        <p id="query-hint" className="text-sm text-muted">
          {t.search.hint}
        </p>
      </form>
      {showStart && !unavailable && (
        <section>
          <h2 id="examples" className="mb-2 text-sm text-muted">
            {t.search.examples}
          </h2>
          <ul aria-labelledby="examples" className="grid gap-2 wide:grid-cols-3">
            {t.search.exampleQueries.map((example) => (
              <li key={example}>
                <button
                  type="button"
                  onClick={() => {
                    change(example);
                    field.current?.focus();
                  }}
                  className="size-full min-h-12 rounded-card bg-raised px-4 py-3 text-left hover:bg-line"
                >
                  {example}
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
      {showStart && (
        <p role="note" className="max-w-[75ch] text-muted">
          {t.search.about}
        </p>
      )}
    </div>
  );
}
