import type { ReactNode } from "react";
import { Bar } from "../ui/Bar";

interface Props {
  children: ReactNode;
  points: number;
  accent?: boolean;
}

/** A label, a bar and its number. Lines below each other are aligned. */
export function PointsLine({ children, points, accent }: Props) {
  return (
    <span className="grid grid-cols-[minmax(0,1fr)_5rem_1.75rem] items-center gap-x-3 text-sm sm:grid-cols-[minmax(0,1fr)_9rem_1.75rem]">
      <span>{children}</span>
      <Bar percent={points} accent={accent} />
      <span className="text-right">{points}</span>
    </span>
  );
}
