import type { Language } from "../i18n/language";

// Only words that mean nothing in the other language, so not "in", "links" or "fast".
const WORDS: Record<Language, RegExp> = {
  de: /^(der|dem|des|das|und|oder|ist|sind|mit|ohne|für|von|vom|zum|zur|im|auf|aus|unter|über|bis|ab|ein|eine|einen|einem|einer|er|sich|seine[nrsm]?|sein|nicht|kein|keine|auch|nur|sehr|viel|viele|wenig|wenige|oft|selten|gut|gute[nrsm]?|starke[nrsm]?|sicher|sichere[nrsm]?|jung|junge[nrsm]?|schnell|schnelle[nrsm]?|groß|große[nrsm]?|günstig|billig|erfahren|erfahrene[nrsm]?|jahre|jahren|mindestens|höchstens|minuten|gewinnt|verliert|flankt|schießt|spielt|tore|pässe|bälle|rechts|linke[nrsm]?|rechte[nrsm]?|linksfuß|rechtsfuß|fuß|\p{L}*(verteidiger|verteidigung|stürmer|torwart|torhüter|mittelfeld|spieler|spiel|aufbau|zweikampf|zweikämpfe|zweikämpfen|kopfball|angreifer|flanken))$/u,
  en: /^(the|and|or|is|are|with|without|for|of|from|to|on|at|under|over|who|whose|that|a|he|his|him|not|no|only|very|much|many|lot|few|often|rarely|good|strong|safe|young|quick|tall|cheap|experienced|years|old|least|most|more|less|minutes|wins|loses|crosses|shoots|plays|goals|passes|passing|balls|left|right|footed|foot|back|backs|goalkeeper|keeper|defender|centre|center|midfield|midfielder|forward|striker|winger|player|build-up|duels|aerial|\p{L}+-(back|backs|footed|foot))$/u,
};

/** In which of the two languages a scouting query is written, and so the rationales, wishes and
 * what was not applied. The more of them are given, the surer it is. Null if it is unclear.
 *
 * The backend does not say it, because asking the language model would change its instructions. */
export function detectQueryLanguage(texts: string[]): Language | null {
  const words =
    texts
      .join(" ")
      .toLowerCase()
      .match(/[\p{L}-]+/gu) ?? [];
  const count = (language: Language) => words.filter((word) => WORDS[language].test(word)).length;
  // Player names can contain umlauts too, so these count no more than a word.
  const german = count("de") + words.filter((word) => /[äöüß]/.test(word)).length;
  const english = count("en");
  if (german === english) return null;
  return german > english ? "de" : "en";
}
