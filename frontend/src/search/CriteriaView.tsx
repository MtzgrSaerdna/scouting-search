import { useTexts } from "../i18n/context";
import type { Language } from "../i18n/language";
import type { Criteria } from "./api";
import { activeFilters, statisticsLabel } from "./labels";
import { QueryText } from "./QueryText";

interface Props {
  criteria: Criteria;
  queryLanguage: Language | null;
}

/** Shows how the query was understood, including what could not be used. */
export function CriteriaView({ criteria, queryLanguage }: Props) {
  const t = useTexts();
  const filters = activeFilters(criteria, t);
  const isCoarse = criteria.positions.some(
    (position) => position === "midfielder" || position === "forward",
  );
  return (
    <section aria-labelledby="criteria">
      <h2 id="criteria">{t.criteria.title}</h2>
      <dl>
        {filters.map(({ name, label, value }) => (
          <div key={name}>
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
        {filters.length === 0 && (
          <div>
            <dt>{t.criteria.filters}</dt>
            <dd>{t.criteria.noFilters}</dd>
          </div>
        )}
        {criteria.wishes.length > 0 && (
          <div>
            <dt>{t.criteria.wishes}</dt>
            <dd>
              <ul>
                {criteria.wishes.map((wish, index) => (
                  <li key={index}>
                    <QueryText language={queryLanguage}>{wish.wish}</QueryText>:{" "}
                    {statisticsLabel(wish, t) || t.criteria.noStatistic}
                  </li>
                ))}
              </ul>
            </dd>
          </div>
        )}
        {criteria.style && (
          <div>
            <dt>{t.criteria.style}</dt>
            <dd>
              <span lang="en">{criteria.style}</span>
              {t.englishOriginal && <p className="hint">{t.englishOriginal}</p>}
            </dd>
          </div>
        )}
      </dl>
      {criteria.not_applied.length > 0 && (
        <div className="notice">
          <p>{t.criteria.notApplied}</p>
          <ul>
            {criteria.not_applied.map((wish, index) => (
              <li key={index}>
                <QueryText language={queryLanguage}>{wish}</QueryText>
              </li>
            ))}
          </ul>
        </div>
      )}
      {isCoarse && <p className="hint">{t.criteria.coarse}</p>}
    </section>
  );
}
