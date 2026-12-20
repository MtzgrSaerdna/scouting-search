import { useSyncExternalStore } from "react";

/** The same width as --breakpoint-wide in index.css. */
const WIDE = "(min-width: 60rem)";

/** Whether there is room for a list and the details next to it. */
export function useIsWide(): boolean {
  return useSyncExternalStore(subscribe, () => window.matchMedia(WIDE).matches);
}

function subscribe(onChange: () => void): () => void {
  const media = window.matchMedia(WIDE);
  media.addEventListener("change", onChange);
  return () => media.removeEventListener("change", onChange);
}
