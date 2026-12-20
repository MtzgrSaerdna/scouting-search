import { useEffect, useState } from "react";
import { positionLabel } from "../search/labels";
import { sourceLabel } from "../search/messages";
import {
  fetchPlayersWithTraits,
  fetchTraits,
  type PlayerSummary,
  type Trait,
  type TraitsOfPlayer,
} from "./api";
import { allTraitsHref, searchHref, traitsHref, type TraitRoute } from "./route";
import "./traits.css";

/** Explores the graph of players and traits: from a player to the traits, and on to others. */
export function TraitExplorer({ route }: { route: TraitRoute }) {
  const { player } = route;
  return (
    <section className="traits">
      <p>
        <a href={searchHref}>Back to the search</a>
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
  const [players, setPlayers] = useState<PlayerSummary[] | "failed">();
  const [filter, setFilter] = useState("");

  useEffect(
    () => load((signal) => fetchPlayersWithTraits(signal), setPlayers, "failed" as const),
    [],
  );

  const wanted = searchable(filter.trim());
  return (
    <>
      <h2>Strengths and weaknesses</h2>
      {players === undefined && <p role="status">Loading players…</p>}
      {players === "failed" && <p role="alert">The players cannot be loaded at the moment.</p>}
      {Array.isArray(players) && players.length === 0 && (
        <p>No traits have been extracted from the synthetic reports yet.</p>
      )}
      {Array.isArray(players) && players.length > 0 && (
        <>
          <label>
            Name or club{" "}
            <input type="search" value={filter} onChange={(e) => setFilter(e.target.value)} />
          </label>
          <PlayerLinks
            players={players
              .filter((player) => searchable(describe(player)).includes(wanted))
              .sort((a, b) => a.name.localeCompare(b.name))}
          />
        </>
      )}
    </>
  );
}

function PlayerTraits({ id, competition }: { id: string; competition: string }) {
  const [found, setFound] = useState<TraitsOfPlayer | null | "failed">();

  useEffect(
    () => load((signal) => fetchTraits(id, competition, signal), setFound, "failed" as const),
    [id, competition],
  );

  return (
    <>
      <p>
        <a href={allTraitsHref}>All players with traits</a>
      </p>
      {found === undefined && <p role="status">Loading traits…</p>}
      {found === "failed" && <p role="alert">The traits cannot be loaded at the moment.</p>}
      {found === null && <p>No traits are known for this player.</p>}
      {found && found !== "failed" && (
        <>
          <h2>{found.player.name}</h2>
          <p>{details(found.player)}</p>
          <TraitList title="Strengths" kind="strength" found={found} />
          <TraitList title="Weaknesses" kind="weakness" found={found} />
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
  const traits = found.traits.filter((trait) => trait.kind === kind);
  return (
    <section aria-label={title}>
      <h3>{title}</h3>
      {traits.length === 0 && <p>None found in the synthetic report.</p>}
      {traits.map((trait) => (
        <article key={trait.name} aria-label={readable(trait.name)}>
          <h4>{readable(trait.name)}</h4>
          <figure>
            <blockquote>{trait.passage}</blockquote>
            <figcaption>{sourceLabel(found.source)}</figcaption>
          </figure>
          {trait.shared_by.length === 0 ? (
            <p>No other player shares this trait.</p>
          ) : (
            <details>
              <summary>
                Shared by {trait.shared_by.length} other{" "}
                {trait.shared_by.length === 1 ? "player" : "players"}
              </summary>
              <PlayerLinks players={trait.shared_by} />
            </details>
          )}
        </article>
      ))}
    </section>
  );
}

function PlayerLinks({ players }: { players: PlayerSummary[] }) {
  if (players.length === 0) return <p>No player matches.</p>;
  return (
    <ul>
      {players.map((player) => (
        <li key={`${player.player_id}/${player.competition}`}>
          <a href={traitsHref(player)}>{player.name}</a> ({details(player)})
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

function describe(player: PlayerSummary): string {
  return `${player.name} ${details(player)}`;
}

function details(player: PlayerSummary): string {
  return `${player.clubs.join(", ")}, ${positionLabel(player.position)}, ${player.competition}`;
}

function readable(name: string): string {
  const words = name.replaceAll("_", " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

/** Finds "Özil" also as "ozil". */
function searchable(text: string): string {
  return text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
}
