import { createContext, useContext } from "react";
import { de } from "./de";
import { en, type Texts } from "./en";
import type { Language } from "./language";

/** Both have the same type, so a text that is missing in one language fails the type check. */
export const TEXTS: Record<Language, Texts> = { de, en };

export const TextsContext = createContext<Texts>(en);

/** The texts of the app in the language of the interface. */
export function useTexts(): Texts {
  return useContext(TextsContext);
}
