import type { Criteria } from "./api";
import { activeFilters, statisticLabel } from "./labels";

/** Shows how the query was understood, including what could not be used. */
export function CriteriaView({ criteria }: { criteria: Criteria }) {
  const filters = activeFilters(criteria);
  const isCoarse = criteria.positions.some(
    (position) => position === "midfielder" || position === "forward",
  );
  return (
    <section aria-labelledby="criteria">
      <h2 id="criteria">How the query was understood</h2>
      <dl>
        {filters.map(({ name, value }) => (
          <div key={name}>
            <dt>{name}</dt>
            <dd>{value}</dd>
          </div>
        ))}
        {filters.length === 0 && (
          <div>
            <dt>Filters</dt>
            <dd>none</dd>
          </div>
        )}
        {criteria.style && (
          <div>
            <dt>Playing style (for the order only)</dt>
            <dd>{criteria.style}</dd>
          </div>
        )}
        {criteria.statistics.length > 0 && (
          <div>
            <dt>Statistics (for the order only)</dt>
            <dd>
              {criteria.statistics
                .map(({ statistic, preferred }) => `${preferred} ${statisticLabel(statistic)}`)
                .join(", ")}
            </dd>
          </div>
        )}
      </dl>
      {criteria.not_applied.length > 0 && (
        <div className="notice">
          <p>Could not be applied, or only roughly:</p>
          <ul>
            {criteria.not_applied.map((wish, index) => (
              <li key={index}>{wish}</li>
            ))}
          </ul>
        </div>
      )}
      {isCoarse && (
        <p className="hint">
          The data does not divide midfielders and forwards any further, for example into wingers or
          defensive midfielders.
        </p>
      )}
    </section>
  );
}
