import type { Position } from "./api";

/** Where a position is on a pitch of 105 by 68 metres, attacking to the right: x, y, width, height. */
const ZONES: Record<Position, [number, number, number, number]> = {
  goalkeeper: [0, 20, 14, 28],
  left_back: [14, 0, 26, 18],
  right_back: [14, 50, 26, 18],
  centre_back: [14, 18, 22, 32],
  midfielder: [36, 8, 34, 52],
  forward: [70, 8, 28, 52],
};

/** Only a picture of the position, which is also given as text. */
export function Pitch({ position }: { position: Position }) {
  // The backend may be newer than this page and send a position that it does not know.
  const zone = (ZONES as Partial<typeof ZONES>)[position];
  return (
    <svg aria-hidden="true" viewBox="-1 -1 107 70" className="w-40 shrink-0 fill-none">
      {zone && (
        <rect x={zone[0]} y={zone[1]} width={zone[2]} height={zone[3]} className="fill-accent/60" />
      )}
      <g className="stroke-muted/60">
        <path d="M0 0h105v68H0zM52.5 0v68M0 14h16.5v40H0M105 14H88.5v40H105M0 25h5.5v18H0M105 25h-5.5v18H105" />
        <circle cx="52.5" cy="34" r="9.15" />
      </g>
    </svg>
  );
}
