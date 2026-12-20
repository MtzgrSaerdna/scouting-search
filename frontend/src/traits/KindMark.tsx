import { useTexts } from "../i18n/context";
import type { Trait } from "./api";

/** A filled plus or an outlined minus. Neither red nor yellow, because a weakness is not an error. */
export function KindMark({ kind }: { kind: Trait["kind"] }) {
  const t = useTexts();
  const isStrength = kind === "strength";
  return (
    <svg
      role="img"
      aria-label={isStrength ? t.explorer.strength : t.explorer.weakness}
      viewBox="0 0 20 20"
      className="mt-[0.15em] size-[1.2em] shrink-0 fill-none stroke-[1.8]"
    >
      <rect
        x="1"
        y="1"
        width="18"
        height="18"
        rx="3"
        className={isStrength ? "fill-ink stroke-ink" : "stroke-muted"}
      />
      <path
        d={isStrength ? "M5.5 10h9M10 5.5v9" : "M5.5 10h9"}
        strokeLinecap="round"
        className={isStrength ? "stroke-ground" : "stroke-ink"}
      />
    </svg>
  );
}
