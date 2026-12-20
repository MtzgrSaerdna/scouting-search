import { useEffect, useLayoutEffect, useState } from "react";
import { fetchHealth, type Health } from "./health";
import { TEXTS, TextsContext } from "./i18n/context";
import type { Texts } from "./i18n/en";
import { initialLanguage, rememberLanguage, type Language } from "./i18n/language";
import { LanguageSwitch } from "./i18n/LanguageSwitch";
import { Search } from "./search/Search";
import { TraitExplorer } from "./traits/TraitExplorer";
import { allTraitsHref, useTraitRoute } from "./traits/route";

export function App() {
  const [language, setLanguage] = useState(initialLanguage);
  const [health, setHealth] = useState<Health | "unreachable">();
  const traitRoute = useTraitRoute();
  const t = TEXTS[language];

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
      <header>
        <LanguageSwitch onChoose={choose} />
      </header>
      <main>
        <h1>Scouting Search</h1>
        <p role="status">{describe(health, t)}</p>
        {/* Only hidden, because a search costs money and its result should not be lost. */}
        <div hidden={traitRoute !== null}>
          <p>
            <a href={allTraitsHref}>{t.app.exploreTraits}</a>
          </p>
          <Search />
        </div>
        {traitRoute && <TraitExplorer route={traitRoute} />}
      </main>
      <footer>
        <p>
          {t.app.dataFrom}{" "}
          <a lang="en" href="https://doi.org/10.6084/m9.figshare.c.4415000">
            Soccer match event dataset
          </a>{" "}
          {t.app.dataBy} <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.
        </p>
      </footer>
    </TextsContext>
  );
}

function describe(health: Health | "unreachable" | undefined, t: Texts): string {
  if (health === undefined) return t.app.checking;
  if (health === "unreachable") return t.app.unreachable;
  return health.database === "ok" ? t.app.healthy(health.version) : t.app.databaseUnavailable;
}
