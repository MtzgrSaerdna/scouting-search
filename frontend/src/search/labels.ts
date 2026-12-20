import type { Texts } from "../i18n/en";
import { textOf } from "../i18n/textOf";
import type { Criteria, FilterName, Foot, Position, Statistic, Wish } from "./api";
import type { Ranked } from "./ranking";

export function positionLabel(position: Position, t: Texts): string {
  return textOf(t.positions, position, t.unknown.position);
}

export function footLabel(foot: Foot, t: Texts): string {
  return textOf(t.feet, foot, t.unknown.foot);
}

export function statisticLabel(statistic: Statistic, t: Texts): string {
  return textOf(t.statistics, statistic, t.unknown.statistic);
}

/** Such as "high pass accuracy, low fouls per 90 minutes". */
export function statisticsLabel(wish: Wish, t: Texts): string {
  return wish.statistics.map((preference) => preferenceLabel(preference, t)).join(", ");
}

/** Such as "high pass accuracy". */
export function preferenceLabel(
  { statistic, preferred }: Wish["statistics"][number],
  t: Texts,
): string {
  return t.criteria.preference(statisticLabel(statistic, t), preferred);
}

/** What the order of the players depends on. */
export function orderLabel(ranked: Ranked, coveredWishes: number, t: Texts): string {
  const usesStyle = ranked.embedder !== null;
  if (coveredWishes === 0) return usesStyle ? t.steps.onlyStyle : t.steps.noStyle;
  const weights =
    coveredWishes === 1
      ? t.steps.onlyStatistics
      : t.steps.weights(100 * ranked.weakest_wish_weight, 100 * ranked.mean_weight);
  return usesStyle ? `${weights} ${t.steps.styleBreaksTies}` : weights;
}

/** Such as "after preferred foot". */
export function afterFilterLabel(filter: FilterName, t: Texts): string {
  return textOf(t.afterFilter, filter, t.unknown.afterFilter);
}

export interface Filter {
  name: FilterName;
  label: string;
  value: string;
}

/** The filters that restrict the search, in words. */
export function activeFilters(criteria: Criteria, t: Texts): Filter[] {
  const { or } = t.format;
  const age = range(criteria.min_age, criteria.max_age, t);
  const height = range(criteria.min_height_cm, criteria.max_height_cm, t);
  const values: Record<FilterName, string> = {
    position: or(criteria.positions.map((position) => positionLabel(position, t))),
    competition: or(criteria.competitions),
    age: age && t.criteria.years(age),
    height: height && `${height} cm`,
    foot: or(criteria.feet.map((foot) => footLabel(foot, t))),
    minutes: range(criteria.min_minutes, criteria.max_minutes, t),
  };
  return (Object.keys(values) as FilterName[])
    .map((name) => ({ name, label: t.filters[name], value: values[name] }))
    .filter((filter) => filter.value);
}

function range(min: number | null, max: number | null, t: Texts): string {
  const { number } = t.format;
  if (min !== null && max !== null) {
    return min === max ? number(min) : t.criteria.between(number(min), number(max));
  }
  if (min !== null) return t.criteria.atLeast(number(min));
  if (max !== null) return t.criteria.atMost(number(max));
  return "";
}
