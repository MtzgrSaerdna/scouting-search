import { useId } from "react";
import { useTexts } from "../i18n/context";
import type { Texts } from "../i18n/en";
import type { Language } from "../i18n/language";
import { traitsHref } from "../traits/route";
import { Bar } from "../ui/Bar";
import { Notice } from "../ui/Notice";
import type { Claim, Evidence, Player } from "./api";
import { footLabel, positionLabel, preferenceLabel, statisticLabel } from "./labels";
import { rationaleProblemMessage } from "./messages";
import { Passage } from "./Passage";
import { Pitch } from "./Pitch";
import { PointsLine } from "./PointsLine";
import { QueryText } from "./QueryText";
import type { Entry, WishPoints } from "./ranking";
import { WeakestMark } from "./WeakestMark";

interface Props {
  entry: Entry;
  /** Whether the profile and the rationale are still to come. */
  pending: boolean;
  queryLanguage: Language | null;
}

export function PlayerDetails({ entry, pending, queryLanguage }: Props) {
  const t = useTexts();
  const title = useId();
  const { name, competition, profile, wishes, fit } = entry;
  return (
    <article aria-labelledby={title} className="rounded-card bg-panel">
      <div className="flex flex-wrap items-center justify-between gap-5 rounded-t-card bg-raised p-5 sm:flex-nowrap sm:p-7">
        <div className="grid gap-1">
          <h3 id={title} className="display text-3xl sm:text-4xl">
            {name}
          </h3>
          <p>{profile ? `${t.format.and(profile.clubs)}, ${competition}` : competition}</p>
          {profile && <p className="text-sm text-muted">{factsOf(profile, t).join(" · ")}</p>}
          {fit !== null && <p className="mt-2 text-sm">{t.shortlist.fitOf(fit)}</p>}
        </div>
        {profile && <Pitch position={profile.position} />}
      </div>
      <div className="grid gap-8 p-5 sm:p-7">
        {wishes.length > 0 && <Wishes wishes={wishes} queryLanguage={queryLanguage} />}
        {pending && <p className="text-muted">{t.shortlist.rationalePending}</p>}
        {profile?.problem && (
          <Notice>
            <p>{rationaleProblemMessage(profile.problem, t)}</p>
            <p>{t.shortlist.orderUnaffected}</p>
          </Notice>
        )}
        {profile?.rationale && (
          <Rationale player={profile} claims={profile.rationale} queryLanguage={queryLanguage} />
        )}
        {profile && (
          <p>
            <a href={traitsHref({ player_id: profile.id, competition })}>
              {t.shortlist.traitsOf(name)}
            </a>
          </p>
        )}
      </div>
    </article>
  );
}

function factsOf(player: Player, t: Texts): string[] {
  return [
    positionLabel(player.position, t),
    t.shortlist.age(player.age),
    player.height_cm && `${player.height_cm} cm`,
    player.foot && t.shortlist.foot(footLabel(player.foot, t)),
    t.shortlist.minutes(player.minutes),
  ].filter((fact) => typeof fact === "string");
}

function Wishes({
  wishes,
  queryLanguage,
}: {
  wishes: WishPoints[];
  queryLanguage: Language | null;
}) {
  const t = useTexts();
  const title = useId();
  return (
    <section className="grid gap-4">
      <h4 id={title} className="display text-lg">
        {t.shortlist.wishes}
      </h4>
      <ul aria-labelledby={title} className="grid gap-5">
        {wishes.map(({ wish, points, statistics, isWeakest }, index) => (
          <li key={index} className="grid gap-1.5">
            <p className="flex justify-between gap-4 font-semibold">
              <span>
                <QueryText language={queryLanguage}>{wish.wish}</QueryText>
                {isWeakest && <WeakestMark />}
              </span>
              <span>{points}</span>
            </p>
            <Bar percent={points} accent={isWeakest} />
            <ul className="grid gap-1 text-sm text-muted">
              {wish.statistics.map((preference, position) => (
                <li key={preference.statistic}>
                  <PointsLine points={statistics[position] ?? 0}>
                    {preferenceLabel(preference, t)}
                  </PointsLine>
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ul>
      <p className="text-sm text-muted">{t.shortlist.pointsHint}</p>
    </section>
  );
}

function Rationale({
  player,
  claims,
  queryLanguage,
}: {
  player: Player;
  claims: Claim[];
  queryLanguage: Language | null;
}) {
  const t = useTexts();
  const citesReport = claims.some(({ evidence }) =>
    evidence.some(({ type }) => type === "passage"),
  );
  return (
    <section className="grid gap-4">
      <h4 className="display text-lg">{t.shortlist.rationale}</h4>
      {!citesReport && (
        <p className="rounded-card border border-dashed border-edge px-4 py-3 text-sm text-muted">
          {t.shortlist.statisticsOnly}
        </p>
      )}
      {claims.map((claim, index) => (
        <div key={index} className="grid gap-3 border-t border-line pt-4">
          <p className="text-lg">
            <QueryText language={queryLanguage}>{claim.text}</QueryText>
          </p>
          <ul aria-label={t.shortlist.evidence} className="grid gap-2 text-sm">
            {claim.evidence.map((evidence, position) => (
              <li key={position}>
                <EvidenceView evidence={evidence} player={player} />
              </li>
            ))}
          </ul>
        </div>
      ))}
    </section>
  );
}

function EvidenceView({ evidence, player }: { evidence: Evidence; player: Player }) {
  const t = useTexts();
  if (evidence.type === "passage") {
    return <Passage text={evidence.text} source={evidence.source} />;
  }
  const { statistic, value, is_rate, percentile } = evidence;
  return (
    <>
      {statisticLabel(statistic, t)}:{" "}
      <strong>{is_rate ? t.format.percent(value) : t.format.number(value)}</strong>{" "}
      <span className="text-muted">
        ({t.shortlist.comparison(percentile, positionLabel(player.position, t))})
      </span>
    </>
  );
}
