import type { Texts } from "./en";
import { formatsOf } from "./format";

const format = formatsOf("de");

export const de: Texts = {
  language: "de",
  format,

  // Singular and plural are the same, see shortlist.comparison.
  positions: {
    goalkeeper: "Torhüter",
    left_back: "Linksverteidiger",
    right_back: "Rechtsverteidiger",
    centre_back: "Innenverteidiger",
    midfielder: "Mittelfeldspieler",
    forward: "Angreifer",
  },
  statistics: {
    goals_per_90: "Tore pro 90 Minuten",
    shots_per_90: "Schüsse pro 90 Minuten",
    shot_accuracy: "Schussgenauigkeit",
    assists_per_90: "Torvorlagen pro 90 Minuten",
    key_passes_per_90: "Schlüsselpässe pro 90 Minuten",
    passes_per_90: "Pässe pro 90 Minuten",
    pass_accuracy: "Passquote",
    progressive_passes_per_90: "raumgewinnende Pässe pro 90 Minuten",
    long_passes_per_90: "lange Pässe pro 90 Minuten",
    long_pass_accuracy: "Passquote bei langen Pässen",
    through_balls_per_90: "Steilpässe pro 90 Minuten",
    crosses_per_90: "Flanken pro 90 Minuten",
    cross_accuracy: "Flankenquote",
    dribbles_per_90: "Dribblings pro 90 Minuten",
    dribble_success_rate: "Erfolgsquote bei Dribblings",
    accelerations_per_90: "Antritte pro 90 Minuten",
    dangerous_losses_per_90: "gefährliche Ballverluste pro 90 Minuten",
    defensive_duels_per_90: "Defensivzweikämpfe pro 90 Minuten",
    defensive_duel_win_rate: "Zweikampfquote",
    aerial_duels_per_90: "Kopfballduelle pro 90 Minuten",
    aerial_duel_win_rate: "Erfolgsquote bei Kopfballduellen",
    interceptions_per_90: "abgefangene Bälle pro 90 Minuten",
    sliding_tackles_per_90: "Grätschen pro 90 Minuten",
    clearances_per_90: "Klärungen pro 90 Minuten",
    fouls_per_90: "Fouls pro 90 Minuten",
    saves_per_90: "Paraden pro 90 Minuten",
    save_rate: "Paradenquote",
    goals_conceded_per_90: "Gegentore pro 90 Minuten",
    goalkeeper_exits_per_90: "Herauslaufen pro 90 Minuten",
  },
  traits: {
    goalscoring: "Torgefahr",
    assisting: "Torvorlagen",
    chance_creation: "Herausspielen von Chancen",
    progressive_passing: "Raumgewinnende Pässe",
    through_balls: "Steilpässe",
    accurate_shooting: "Präzise Schüsse",
    inaccurate_shooting: "Unpräzise Schüsse",
    accurate_passing: "Präzises Passspiel",
    inaccurate_passing: "Unpräzises Passspiel",
    accurate_long_passing: "Präzise lange Pässe",
    inaccurate_long_passing: "Unpräzise lange Pässe",
    accurate_crossing: "Präzise Flanken",
    inaccurate_crossing: "Unpräzise Flanken",
    successful_dribbling: "Erfolgreiche Dribblings",
    unsuccessful_dribbling: "Erfolglose Dribblings",
    few_dangerous_losses: "Wenige gefährliche Ballverluste",
    many_dangerous_losses: "Viele gefährliche Ballverluste",
    wins_defensive_duels: "Gewinnt Defensivzweikämpfe",
    loses_defensive_duels: "Verliert Defensivzweikämpfe",
    wins_aerial_duels: "Gewinnt Kopfballduelle",
    loses_aerial_duels: "Verliert Kopfballduelle",
    few_fouls: "Wenige Fouls",
    many_fouls: "Viele Fouls",
    high_save_rate: "Hohe Paradenquote",
    low_save_rate: "Niedrige Paradenquote",
  },
  feet: { left: "links", right: "rechts", both: "beide" },
  filters: {
    position: "Position",
    competition: "Wettbewerb",
    age: "Alter",
    height: "Größe",
    foot: "Bevorzugter Fuß",
    minutes: "Gespielte Minuten",
  },
  afterFilter: {
    position: "nach Position",
    competition: "nach Wettbewerb",
    age: "nach Alter",
    height: "nach Größe",
    foot: "nach bevorzugtem Fuß",
    minutes: "nach gespielten Minuten",
  },
  unavailable: {
    no_api_key:
      "Die Suche ist nicht verfügbar, weil kein API-Schlüssel für das Sprachmodell eingerichtet ist.",
    no_reports:
      "Die Suche ist nicht verfügbar, weil noch keine synthetischen Berichte geladen wurden.",
  },
  languageModel: {
    budget_spent:
      "Das Tagesbudget für das Sprachmodell ist aufgebraucht. Um Mitternacht (UTC) wird es erneuert.",
    unusable_answer:
      "Das Sprachmodell hat eine unbrauchbare Antwort gegeben. Ein neuer Versuch kann helfen.",
    language_model_unavailable:
      "Das Sprachmodell ist im Moment nicht verfügbar. Bitte später erneut versuchen.",
  },
  rationaleProblems: {
    not_written: "Für diesen Spieler wurde keine Begründung geschrieben.",
    claim_without_evidence:
      "Die Begründung wurde verworfen, weil sie eine Aussage ohne Beleg enthält.",
    unknown_evidence:
      "Die Begründung wurde verworfen, weil sie sich auf einen Beleg bezieht, der nicht vorlag.",
    number_as_word:
      "Die Begründung wurde verworfen, weil sie eine Zahl als Wort nennt, was sich nicht prüfen lässt.",
    unsupported_number:
      "Die Begründung wurde verworfen, weil sie eine Zahl nennt, die in ihren Belegen so nicht vorkommt.",
  },
  warnings: {
    ranked_by_style_alone:
      "Diese Reihenfolge ist weniger verlässlich. Keine Statistik zeigt direkt, wonach gesucht wird. Deshalb zählt nur, wie sehr die synthetischen Berichte der gesuchten Spielweise ähneln.",
  },
  sources: {
    synthetic_report:
      "Synthetischer Bericht, aus Spielstatistiken erzeugt. Nicht von einem Scout geschrieben.",
  },
  unknown: {
    position: "unbekannte Position",
    statistic: "unbekannte Statistik",
    trait: "Unbekannte Eigenschaft",
    foot: "unbekannt",
    afterFilter: "nach einem unbekannten Filter",
    unavailable: "Die Suche ist nicht verfügbar.",
    rationaleProblem: "Für diesen Spieler gibt es keine Begründung.",
    warning: "Diese Reihenfolge ist weniger verlässlich.",
    source: "Quelle unbekannt. Der Text kann synthetisch sein.",
  },
  englishOriginal: "Englisches Original.",

  app: {
    language: "Sprache",
    unreachable: "Backend nicht erreichbar",
    databaseUnavailable: "Datenbank nicht verfügbar",
    exploreTraits: "Stärken und Schwächen erkunden",
    dataFrom: "Historische Daten der Saison 2017/18, zusammengefasst aus dem",
    dataBy: "von Luca Pappalardo und Emanuele Massucco, mit Daten von Wyscout, lizenziert unter",
  },

  search: {
    label: "Welchen Spieler suchst du?",
    examples: "Beispiele",
    exampleQueries: [
      "Linksverteidiger unter 23, der viel flankt und sicher im Spielaufbau ist",
      "Innenverteidiger, mindestens 1,88 m groß, der in der Luft dominiert",
      "Torwart, der mitspielt und zuverlässige Pässe spielt",
    ],
    about:
      "Enthält die Saison 2017/18 der Bundesliga, Premier League, La Liga, Serie A und Ligue 1, mit Statistiken aus dem offenen Datensatz von Wyscout. Die Scouting-Berichte sind synthetisch: aus diesen Statistiken erzeugt, nicht von Scouts geschrieben.",
    hint: "Auf Deutsch oder Englisch. Die Anfrage wird an Claude gesendet, ein Sprachmodell von Anthropic.",
    missing: "Bitte beschreibe zuerst einen Spieler.",
    submit: "Suchen",
    searching: "Die Suche läuft. Das kann bis zu zwei Minuten dauern.",
    failed: "Die Suche ist fehlgeschlagen.",
    tryLater: "Bitte später erneut versuchen.",
    rationalesMissing: "Die Begründungen fehlen.",
    rateLimited: (minutes) =>
      `Zu viele Suchen von deiner Adresse. Bitte in ${format.number(minutes)} ${minutes === 1 ? "Minute" : "Minuten"} erneut versuchen.`,
    nothingToSearchFor:
      "Die Anfrage enthält nichts, wonach gesucht werden kann. Beschreibe einen Spieler nach Position, Alter, Wettbewerb, Minuten, bevorzugtem Fuß, Größe oder Spielweise.",
    notAvailable: "Nicht verfügbar:",
  },

  criteria: {
    title: "So wurde die Anfrage verstanden",
    filters: "Filter",
    noFilters: "keine",
    wishes: "Wünsche (nur für die Reihenfolge)",
    noStatistic: "keine Statistik zeigt das direkt",
    style: "Spielweise (nur für die Reihenfolge)",
    notApplied: "Nicht oder nur grob berücksichtigt:",
    coarse:
      "Die Daten unterteilen Mittelfeldspieler und Angreifer nicht weiter, zum Beispiel in Flügelspieler oder defensive Mittelfeldspieler.",
    // After the name, because the adjective would depend on its gender and number otherwise.
    preference: (statistic, preferred) =>
      `${statistic} ${preferred === "high" ? "hoch" : "niedrig"}`,
    between: (min, max) => `${min} bis ${max}`,
    atLeast: (min) => `mindestens ${min}`,
    atMost: (max) => `höchstens ${max}`,
    years: (range) => `${range} Jahre`,
  },

  steps: {
    title: "Was im Hintergrund passiert",
    running: "läuft…",
    skipped: "übersprungen",
    interpret: "Anfrage verstehen",
    interpreting:
      "Claude macht aus der Anfrage Filter, eine Beschreibung der Spielweise und Wünsche mit Statistiken.",
    filter: "Datenbank filtern",
    filtering: "Postgres sucht die Spieler, die alle Filter erfüllen.",
    rank: "Spieler ordnen",
    ranking:
      "Die Statistiken entscheiden. Bei Gleichstand zählt, wie ähnlich die Berichte der Spielweise sind.",
    justify: "Begründungen schreiben und prüfen",
    justifying: "Claude erklärt die Reihenfolge anhand der Belege. Das dauert am längsten.",
    accepted: (accepted, all) =>
      `${format.number(accepted)} von ${format.number(all)} Begründungen haben die Prüfung bestanden, dass sie nur die vorgelegten Belege verwenden.`,
    usage: (model, read, written, dollars) =>
      `${model}: ${format.number(read)} Tokens gelesen, ${format.number(written)} geschrieben, ${format.dollars(dollars)}`,
    funnel: "Verbleibende Spieler nach jedem Filter",
    searchable: "Spieler mit Bericht",
    best: (shown, matching) =>
      `Die Besten: ${format.number(shown)} von ${format.number(matching)} passenden Spielern.`,
    onlyStatistics: "Nur die Statistiken zählen.",
    weights: (weakest, mean) =>
      `Der Wunsch, den ein Spieler am wenigsten erfüllt, zählt zu ${format.percent(weakest)}, der Mittelwert aller Wünsche zu ${format.percent(mean)}.`,
    styleBreaksTies: "Die Spielweise entscheidet nur zwischen Spielern mit gleich vielen Punkten.",
    onlyStyle: "Nur die Spielweise zählt, weil keine Statistik einen Wunsch direkt zeigt.",
    noStyle:
      "Die Anfrage nennt keine Spielweise. Deshalb stehen die Spieler mit den meisten Minuten oben.",
    embedder: (name) =>
      `Berichte werden nach ihrer Bedeutung verglichen: ${name} macht aus Texten Vektoren, und pgvector berechnet, wie nah sie sich sind. Der Graph der Stärken und Schwächen wird nicht verwendet.`,
    points: "Punkte der einzelnen Spieler",
    player: "Spieler",
    summary: (searchable, matching, shown) =>
      `${format.number(searchable)} Spieler mit Bericht · ${format.number(matching)} passend · ${format.number(shown)} auf der Shortlist`,
    style: "Spielweise",
    pointsHint:
      "Von 0 bis 100, und mehr passt immer besser. Eine Statistik zählt mit ihrem Perzentil, umgekehrt, wenn ein niedriger Wert gewünscht ist, und mit 0 bei zu wenigen Versuchen. Ein Wunsch mit zwei Statistiken zählt mit ihrem Mittelwert, und sie folgen in Klammern. Spielweise: der Anteil der anderen passenden Spieler, deren Bericht weniger ähnlich ist.",
  },

  shortlist: {
    title: "Shortlist",
    hint: "Die beste Übereinstimmung zuerst. Das Alter bezieht sich auf den 30. Juni 2018. Ein Vergleich mit anderen Spielern sagt, wie hoch ein Wert ist, nicht wie gut.",
    nobody: "Kein Spieler erfüllt alle diese Filter, und keiner davon wurde gelockert:",
    age: (years) => `${years} Jahre`,
    foot: (foot) => `bevorzugter Fuß: ${foot}`,
    minutes: (minutes) => `${format.number(minutes)} Minuten`,
    players: "Spieler, die beste Übereinstimmung zuerst",
    fit: "Passung zur Anfrage",
    fitOf: (points) => `Passung zur Anfrage: ${points} von 100`,
    fitHint:
      "Passung zur Anfrage von 0 bis 100: wie gut ein Spieler die Wünsche erfüllt, nicht wie gut er ist.",
    wishes: "Wünsche",
    weakest: "schwächster Wunsch",
    weakestOf: (all) =>
      `Die Liste zeigt je Spieler die drei schwächsten von ${all} Wünschen, die Details zeigen alle.`,
    pointsHint:
      "Punkte von 0 bis 100 vergleichen einen Spieler mit anderen auf seiner Position, und mehr passt immer besser zum Wunsch. 0 kann auch bedeuten, dass es zu wenige Versuche gab.",
    rationale: "Begründung",
    detailsOf: (player) => `Details zu ${player}`,
    rationalePending: "Die Begründung wird geschrieben und geprüft.",
    noRationale: "Ohne Begründung",
    orderUnaffected: "Reihenfolge und Punkte hängen nicht davon ab.",
    statisticsOnly: "Diese Begründung stützt sich nur auf Statistiken und zitiert keinen Bericht.",
    traitsOf: (player) => `Stärken und Schwächen von ${player}`,
    evidence: "Belege",
    comparison: (percentile, position) =>
      `höher als bei ${format.percent(percentile)} der anderen ${position}`,
  },

  explorer: {
    back: "Zurück zur Suche",
    title: "Stärken und Schwächen",
    loadingPlayers: "Spieler werden geladen…",
    playersFailed: "Die Spieler können im Moment nicht geladen werden.",
    nothingExtracted:
      "Aus den synthetischen Berichten wurden noch keine Stärken und Schwächen ermittelt.",
    filter: "Name oder Verein",
    noMatch: "Kein passender Spieler.",
    all: "Alle Spieler mit Stärken und Schwächen",
    loadingTraits: "Stärken und Schwächen werden geladen…",
    traitsFailed: "Die Stärken und Schwächen können im Moment nicht geladen werden.",
    noneKnown: "Für diesen Spieler sind keine Stärken und Schwächen bekannt.",
    strength: "Stärke",
    strengths: "Stärken",
    weakness: "Schwäche",
    weaknesses: "Schwächen",
    noneFound: "Im synthetischen Bericht wurden keine gefunden.",
    notShared: "Kein anderer Spieler teilt diese Eigenschaft.",
    sharedBy: (others) =>
      others === 1
        ? "Auch bei einem anderen Spieler"
        : `Auch bei ${format.number(others)} anderen Spielern`,
  },
};
