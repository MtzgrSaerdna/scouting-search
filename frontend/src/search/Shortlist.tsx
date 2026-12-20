import type { Criteria, Evidence, Player, SearchResult } from "./api";
import { activeFilters, positionLabel, statisticLabel } from "./labels";
import {
  justificationErrorMessage,
  rationaleProblemMessage,
  sourceLabel,
  warningMessage,
} from "./messages";
import { traitsHref } from "../traits/route";

export function Shortlist({ result }: { result: SearchResult }) {
  const { criteria, shortlist, justification_error, warning } = result;
  return (
    <section aria-labelledby="shortlist">
      <h2 id="shortlist">Shortlist</h2>
      {shortlist.length === 0 ? (
        <NoMatch criteria={criteria} />
      ) : (
        <>
          <p className="hint">
            Best match first. Ages refer to 30 June 2018. A comparison with other players says how
            high a value is, not how good.
          </p>
          {warning && (
            <p role="alert" className="notice">
              {warningMessage(warning)}
            </p>
          )}
          {justification_error && (
            <p role="alert" className="notice">
              {justificationErrorMessage(justification_error)}
            </p>
          )}
          <ol>
            {shortlist.map((player) => (
              <li key={`${player.id} ${player.competition}`}>
                <PlayerView player={player} />
              </li>
            ))}
          </ol>
        </>
      )}
    </section>
  );
}

function NoMatch({ criteria }: { criteria: Criteria }) {
  return (
    <div className="notice">
      <p>No player passes all of these filters, and none of them was relaxed:</p>
      <ul>
        {activeFilters(criteria).map(({ name, value }) => (
          <li key={name}>
            {name}: {value}
          </li>
        ))}
      </ul>
    </div>
  );
}

function PlayerView({ player }: { player: Player }) {
  const facts = [
    positionLabel(player.position),
    `${player.age} years`,
    player.height_cm && `${player.height_cm} cm`,
    player.foot && `preferred foot: ${player.foot}`,
    `${player.minutes} minutes`,
  ];
  return (
    <article>
      <h3>
        {player.name}, {player.clubs.join(" and ")} ({player.competition})
      </h3>
      <p>{facts.filter(Boolean).join(" · ")}</p>
      <p>
        <a href={traitsHref({ player_id: player.id, competition: player.competition })}>
          Strengths and weaknesses of {player.name}
        </a>
      </p>
      {player.problem && <p className="hint">{rationaleProblemMessage(player.problem)}</p>}
      {player.rationale?.map((claim, index) => (
        <div key={index} className="claim">
          <p>{claim.text}</p>
          <ul aria-label="Evidence">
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
  if (evidence.type === "passage") {
    return (
      <figure>
        <blockquote>{evidence.text}</blockquote>
        <figcaption>{sourceLabel(evidence.source)}</figcaption>
      </figure>
    );
  }
  const { statistic, value, is_rate, percentile } = evidence;
  return (
    <>
      {statisticLabel(statistic)}: {value}
      {is_rate && "%"} (higher than {percentile}% of the other {positionLabel(player.position)}s)
    </>
  );
}
