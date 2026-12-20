import type { Criteria, FilterName, Position, Wish } from "./api";

const POSITIONS: Record<Position, string> = {
  goalkeeper: "goalkeeper",
  left_back: "left-back",
  right_back: "right-back",
  centre_back: "centre-back",
  midfielder: "midfielder",
  forward: "forward",
};

export function positionLabel(position: Position): string {
  return POSITIONS[position];
}

/** Turns "crosses_per_90" into "crosses per 90 minutes". */
export function statisticLabel(name: string): string {
  return name.replaceAll("_", " ").replace(/per 90$/, "per 90 minutes");
}

/** Such as "high pass accuracy, low fouls per 90 minutes". */
export function statisticsLabel(wish: Wish): string {
  return wish.statistics
    .map(({ statistic, preferred }) => `${preferred} ${statisticLabel(statistic)}`)
    .join(", ");
}

export interface Filter {
  name: string;
  value: string;
}

const FILTERS: Record<FilterName, string> = {
  position: "position",
  competition: "competition",
  age: "age",
  height: "height",
  foot: "preferred foot",
  minutes: "minutes played",
};

export function filterLabel(filter: FilterName): string {
  return FILTERS[filter];
}

/** The filters that restrict the search, in words. */
export function activeFilters(criteria: Criteria): Filter[] {
  return [
    { name: "Position", value: criteria.positions.map(positionLabel).join(" or ") },
    { name: "Competition", value: criteria.competitions.join(" or ") },
    { name: "Age", value: range(criteria.min_age, criteria.max_age, "years") },
    { name: "Height", value: range(criteria.min_height_cm, criteria.max_height_cm, "cm") },
    { name: "Preferred foot", value: criteria.feet.join(" or ") },
    { name: "Minutes played", value: range(criteria.min_minutes, criteria.max_minutes) },
  ].filter((filter) => filter.value);
}

function range(min: number | null, max: number | null, unit = ""): string {
  let text = "";
  if (min !== null && max !== null) text = min === max ? `${min}` : `${min} to ${max}`;
  else if (min !== null) text = `at least ${min}`;
  else if (max !== null) text = `at most ${max}`;
  return text && unit ? `${text} ${unit}` : text;
}
