import type { ReactNode } from "react";

interface Props {
  /** An alert interrupts a screen reader, so leave it out for what is not new or not urgent. */
  role?: "alert";
  children: ReactNode;
}

/** A warning or an error. */
export function Notice({ role, children }: Props) {
  return (
    <div
      role={role}
      className="flex gap-3 rounded-card border border-warning/50 bg-panel px-4 py-3 text-warning"
    >
      <WarningIcon />
      <div>{children}</div>
    </div>
  );
}

export function WarningIcon() {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 20 20"
      className="mt-[0.15em] size-[1.2em] shrink-0 fill-none stroke-current stroke-[1.8]"
    >
      <path d="M10 2.5 18.5 17h-17z" strokeLinejoin="round" />
      <path d="M10 8v4M10 14v1" strokeLinecap="round" />
    </svg>
  );
}
