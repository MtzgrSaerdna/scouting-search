import type { ReactNode } from "react";
import type { Language } from "../i18n/language";

interface Props {
  /** Null if it is unclear. */
  language: Language | null;
  children: ReactNode;
}

/** A text in the language of the scouting query, whatever the language of the interface. */
export function QueryText({ language, children }: Props) {
  // Empty means unknown. Without it, the language of the interface would be assumed.
  return <span lang={language ?? ""}>{children}</span>;
}
