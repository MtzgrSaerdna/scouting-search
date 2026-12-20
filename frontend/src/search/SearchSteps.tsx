import { useTexts } from "../i18n/context";
import type { Texts } from "../i18n/en";
import type { Language } from "../i18n/language";
import type { Criteria, SearchStep } from "./api";
import { afterFilterLabel, statisticsLabel } from "./labels";
import { QueryText } from "./QueryText";

type StepOf<Type extends SearchStep["type"]> = Extract<SearchStep, { type: Type }>;

interface Props {
  steps: SearchStep[];
  /** Whether more steps may follow. */
  running: boolean;
  queryLanguage: Language | null;
}

/** Shows what the search does in the background, while it does it. */
export function SearchSteps({ steps, running, queryLanguage }: Props) {
  const t = useTexts();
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
        <RankedView
          step={ranked}
          criteria={interpreted.criteria}
          matching={matches(filtered)}
          queryLanguage={queryLanguage}
        />
      ),
    },
    {
      name: "justify",
      title: t.steps.justify,
      active: t.steps.justifying,
      step: justified,
      details: justified && (
        <>
          <p>{t.steps.accepted(justified.accepted, ranked?.players.length ?? 0)}</p>
          <UsageView usage={justified.usage} />
        </>
      ),
    },
  ];
  const current = views.findIndex((view) => !view.step);

  return (
    <section aria-labelledby="steps" className="steps">
      <h2 id="steps">{t.steps.title}</h2>
      <ol>
        {views.map(({ name, title, active, step, details }, index) => {
          const isActive = running && index === current && !nobodyMatches;
          return (
            <li key={name} className={step ? "finished" : isActive ? "active" : "open"}>
              <strong>{title}</strong>{" "}
              <span className="hint">
                {step
                  ? t.format.seconds(step.seconds)
                  : isActive
                    ? t.steps.running
                    : !running && t.steps.skipped}
              </span>
              {isActive && <p className="hint">{active}</p>}
              {details}
            </li>
          );
        })}
      </ol>
    </section>
  );
}

function matches(step: StepOf<"filtered"> | undefined): number {
  return step ? (step.filters.at(-1)?.remaining ?? step.searchable) : 0;
}

function UsageView({ usage }: { usage: StepOf<"interpreted">["usage"] }) {
  const t = useTexts();
  return (
    <p className="hint">
      {t.steps.usage(usage.model, usage.input_tokens, usage.output_tokens, usage.cost_usd)}
    </p>
  );
}

function FilteredView({ step }: { step: StepOf<"filtered"> }) {
  const t = useTexts();
  return (
    <ul aria-label={t.steps.funnel}>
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
      <span className="bar" style={{ width: `${(100 * count) / Math.max(of, 1)}%` }} />
    </li>
  );
}

interface RankedProps {
  step: StepOf<"ranked">;
  criteria: Criteria;
  matching: number;
  queryLanguage: Language | null;
}

function RankedView({ step, criteria, matching, queryLanguage }: RankedProps) {
  const t = useTexts();
  const usesStyle = step.embedder !== null;
  const covered = criteria.wishes.filter((wish) => wish.statistics.length > 0);
  const usesStatistics = covered.length > 0;
  return (
    <>
      <p>
        {t.steps.best(step.players.length, matching)} {explain(usesStyle, covered.length, step, t)}
      </p>
      {step.embedder !== null && (
        <p className="hint">{t.steps.embedder(step.embedder.split("@")[0] ?? step.embedder)}</p>
      )}
      {(usesStyle || usesStatistics) && (
        <details>
          <summary>{t.steps.points}</summary>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th scope="col">{t.steps.player}</th>
                  <th scope="col">{t.steps.total}</th>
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
                {step.players.map((player) => (
                  <tr key={`${player.name} ${player.competition}`}>
                    <th scope="row">{player.name}</th>
                    <Points value={player.total} />
                    {player.wishes.map(({ total, statistics }, index) => (
                      <Points key={index} value={total} parts={statistics} />
                    ))}
                    {player.style !== null && <Points value={player.style} />}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="hint">{t.steps.pointsHint}</p>
        </details>
      )}
    </>
  );
}

function explain(
  usesStyle: boolean,
  coveredWishes: number,
  step: StepOf<"ranked">,
  t: Texts,
): string {
  if (coveredWishes > 0) {
    const weights =
      coveredWishes === 1
        ? t.steps.onlyStatistics
        : t.steps.weights(100 * step.weakest_wish_weight, 100 * step.mean_weight);
    return usesStyle ? `${weights} ${t.steps.styleBreaksTies}` : weights;
  }
  if (usesStyle) return t.steps.onlyStyle;
  return t.steps.noStyle;
}

function Points({ value, parts = [] }: { value: number; parts?: number[] }) {
  const points = (share: number) => Math.round(100 * share);
  return (
    <td>
      {points(value)}
      {parts.length > 1 && ` (${parts.map(points).join(", ")})`}
    </td>
  );
}
