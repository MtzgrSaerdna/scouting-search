export const LANGUAGES = ["de", "en"] as const;

export type Language = (typeof LANGUAGES)[number];

const STORAGE_KEY = "language";

/** What was chosen last time, otherwise what the browser prefers, otherwise English. */
export function initialLanguage(): Language {
  const preferred = window.navigator.languages.map((tag) => tag.split("-")[0]);
  return [remembered(), ...preferred].find(isLanguage) ?? "en";
}

export function rememberLanguage(language: Language): void {
  try {
    localStorage.setItem(STORAGE_KEY, language);
  } catch {
    // The browser may forbid it. The choice then lasts until the page is closed.
  }
}

function remembered(): string | null {
  try {
    return localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}

function isLanguage(text: string | null | undefined): text is Language {
  return LANGUAGES.some((language) => language === text);
}
