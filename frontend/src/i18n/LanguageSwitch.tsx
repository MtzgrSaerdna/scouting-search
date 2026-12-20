import { useTexts } from "./context";
import { LANGUAGES, type Language } from "./language";

const NAMES: Record<Language, string> = { de: "Deutsch", en: "English" };

export function LanguageSwitch({ onChoose }: { onChoose: (language: Language) => void }) {
  const t = useTexts();
  return (
    <div role="group" aria-label={t.app.language}>
      {LANGUAGES.map((language) => (
        <button
          key={language}
          type="button"
          lang={language}
          aria-label={NAMES[language]}
          aria-pressed={language === t.language}
          onClick={() => onChoose(language)}
        >
          {language.toUpperCase()}
        </button>
      ))}
    </div>
  );
}
