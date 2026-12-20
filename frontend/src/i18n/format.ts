import type { Language } from "./language";

/** Writes numbers and lists as it is usual in a language. */
export function formatsOf(language: Language) {
  const decimals = (digits: number) => ({
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
  const number = new Intl.NumberFormat(language);
  const percent = new Intl.NumberFormat(language, { style: "percent", maximumFractionDigits: 1 });
  const seconds = new Intl.NumberFormat(language, decimals(2));
  const dollars = new Intl.NumberFormat(language, {
    style: "currency",
    currency: "USD",
    currencyDisplay: "narrowSymbol",
    ...decimals(4),
  });
  const and = new Intl.ListFormat(language, { type: "conjunction" });
  const or = new Intl.ListFormat(language, { type: "disjunction" });
  return {
    number: (value: number) => number.format(value),
    /** Of a value between 0 and 100. */
    percent: (value: number) => percent.format(value / 100),
    seconds: (value: number) => `${seconds.format(value)} s`,
    dollars: (value: number) => dollars.format(value),
    and: (items: string[]) => and.format(items),
    or: (items: string[]) => or.format(items),
  };
}
