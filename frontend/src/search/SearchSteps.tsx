import type { ReactNode } from "react";
import type { Criteria, SearchStep } from "./api";
import { filterLabel, statisticsLabel } from "./labels";

type StepOf<Type extends SearchStep["type"]> = Extract<SearchStep, { type: Type }>;

interface Props {
  steps: SearchStep[];
  /** Whether more steps may follow. */
  running: boolean;
}

/** Shows what the search does in the background, while it does it. */
export function SearchSteps({ steps, running }: Props) {
  const find = <Type extends SearchStep["type"]>(type: Type) =>
    steps.find((step): step is StepOf<Type> => step.type === type);
  const interpreted = find("interpreted");
  const filtered = find("filtered");
  const ranked = find("ranked");
  const justified = find("justified");
  const nobodyMatches = filtered !== undefined && matches(filtered) === 0;

  const views = [
    {
      title: "Understand the query",
      active:
        "Claude turns the query into filters, a style description and wishes with statistics.",
      step: interpreted,
      details: interpreted && <UsageView usage={interpreted.usage} />,
    },
    {
      title: "Filter the database",
      active: "Postgres looks for the players who pass the filters.",
      step: filtered,
      details: filtered && <FilteredView step={filtered} />,
    },
    {
      title: "Rank the players",
      active: "The statistics decide, and the similarity of the reports to the style breaks ties.",
      step: ranked,
      details: ranked && interpreted && (
        <RankedView step={ranked} criteria={interpreted.criteria} matching={matches(filtered)} />
      ),
    },
    {
      title: "Write and check the rationales",
      active: "Claude explains the ranking from the evidence. This takes the longest.",
      step: justified,
      details: justified && (
        <>
          <p>
            {justified.accepted} of {ranked?.players.length} rationales passed the check that they
            only use the evidence supplied.
          </p>
          <UsageView usage={justified.usage} />
        </>
      ),
    },
  ];
  const current = views.findIndex((view) => !view.step);

  return (
    <section aria-labelledby="steps" className="steps">
      <h2 id="steps">What happens in the background</h2>
      <ol>
        {views.map(({ title, active, step, details }, index) => {
          const isActive = running && index === current && !nobodyMatches;
          return (
            <li key={title} className={step ? "finished" : isActive ? "active" : "open"}>
              <strong>{title}</strong>{" "}
              <span className="hint">
                {step
                  ? `${step.seconds.toFixed(2)} s`
                  : isActive
                    ? "running…"
                    : !running && "skipped"}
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
  return (
    <p className="hint">
      {usage.model}: {usage.input_tokens} tokens read, {usage.output_tokens} written, $
      {usage.cost_usd.toFixed(4)}
    </p>
  );
}

function FilteredView({ step }: { step: StepOf<"filtered"> }) {
  return (
    <ul aria-label="Players left after each filter">
      <Remaining label="Players with a report" count={step.searchable} of={step.searchable} />
      {step.filters.map(({ filter, remaining }) => (
        <Remaining
          key={filter}
          label={`after ${filterLabel(filter)}`}
          count={remaining}
          of={step.searchable}
        />
      ))}
    </ul>
  );
}

function Remaining({ label, count, of }: { label: string; count: number; of: number }) {
  return (
    <li>
      {label}: {count}
      <span className="bar" style={{ width: `${(100 * count) / Math.max(of, 1)}%` }} />
    </li>
  );
}

interface RankedProps {
  step: StepOf<"ranked">;
  criteria: Criteria;
  matching: number;
}

function RankedView({ step, criteria, matching }: RankedProps) {
  const usesStyle = step.embedder !== null;
  const covered = criteria.wishes.filter((wish) => wish.statistics.length > 0);
  const usesStatistics = covered.length > 0;
  return (
    <>
      <p>
        The best {step.players.length} of {matching} matching players.{" "}
        {explain(usesStyle, covered.length, step)}
      </p>
      {usesStyle && (
        <p className="hint">
          Reports are compared by meaning: {step.embedder?.split("@")[0]} turns texts into vectors,
          and pgvector computes how close they are. The graph of strengths and weaknesses is not
          used.
        </p>
      )}
      {(usesStyle || usesStatistics) && (
        <details>
          <summary>Points of each player</summary>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th scope="col">Player</th>
                  <th scope="col">Total</th>
                  {covered.map((wish, index) => (
                    <th scope="col" key={index}>
                      {wish.wish} ({statisticsLabel(wish)})
                    </th>
                  ))}
                  {usesStyle && <th scope="col">Style</th>}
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
          <p className="hint">
            From 0 to 100, and more always fits better. A statistic counts as its percentile,
            reversed if a low value is wanted, and as 0 if there were too few attempts. A wish with
            two statistics counts as their mean, and they follow in brackets. Style: the share of
            the other matching players whose report is less similar.
          </p>
        </details>
      )}
    </>
  );
}

function explain(usesStyle: boolean, coveredWishes: number, step: StepOf<"ranked">): ReactNode {
  if (coveredWishes > 0) {
    const percent = (weight: number) => `${Math.round(100 * weight)}%`;
    const weights =
      coveredWishes === 1
        ? "Only the statistics count."
        : `The wish that a player meets least counts ${percent(step.weakest_wish_weight)}, the mean of all wishes ${percent(step.mean_weight)}.`;
    return usesStyle
      ? `${weights} The style only decides between players with equal points.`
      : weights;
  }
  if (usesStyle) return "Only the style counts, because no statistic shows a wish directly.";
  return "The query names no style, so those who played most come first.";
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
