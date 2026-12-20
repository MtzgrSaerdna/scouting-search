import { useEffect, useState } from "react";
import { useTexts } from "../i18n/context";
import type { Texts } from "../i18n/en";
import { textOf } from "../i18n/textOf";
import { positionLabel } from "../search/labels";
import { Passage } from "../search/Passage";
import {
  fetchPlayersWithTraits,
  fetchTraits,
  type PlayerSummary,
  type Trait,
  type TraitName,
  type TraitsOfPlayer,
} from "./api";
import { allTraitsHref, searchHref, traitsHref, type TraitRoute } from "./route";
import "./traits.css";

/** Explores the graph of players and traits: from a player to the traits, and on to others. */
export function TraitExplorer({ route }: { route: TraitRoute }) {
  const t = useTexts();
  const { player } = route;
  return (
    <section className="traits">
      <p>
        <a href={searchHref}>{t.explorer.back}</a>
      </p>
      {player ? (
        <PlayerTraits
          key={`${player.id}/${player.competition}`}
          id={player.id}
          competition={player.competition}
        />
      ) : (
        <PlayerList />
      )}
    </section>
  );
}

function PlayerList() {
  const t = useTexts();
  const [players, setPlayers] = useState<PlayerSummary[] | "failed">();
  const [filter, setFilter] = useState("");

  useEffect(
    () => load((signal) => fetchPlayersWithTraits(signal), setPlayers, "failed" as const),
    [],
  );

  const wanted = searchable(filter.trim());
  return (
    <>
      <h2>{t.explorer.title}</h2>
      {players === undefined && <p role="status">{t.explorer.loadingPlayers}</p>}
      {players === "failed" && <p role="alert">{t.explorer.playersFailed}</p>}
      {Array.isArray(players) && players.length === 0 && <p>{t.explorer.nothingExtracted}</p>}
      {Array.isArray(players) && players.length > 0 && (
        <>
          <label>
            {t.explorer.filter}{" "}
            <input type="search" value={filter} onChange={(e) => setFilter(e.target.value)} />
          </label>
          <PlayerLinks
            players={players
              .filter((player) => searchable(describe(player, t)).includes(wanted))
              .sort((a, b) => a.name.localeCompare(b.name, t.language))}
          />
        </>
      )}
    </>
  );
}

function PlayerTraits({ id, competition }: { id: string; competition: string }) {
  const t = useTexts();
  const [found, setFound] = useState<TraitsOfPlayer | null | "failed">();

  useEffect(
    () => load((signal) => fetchTraits(id, competition, signal), setFound, "failed" as const),
    [id, competition],
  );

  return (
    <>
      <p>
        <a href={allTraitsHref}>{t.explorer.all}</a>
      </p>
      {found === undefined && <p role="status">{t.explorer.loadingTraits}</p>}
      {found === "failed" && <p role="alert">{t.explorer.traitsFailed}</p>}
      {found === null && <p>{t.explorer.noneKnown}</p>}
      {found && found !== "failed" && (
        <>
          <h2>{found.player.name}</h2>
          <p>{details(found.player, t)}</p>
          <TraitList title={t.explorer.strengths} kind="strength" found={found} />
          <TraitList title={t.explorer.weaknesses} kind="weakness" found={found} />
        </>
      )}
    </>
  );
}

function TraitList({
  title,
  kind,
  found,
}: {
  title: string;
  kind: Trait["kind"];
  found: TraitsOfPlayer;
}) {
  const t = useTexts();
  const traits = found.traits.filter((trait) => trait.kind === kind);
  return (
    <section aria-label={title}>
      <h3>{title}</h3>
      {traits.length === 0 && <p>{t.explorer.noneFound}</p>}
      {traits.map((trait) => (
        <article key={trait.name} aria-label={traitLabel(trait.name, t)}>
          <h4>{traitLabel(trait.name, t)}</h4>
          <Passage text={trait.passage} source={found.source} />
          {trait.shared_by.length === 0 ? (
            <p>{t.explorer.notShared}</p>
          ) : (
            <details>
              <summary>{t.explorer.sharedBy(trait.shared_by.length)}</summary>
              <PlayerLinks players={trait.shared_by} />
            </details>
          )}
        </article>
      ))}
    </section>
  );
}

function PlayerLinks({ players }: { players: PlayerSummary[] }) {
  const t = useTexts();
  if (players.length === 0) return <p>{t.explorer.noMatch}</p>;
  return (
    <ul>
      {players.map((player) => (
        <li key={`${player.player_id}/${player.competition}`}>
          <a href={traitsHref(player)}>{player.name}</a> ({details(player, t)})
        </li>
      ))}
    </ul>
  );
}

/** Loads something for as long as the component is shown. Returns how to cancel it. */
function load<T, F>(
  fetchIt: (signal: AbortSignal) => Promise<T>,
  show: (result: T | F) => void,
  failed: F,
): () => void {
  const controller = new AbortController();
  fetchIt(controller.signal)
    .catch(() => failed)
    .then((result) => {
      if (!controller.signal.aborted) show(result);
    });
  return () => controller.abort();
}

function describe(player: PlayerSummary, t: Texts): string {
  return `${player.name} ${details(player, t)}`;
}

function details(player: PlayerSummary, t: Texts): string {
  return `${player.clubs.join(", ")}, ${positionLabel(player.position, t)}, ${player.competition}`;
}

function traitLabel(trait: TraitName, t: Texts): string {
  return textOf(t.traits, trait, t.unknown.trait);
}

/** Finds "Özil" also as "ozil". */
function searchable(text: string): string {
  return text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
}
