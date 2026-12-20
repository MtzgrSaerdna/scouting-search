import { useTexts } from "../i18n/context";
import type { Language } from "../i18n/language";
import { Notice } from "../ui/Notice";
import type { Criteria } from "./api";
import { activeFilters, statisticsLabel } from "./labels";
import { QueryText } from "./QueryText";

const CHIP = "flex self-start flex-wrap gap-x-2 rounded-card bg-raised px-3 py-1.5";
const BLOCK = "grow basis-72 rounded-card bg-panel px-4 py-3";
const TERM = "text-muted";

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
    <section aria-labelledby="criteria" className="grid gap-3">
      <h2 id="criteria" className="text-sm text-muted">
        {t.criteria.title}
      </h2>
      <dl className="flex flex-wrap gap-2 text-sm">
        {filters.map(({ name, label, value }) => (
          <div key={name} className={CHIP}>
            <dt className={TERM}>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
        {filters.length === 0 && (
          <div className={CHIP}>
            <dt className={TERM}>{t.criteria.filters}</dt>
            <dd>{t.criteria.noFilters}</dd>
          </div>
        )}
        {criteria.wishes.length > 0 && (
          <div className={BLOCK}>
            <dt className={TERM}>{t.criteria.wishes}</dt>
            <dd>
              <ul className="grid gap-1">
                {criteria.wishes.map((wish, index) => (
                  <li key={index}>
                    <strong className="font-semibold">
                      <QueryText language={queryLanguage}>{wish.wish}</QueryText>:
                    </strong>{" "}
                    <span className="text-muted">
                      {statisticsLabel(wish, t) || t.criteria.noStatistic}
                    </span>
                  </li>
                ))}
              </ul>
            </dd>
          </div>
        )}
        {criteria.style && (
          <div className={BLOCK}>
            <dt className={TERM}>{t.criteria.style}</dt>
            <dd>
              <span lang="en">{criteria.style}</span>
              {t.englishOriginal && <p className="text-sm text-muted">{t.englishOriginal}</p>}
            </dd>
          </div>
        )}
      </dl>
      {criteria.not_applied.length > 0 && (
        <Notice>
          <p>{t.criteria.notApplied}</p>
          <ul className="list-disc pl-5 text-sm">
            {criteria.not_applied.map((wish, index) => (
              <li key={index}>
                <QueryText language={queryLanguage}>{wish}</QueryText>
              </li>
            ))}
          </ul>
        </Notice>
      )}
      {isCoarse && <p className="text-sm text-muted">{t.criteria.coarse}</p>}
    </section>
  );
}
