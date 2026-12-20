import { useEffect, useState } from "react";
import { useTexts } from "../i18n/context";
import type { Texts } from "../i18n/en";
import { textOf } from "../i18n/textOf";
import { Notice } from "../ui/Notice";
import { positionLabel } from "../search/labels";
import { Passage } from "../search/Passage";
import { PlayerHeader } from "../search/PlayerHeader";
import {
  fetchPlayersWithTraits,
  fetchTraits,
  type PlayerSummary,
  type Trait,
  type TraitName,
  type TraitsOfPlayer,
} from "./api";
import { KindMark } from "./KindMark";
import { allTraitsHref, searchHref, traitsHref, type TraitRoute } from "./route";

/** Easy to hit on a phone. */
const LINK = "inline-block py-2";

/** Explores the graph of players and traits: from a player to the traits, and on to others. */
export function TraitExplorer({ route }: { route: TraitRoute }) {
  const t = useTexts();
  const { player } = route;
  return (
    <section className="grid grid-cols-1 gap-5">
      <p className="flex flex-wrap gap-x-6">
        <a className={LINK} href={searchHref}>
          {t.explorer.back}
        </a>
        {player && (
          <a className={LINK} href={allTraitsHref}>
            {t.explorer.all}
          </a>
        )}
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
    <div className="grid max-w-[48rem] grid-cols-1 gap-5">
      <h2 className="display text-2xl sm:text-3xl">{t.explorer.title}</h2>
      {players === undefined && <p role="status">{t.explorer.loadingPlayers}</p>}
      {players === "failed" && <Notice role="alert">{t.explorer.playersFailed}</Notice>}
      {Array.isArray(players) && players.length === 0 && <p>{t.explorer.nothingExtracted}</p>}
      {Array.isArray(players) && players.length > 0 && (
        <>
          <label className="grid gap-1 text-muted">
            {t.explorer.filter}{" "}
            <input
              className="min-h-12 w-full rounded-control border border-edge bg-panel px-3 text-ink"
              type="search"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
            />
          </label>
          <PlayerLinks
            players={players
              .filter((player) => searchable(filterText(player, t)).includes(wanted))
              .sort((a, b) => a.name.localeCompare(b.name, t.language))}
          />
        </>
      )}
    </div>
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
      {found === undefined && <p role="status">{t.explorer.loadingTraits}</p>}
      {found === "failed" && <Notice role="alert">{t.explorer.traitsFailed}</Notice>}
      {found === null && <p>{t.explorer.noneKnown}</p>}
      {found && found !== "failed" && (
        <div className="rounded-card bg-panel">
          <PlayerHeader
            heading={<h2 className="display text-3xl sm:text-4xl">{found.player.name}</h2>}
            competition={found.player.competition}
            profile={found.player}
          >
            <p className="text-sm text-muted">{positionLabel(found.player.position, t)}</p>
          </PlayerHeader>
          <div className="grid grid-cols-1 items-start gap-8 p-5 sm:p-7 wide:grid-cols-2">
            <TraitList title={t.explorer.strengths} kind="strength" found={found} />
            <TraitList title={t.explorer.weaknesses} kind="weakness" found={found} />
          </div>
        </div>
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
    <section aria-label={title} className="grid grid-cols-1 gap-4">
      <h3 className="display text-lg">{title}</h3>
      {traits.length === 0 && <p>{t.explorer.noneFound}</p>}
      {traits.map((trait) => (
        <article
          key={trait.name}
          aria-label={traitLabel(trait.name, t)}
          className="grid grid-cols-1 gap-3 border-t border-line pt-4"
        >
          <h4 className="flex gap-2 text-lg font-semibold">
            <KindMark kind={kind} />
            {traitLabel(trait.name, t)}
          </h4>
          <Passage text={trait.passage} source={found.source} />
          {trait.shared_by.length === 0 ? (
            <p className="text-sm text-muted">{t.explorer.notShared}</p>
          ) : (
            <details>
              <summary className="py-2 text-sm text-muted hover:text-ink">
                {t.explorer.sharedBy(trait.shared_by.length)}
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
  const t = useTexts();
  if (players.length === 0) return <p>{t.explorer.noMatch}</p>;
  return (
    <ul className="divide-y divide-line border-y border-line">
      {players.map((player) => (
        <li
          key={`${player.player_id}/${player.competition}`}
          className="relative px-3 py-3 hover:bg-raised"
        >
          {/* The link covers the whole row, but is only called like the player. */}
          <a className="font-semibold after:absolute after:inset-0" href={traitsHref(player)}>
            {player.name}
          </a>{" "}
          <span className="block text-sm text-muted">{details(player, t)}</span>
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

/** What the filter looks at, with the commas that a scout would type. */
function filterText(player: PlayerSummary, t: Texts): string {
  const { name, clubs, position, competition } = player;
  return `${name} ${[...clubs, positionLabel(position, t), competition].join(", ")}`;
}

function details(player: PlayerSummary, t: Texts): string {
  return [t.format.and(player.clubs), positionLabel(player.position, t), player.competition].join(
    " · ",
  );
}

function traitLabel(trait: TraitName, t: Texts): string {
  return textOf(t.traits, trait, t.unknown.trait);
}

/** Finds "Özil" also as "ozil". */
function searchable(text: string): string {
  return text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
}
