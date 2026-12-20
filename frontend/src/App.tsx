import { useEffect, useLayoutEffect, useState } from "react";
import { fetchHealth, type Health } from "./health";
import { TEXTS, TextsContext } from "./i18n/context";
import type { Texts } from "./i18n/en";
import { initialLanguage, rememberLanguage, type Language } from "./i18n/language";
import { LanguageSwitch } from "./i18n/LanguageSwitch";
import { Search } from "./search/Search";
import { TraitExplorer } from "./traits/TraitExplorer";
import { Notice } from "./ui/Notice";
import { allTraitsHref, useTraitRoute } from "./traits/route";

export function App() {
  const [language, setLanguage] = useState(initialLanguage);
  const [health, setHealth] = useState<Health | "unreachable">();
  const traitRoute = useTraitRoute();
  const t = TEXTS[language];
  const problem = problemOf(health, t);

  useLayoutEffect(() => {
    document.documentElement.lang = language;
  }, [language]);

  useEffect(() => {
    const controller = new AbortController();
    fetchHealth(controller.signal)
      .catch(() => "unreachable" as const)
      .then((found) => {
        if (!controller.signal.aborted) setHealth(found);
      });
    return () => controller.abort();
  }, []);

  function choose(chosen: Language) {
    setLanguage(chosen);
    rememberLanguage(chosen);
  }

  return (
    <TextsContext value={t}>
      <div className="mx-auto flex min-h-dvh max-w-[82rem] flex-col px-4 sm:px-8">
        <header className="flex flex-wrap items-center gap-x-8 gap-y-1 py-4">
          <h1 className="display text-xl">Scouting Search</h1>
          <a
            href={allTraitsHref}
            aria-current={traitRoute ? "page" : undefined}
            className="order-last w-full py-2 text-muted hover:text-ink aria-[current]:text-ink sm:order-none sm:w-auto"
          >
            {t.app.exploreTraits}
          </a>
          <LanguageSwitch onChoose={choose} />
        </header>
        <main className="flex-1 py-4">
          <div role="status" className="mb-6 empty:hidden">
            {problem && <Notice>{problem}</Notice>}
          </div>
          {/* Only hidden, because a search costs money and its result should not be lost. */}
          <div hidden={traitRoute !== null}>
            <Search />
          </div>
          {traitRoute && <TraitExplorer route={traitRoute} />}
        </main>
        <footer className="mt-12 border-t border-line py-6 text-sm text-muted">
          <p className="max-w-[75ch]">
            {t.app.dataFrom}{" "}
            <a lang="en" href="https://doi.org/10.6084/m9.figshare.c.4415000">
              Soccer match event dataset
            </a>{" "}
            {t.app.dataBy} <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.
          </p>
        </footer>
      </div>
    </TextsContext>
  );
}

/** Null as long as nothing is known to be wrong. */
function problemOf(health: Health | "unreachable" | undefined, t: Texts): string | null {
  if (health === "unreachable") return t.app.unreachable;
  return health && health.database !== "ok" ? t.app.databaseUnavailable : null;
}
