import { useTexts } from "../i18n/context";
import type { Language } from "../i18n/language";
import { WarningIcon } from "../ui/Notice";
import { PointsLine } from "./PointsLine";
import { QueryText } from "./QueryText";
import { weakest, type Entry } from "./ranking";
import { WeakestMark } from "./WeakestMark";

/** The texts say this number, see shortlist.weakestOf. */
export const WISHES_IN_LIST = 3;

interface Props {
  entry: Entry;
  rank: number;
  queryLanguage: Language | null;
}

/** A player in the list, as the content of a button. */
export function PlayerRow({ entry, rank, queryLanguage }: Props) {
  const t = useTexts();
  const { name, competition, profile, wishes, fit } = entry;
  return (
    <span className="grid grid-cols-[1.5rem_minmax(0,1fr)_auto] gap-x-3 gap-y-2">
      <span className="text-muted">{rank}</span>
      <span>
        <strong className="block font-semibold">{name}</strong>
        <span className="block text-sm text-muted">
          {profile
            ? `${t.format.and(profile.clubs)} · ${t.shortlist.age(profile.age)}`
            : competition}
        </span>
        {profile?.problem && (
          <span className="flex gap-1.5 text-sm text-warning">
            <WarningIcon />
            {t.shortlist.noRationale}
          </span>
        )}
      </span>
      {fit !== null && (
        <span className="text-muted">
          <span className="sr-only">{t.shortlist.fit}: </span>
          {fit}
        </span>
      )}
      {wishes.length > 0 && (
        <span className="col-span-full grid gap-1 sm:col-start-2">
          {weakest(wishes, WISHES_IN_LIST).map(({ wish, points, isWeakest }, index) => (
            <PointsLine key={index} points={points} accent={isWeakest}>
              <QueryText language={queryLanguage}>{wish.wish}</QueryText>
              {isWeakest && <WeakestMark />}
            </PointsLine>
          ))}
        </span>
      )}
    </span>
  );
}
