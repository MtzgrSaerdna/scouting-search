import type { ReactNode } from "react";
import type { Criteria, SearchStep } from "./api";
import { filterLabel, statisticLabel } from "./labels";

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
      active: "Claude turns the query into filters, a style description and statistics.",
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
      active: "The style is compared with the reports, and combined with the statistics.",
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
  const usesStatistics = criteria.statistics.length > 0;
  return (
    <>
      <p>
        The best {step.players.length} of {matching} matching players.{" "}
        {explain(usesStyle, usesStatistics, step)}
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
                  {usesStyle && <th scope="col">Style</th>}
                  {criteria.statistics.map(({ statistic, preferred }, index) => (
                    <th scope="col" key={index}>
                      {preferred} {statisticLabel(statistic)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {step.players.map((player) => (
                  <tr key={`${player.name} ${player.competition}`}>
                    <th scope="row">{player.name}</th>
                    <Points value={player.total} />
                    {player.style !== null && <Points value={player.style} />}
                    {player.statistics.map((value, index) => (
                      <Points key={index} value={value} />
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="hint">
            From 0 to 100, and more always fits better. Style: the share of the other matching
            players whose report is less similar. Statistics: the percentile, reversed if a low
            value is wanted. 0 can also mean that there were too few attempts.
          </p>
        </details>
      )}
    </>
  );
}

function explain(usesStyle: boolean, usesStatistics: boolean, step: StepOf<"ranked">): ReactNode {
  if (usesStyle && usesStatistics) {
    const percent = (weight: number) => `${Math.round(100 * weight)}%`;
    return `The style counts ${percent(step.style_weight)}, the statistics together ${percent(step.statistics_weight)}.`;
  }
  if (usesStyle) return "Only the style counts.";
  if (usesStatistics) return "Only the statistics count.";
  return "The query names no style, so those who played most come first.";
}

function Points({ value }: { value: number }) {
  return <td>{Math.round(100 * value)}</td>;
}
