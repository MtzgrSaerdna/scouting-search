import type { ReactNode } from "react";
import { useTexts } from "../i18n/context";
import type { Position } from "./api";
import { Pitch } from "./Pitch";

interface Props {
  /** The name of the player as a heading, whose level depends on the page. */
  heading: ReactNode;
  competition: string;
  /** Unknown until the profile has arrived. */
  profile: { clubs: string[]; position: Position } | null;
  /** What else is said about the player. */
  children: ReactNode;
}

/** Says who a player is, above the details. */
export function PlayerHeader({ heading, competition, profile, children }: Props) {
  const t = useTexts();
  return (
    <div className="flex flex-wrap items-center justify-between gap-5 rounded-t-card bg-raised p-5 sm:flex-nowrap sm:p-7">
      <div className="grid gap-1">
        {heading}
        <p>{profile ? `${t.format.and(profile.clubs)}, ${competition}` : competition}</p>
        {children}
      </div>
      {profile && <Pitch position={profile.position} />}
    </div>
  );
}
