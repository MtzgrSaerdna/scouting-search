import { useTexts } from "../i18n/context";
import type { Language } from "../i18n/language";
import type { Criteria, Evidence, Player, SearchResult } from "./api";
import { activeFilters, footLabel, positionLabel, statisticLabel } from "./labels";
import { justificationErrorMessage, rationaleProblemMessage, warningMessage } from "./messages";
import { Passage } from "./Passage";
import { QueryText } from "./QueryText";
import { traitsHref } from "../traits/route";

interface Props {
  result: SearchResult;
  queryLanguage: Language | null;
}

export function Shortlist({ result, queryLanguage }: Props) {
  const t = useTexts();
  const { criteria, shortlist, justification_error, warning } = result;
  return (
    <section aria-labelledby="shortlist">
      <h2 id="shortlist">{t.shortlist.title}</h2>
      {shortlist.length === 0 ? (
        <NoMatch criteria={criteria} />
      ) : (
        <>
          <p className="hint">{t.shortlist.hint}</p>
          {warning && (
            <p role="alert" className="notice">
              {warningMessage(warning, t)}
            </p>
          )}
          {justification_error && (
            <p role="alert" className="notice">
              {justificationErrorMessage(justification_error, t)}
            </p>
          )}
          <ol>
            {shortlist.map((player) => (
              <li key={`${player.id} ${player.competition}`}>
                <PlayerView player={player} queryLanguage={queryLanguage} />
              </li>
            ))}
          </ol>
        </>
      )}
    </section>
  );
}

function NoMatch({ criteria }: { criteria: Criteria }) {
  const t = useTexts();
  return (
    <div className="notice">
      <p>{t.shortlist.nobody}</p>
      <ul>
        {activeFilters(criteria, t).map(({ name, label, value }) => (
          <li key={name}>
            {label}: {value}
          </li>
        ))}
      </ul>
    </div>
  );
}

function PlayerView({ player, queryLanguage }: { player: Player; queryLanguage: Language | null }) {
  const t = useTexts();
  const facts = [
    positionLabel(player.position, t),
    t.shortlist.age(player.age),
    player.height_cm && `${player.height_cm} cm`,
    player.foot && t.shortlist.foot(footLabel(player.foot, t)),
    t.shortlist.minutes(player.minutes),
  ];
  return (
    <article>
      <h3>
        {player.name}, {t.format.and(player.clubs)} ({player.competition})
      </h3>
      <p>{facts.filter(Boolean).join(" · ")}</p>
      <p>
        <a href={traitsHref({ player_id: player.id, competition: player.competition })}>
          {t.shortlist.traitsOf(player.name)}
        </a>
      </p>
      {player.problem && <p className="hint">{rationaleProblemMessage(player.problem, t)}</p>}
      {player.rationale?.map((claim, index) => (
        <div key={index} className="claim">
          <p>
            <QueryText language={queryLanguage}>{claim.text}</QueryText>
          </p>
          <ul aria-label={t.shortlist.evidence}>
            {claim.evidence.map((evidence, position) => (
              <li key={position}>
                <EvidenceView evidence={evidence} player={player} />
              </li>
            ))}
          </ul>
        </div>
      ))}
    </article>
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
      {statisticLabel(statistic, t)}: {is_rate ? t.format.percent(value) : t.format.number(value)} (
      {t.shortlist.comparison(percentile, positionLabel(player.position, t))})
    </>
  );
}
