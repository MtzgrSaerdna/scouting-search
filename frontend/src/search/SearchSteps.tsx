import { useState } from "react";
import { useTexts } from "../i18n/context";
import type { Language } from "../i18n/language";
import type { Criteria, SearchStep } from "./api";
import { Bar } from "../ui/Bar";
import { afterFilterLabel, orderLabel, statisticsLabel } from "./labels";
import { QueryText } from "./QueryText";
import { coveredWishes, toPoints, type Ranked } from "./ranking";

type StepOf<Type extends SearchStep["type"]> = Extract<SearchStep, { type: Type }>;

const HINT = "text-sm text-muted";

interface Props {
  steps: SearchStep[];
  /** Whether more steps may follow. */
  running: boolean;
  /** Whether the shortlist needs the room. The steps can still be opened then. */
  collapsed: boolean;
  queryLanguage: Language | null;
}

/** Shows what the search does in the background, while it does it. */
export function SearchSteps({ steps, running, collapsed, queryLanguage }: Props) {
  const t = useTexts();
  /** Null until the Scout opens or closes them. */
  const [chosen, setChosen] = useState<boolean | null>(null);
  const isOpen = chosen ?? !collapsed;
  const find = <Type extends SearchStep["type"]>(type: Type) =>
    steps.find((step): step is StepOf<Type> => step.type === type);
  const interpreted = find("interpreted");
  const filtered = find("filtered");
  const ranked = find("ranked");
  const justified = find("justified");
  const nobodyMatches = filtered !== undefined && matches(filtered) === 0;

  const views = [
    {
      name: "interpret",
      title: t.steps.interpret,
      active: t.steps.interpreting,
      step: interpreted,
      details: interpreted && <UsageView usage={interpreted.usage} />,
    },
    {
      name: "filter",
      title: t.steps.filter,
      active: t.steps.filtering,
      step: filtered,
      details: filtered && <FilteredView step={filtered} />,
    },
    {
      name: "rank",
      title: t.steps.rank,
      active: t.steps.ranking,
      step: ranked,
      details: ranked && interpreted && (
        <RankedView step={ranked} criteria={interpreted.criteria} matching={matches(filtered)} />
      ),
    },
    {
      name: "justify",
      title: t.steps.justify,
      active: t.steps.justifying,
      step: justified,
      details: justified && (
        <>
          <p className="text-sm">
            {t.steps.accepted(justified.accepted, ranked?.players.length ?? 0)}
          </p>
          <UsageView usage={justified.usage} />
        </>
      ),
    },
  ];
  const current = nobodyMatches ? undefined : views.find((view) => !view.step);
  const seconds = steps.reduce((sum, step) => sum + step.seconds, 0);

  return (
    <section aria-label={t.steps.title} className="rounded-card bg-panel">
      <details open={isOpen}>
        <summary
          className="px-4 py-3 text-sm text-muted hover:text-ink"
          onClick={(event) => {
            event.preventDefault();
            setChosen(!isOpen);
          }}
        >
          {collapsed && filtered
            ? [
                t.steps.summary(
                  filtered.searchable,
                  matches(filtered),
                  ranked?.players.length ?? 0,
                ),
                running && current
                  ? `${current.title}: ${t.steps.running}`
                  : t.format.seconds(seconds),
              ].join(" · ")
            : t.steps.title}
        </summary>
        <ol className="grid gap-x-8 gap-y-6 px-4 pt-2 pb-5 sm:grid-cols-2 wide:grid-cols-4">
          {views.map((view) => {
            const { name, title, active, step, details } = view;
            const isActive = running && view === current;
            return (
              <li
                key={name}
                className={`grid content-start gap-2 border-t-2 pt-3 ${
                  isActive ? "border-accent" : step ? "border-edge" : "border-line text-muted"
                }`}
              >
                <div>
                  <strong
                    className={`font-semibold ${isActive ? "motion-safe:animate-pulse" : ""}`}
                  >
                    {title}
                  </strong>{" "}
                  <span className={HINT}>
                    {step
                      ? t.format.seconds(step.seconds)
                      : isActive
                        ? t.steps.running
                        : !running && t.steps.skipped}
                  </span>
                </div>
                {isActive && <p className={HINT}>{active}</p>}
                {details}
              </li>
            );
          })}
        </ol>
        {ranked && interpreted && (
          <PointsTable
            step={ranked}
            criteria={interpreted.criteria}
            queryLanguage={queryLanguage}
          />
        )}
      </details>
    </section>
  );
}

function matches(step: StepOf<"filtered"> | undefined): number {
  return step ? (step.filters.at(-1)?.remaining ?? step.searchable) : 0;
}

function UsageView({ usage }: { usage: StepOf<"interpreted">["usage"] }) {
  const t = useTexts();
  return (
    <p className={HINT}>
      {t.steps.usage(usage.model, usage.input_tokens, usage.output_tokens, usage.cost_usd)}
    </p>
  );
}

function FilteredView({ step }: { step: StepOf<"filtered"> }) {
  const t = useTexts();
  return (
    <ul aria-label={t.steps.funnel} className="grid gap-2 text-sm">
      <Remaining label={t.steps.searchable} count={step.searchable} of={step.searchable} />
      {step.filters.map(({ filter, remaining }) => (
        <Remaining
          key={filter}
          label={afterFilterLabel(filter, t)}
          count={remaining}
          of={step.searchable}
        />
      ))}
    </ul>
  );
}

function Remaining({ label, count, of }: { label: string; count: number; of: number }) {
  const t = useTexts();
  return (
    <li>
      {label}: {t.format.number(count)}
      <Bar percent={(100 * count) / Math.max(of, 1)} />
    </li>
  );
}

function RankedView({
  step,
  criteria,
  matching,
}: {
  step: Ranked;
  criteria: Criteria;
  matching: number;
}) {
  const t = useTexts();
  return (
    <div className="grid gap-2 text-sm">
      <p>
        {t.steps.best(step.players.length, matching)}{" "}
        {orderLabel(step, coveredWishes(criteria).length, t)}
      </p>
      {step.embedder !== null && (
        <p className={HINT}>{t.steps.embedder(step.embedder.split("@")[0] ?? step.embedder)}</p>
      )}
    </div>
  );
}

function PointsTable({
  step,
  criteria,
  queryLanguage,
}: {
  step: Ranked;
  criteria: Criteria;
  queryLanguage: Language | null;
}) {
  const t = useTexts();
  const usesStyle = step.embedder !== null;
  const covered = coveredWishes(criteria);
  const hasFit = covered.length > 0;
  if (!usesStyle && !hasFit) return null;
  return (
    <details className="border-t border-line px-4 py-3 text-sm">
      <summary className="py-1 text-muted hover:text-ink">{t.steps.points}</summary>
      {/* Can be focused, so that the keyboard can scroll it. */}
      <div
        role="group"
        aria-label={t.steps.points}
        tabIndex={0}
        className="my-2 overflow-x-auto [overflow-wrap:normal]"
      >
        <table className="text-left [&_td]:px-3 [&_td]:py-1.5 [&_td]:text-right [&_th]:min-w-24 [&_th]:px-3 [&_th]:py-1.5 [&_tr]:border-b [&_tr]:border-line">
          <thead className="align-bottom text-muted">
            <tr>
              <th scope="col">{t.steps.player}</th>
              {hasFit && <th scope="col">{t.shortlist.fit}</th>}
              {covered.map((wish, index) => (
                <th scope="col" key={index}>
                  <QueryText language={queryLanguage}>{wish.wish}</QueryText> (
                  {statisticsLabel(wish, t)})
                </th>
              ))}
              {usesStyle && <th scope="col">{t.steps.style}</th>}
            </tr>
          </thead>
          <tbody>
            {step.players.map((player, index) => (
              <tr key={index}>
                <th scope="row">{player.name}</th>
                {hasFit && <Points value={player.total} />}
                {player.wishes.map(({ total, statistics }, position) => (
                  <Points key={position} value={total} parts={statistics} />
                ))}
                {player.style !== null && <Points value={player.style} />}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className={`max-w-[75ch] ${HINT}`}>{t.steps.pointsHint}</p>
    </details>
  );
}

function Points({ value, parts = [] }: { value: number; parts?: number[] }) {
  return (
    <td>
      {toPoints(value)}
      {parts.length > 1 && ` (${parts.map(toPoints).join(", ")})`}
    </td>
  );
}
