import { useTexts } from "./context";
import { LANGUAGES, type Language } from "./language";

const NAMES: Record<Language, string> = { de: "Deutsch", en: "English" };

export function LanguageSwitch({ onChoose }: { onChoose: (language: Language) => void }) {
  const t = useTexts();
  return (
    <div role="group" aria-label={t.app.language} className="ml-auto flex gap-1">
      {LANGUAGES.map((language) => (
        <button
          key={language}
          type="button"
          lang={language}
          aria-label={NAMES[language]}
          aria-pressed={language === t.language}
          className="min-h-10 min-w-10 rounded-control text-sm text-muted hover:text-ink aria-pressed:bg-raised aria-pressed:font-semibold aria-pressed:text-ink"
          onClick={() => onChoose(language)}
        >
          {language.toUpperCase()}
        </button>
      ))}
    </div>
  );
}
