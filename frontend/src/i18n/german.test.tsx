import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { App } from "../App";
import type { Criteria, Player, SearchResult, SearchStep } from "../search/api";
import type { TraitsOfPlayer } from "../traits/api";

const CRITERIA: Criteria = {
  positions: ["left_back", "right_back"],
  competitions: ["Serie A"],
  feet: ["left"],
  min_age: 18,
  max_age: 22,
  min_height_cm: 180,
  max_height_cm: null,
  min_minutes: 1500,
  max_minutes: null,
  style: "He crosses a lot.",
  wishes: [
    {
      wish: "flankt viel",
      statistics: [
        { statistic: "crosses_per_90", preferred: "high" },
        { statistic: "dangerous_losses_per_90", preferred: "low" },
      ],
    },
  ],
  not_applied: ["günstig"],
};

const PLAYER: Player = {
  id: 1,
  name: "F. Example",
  clubs: ["Old Club", "New Club"],
  competition: "Serie A",
  position: "left_back",
  age: 20,
  foot: "left",
  height_cm: 181,
  minutes: 1500,
  rationale: [
    {
      text: "Er flankt oft und ist dabei genau.",
      evidence: [
        {
          type: "statistic",
          statistic: "crosses_per_90",
          value: 3.2,
          is_rate: false,
          percentile: 81,
        },
        {
          type: "statistic",
          statistic: "cross_accuracy",
          value: 35.5,
          is_rate: true,
          percentile: 70,
        },
        { type: "passage", text: "Crosses are his strength.", source: "synthetic_report" },
      ],
    },
  ],
  problem: null,
};

const USAGE = { model: "claude-test", input_tokens: 1000, output_tokens: 500, cost_usd: 0.01 };

const STEPS: SearchStep[] = [
  { type: "interpreted", seconds: 3, criteria: CRITERIA, usage: USAGE },
  {
    type: "filtered",
    seconds: 0.02,
    searchable: 1628,
    filters: [{ filter: "foot", remaining: 12 }],
  },
  {
    type: "ranked",
    seconds: 0.05,
    embedder: "test-embedder",
    weakest_wish_weight: 0.5,
    mean_weight: 0.5,
    players: [
      {
        name: "F. Example",
        competition: "Serie A",
        total: 0.6,
        style: 1,
        wishes: [{ total: 0.6, statistics: [0.9, 0.3] }],
      },
    ],
  },
  { type: "justified", seconds: 8, usage: USAGE, accepted: 1 },
];

const RESULT: SearchResult = {
  criteria: CRITERIA,
  shortlist: [PLAYER],
  justification_error: null,
  warning: null,
};

const TRAITS: TraitsOfPlayer = {
  player: {
    player_id: 1,
    name: "F. Example",
    clubs: ["New Club"],
    position: "left_back",
    competition: "Serie A",
  },
  source: "synthetic_report",
  traits: [{ name: "few_fouls", kind: "strength", passage: "He rarely fouls.", shared_by: [] }],
};

let searches: number;

function backendAnswers(searchAnswer: () => Response) {
  vi.stubGlobal("fetch", (url: string) => {
    if (url === "/api/search/steps") {
      searches += 1;
      return Promise.resolve(searchAnswer());
    }
    const answers: Record<string, unknown> = {
      "/api/health": { status: "ok", version: "abc123", database: "ok" },
      "/api/search": { available: true, reason: null, max_query_length: 500 },
      "/api/traits/1/Serie%20A": TRAITS,
    };
    return Promise.resolve(Response.json(answers[url] ?? {}, { status: answers[url] ? 200 : 404 }));
  });
}

function finishesWith(result: SearchResult, steps = STEPS) {
  backendAnswers(
    () =>
      new Response(
        [...steps, { type: "finished", result }].map((m) => JSON.stringify(m) + "\n").join(""),
      ),
  );
}

function failsWith(error: unknown) {
  backendAnswers(() => Response.json({ detail: error }, { status: 503 }));
}

function searchInGerman(query: string) {
  render(<App />);
  fireEvent.change(screen.getByRole("textbox", { name: "Welchen Spieler suchst du?" }), {
    target: { value: query },
  });
  fireEvent.click(screen.getByRole("button", { name: "Suchen" }));
}

/** The language that assistive technology assumes for an element. */
const languageOf = (element: Element) => element.closest("[lang]")?.getAttribute("lang");

beforeEach(() => {
  searches = 0;
  localStorage.setItem("language", "de");
});

afterEach(() => {
  cleanup();
  localStorage.clear();
  vi.unstubAllGlobals();
  window.location.hash = "";
});

test("shows the search criteria in German", async () => {
  finishesWith(RESULT);

  searchInGerman("Außenverteidiger, der viel flankt");

  const criteria = await screen.findByRole("region", { name: "So wurde die Anfrage verstanden" });
  expect([...criteria.querySelectorAll("dl > div")].map((entry) => entry.textContent)).toEqual([
    "PositionLinksverteidiger oder Rechtsverteidiger",
    "WettbewerbSerie A",
    "Alter18 bis 22 Jahre",
    "Größemindestens 180 cm",
    "Bevorzugter Fußlinks",
    "Gespielte Minutenmindestens 1.500",
    "Wünsche (nur für die Reihenfolge)flankt viel: Flanken pro 90 Minuten hoch, gefährliche Ballverluste pro 90 Minuten niedrig",
    "Spielweise (nur für die Reihenfolge)He crosses a lot.Englisches Original.",
  ]);
  expect(criteria.textContent).toContain("Nicht oder nur grob berücksichtigt:günstig");
});

test("shows the steps of the search with numbers as they are written in German", async () => {
  finishesWith(RESULT);

  searchInGerman("Außenverteidiger, der viel flankt");

  await screen.findByRole("region", { name: "Shortlist" });
  const steps = screen.getByRole("region", { name: "Was im Hintergrund passiert" });
  expect(steps.textContent).toContain("3,00 s");
  expect(steps.textContent).toContain(
    "claude-test: 1.000 Tokens gelesen, 500 geschrieben, 0,0100\u00a0$",
  );
  expect(steps.textContent).toContain("Spieler mit Bericht: 1.628");
  expect(steps.textContent).toContain("nach bevorzugtem Fuß: 12");
  expect(steps.textContent).toContain(
    "Die Besten: 1 von 12 passenden Spielern. Nur die Statistiken zählen.",
  );
  expect(steps.textContent).toContain("1 von 1 Begründungen haben die Prüfung bestanden");
});

test("shows a player in German, with the passages as English originals", async () => {
  finishesWith(RESULT);

  searchInGerman("Außenverteidiger, der viel flankt");

  const player = await screen.findByRole("article");
  expect(player.textContent).toContain("Old Club und New Club, Serie A");
  expect(player.textContent).toContain("Passung zur Anfrage: 60 von 100");
  expect(player.textContent).toContain(
    "Linksverteidiger · 20 Jahre · 181 cm · bevorzugter Fuß: links · 1.500 Minuten",
  );
  const evidence = within(player).getByRole("list", { name: "Belege" });
  expect(
    within(evidence)
      .getAllByRole("listitem")
      .map((item) => item.textContent),
  ).toEqual([
    "Flanken pro 90 Minuten: 3,2 (höher als bei 81\u00a0% der anderen Linksverteidiger)",
    "Flankenquote: 35,5\u00a0% (höher als bei 70\u00a0% der anderen Linksverteidiger)",
    "Crosses are his strength.Synthetischer Bericht, aus Spielstatistiken erzeugt. Nicht von einem Scout geschrieben. Englisches Original.",
  ]);
  expect(languageOf(within(evidence).getByText("Crosses are his strength."))).toBe("en");
  expect(languageOf(within(evidence).getByText(/Englisches Original/))).toBe("de");
});

test("marks the language of the query in an interface in another language", async () => {
  finishesWith(RESULT);
  searchInGerman("Außenverteidiger, der viel flankt");
  await screen.findByRole("article");

  fireEvent.click(screen.getByRole("button", { name: "English" }));

  expect(languageOf(screen.getByText("Er flankt oft und ist dabei genau."))).toBe("de");
  expect(languageOf(screen.getByText("günstig"))).toBe("de");
  for (const wish of screen.getAllByText("flankt viel")) expect(languageOf(wish)).toBe("de");
  expect(languageOf(screen.getByText("He crosses a lot."))).toBe("en");
  expect(languageOf(screen.getByText(/comfortable|How the query was understood/))).toBe("en");
});

test("marks English wishes and rationales in the German interface", async () => {
  const criteria: Criteria = {
    ...CRITERIA,
    wishes: [{ ...CRITERIA.wishes[0]!, wish: "crosses a lot" }],
    not_applied: ["cheap"],
  };
  const claim = { ...PLAYER.rationale![0]!, text: "He often crosses." };
  finishesWith({ ...RESULT, criteria, shortlist: [{ ...PLAYER, rationale: [claim] }] }, [
    { type: "interpreted", seconds: 3, criteria, usage: USAGE },
  ]);

  searchInGerman("full-back who crosses a lot");

  expect(languageOf(await screen.findByText("He often crosses."))).toBe("en");
  expect(languageOf(screen.getByText("crosses a lot"))).toBe("en");
  expect(languageOf(screen.getByText("cheap"))).toBe("en");
});

test("switching the language keeps the search and what was opened", async () => {
  finishesWith(RESULT);
  searchInGerman("Außenverteidiger, der viel flankt");
  await screen.findByRole("article");
  const points = screen.getByText("Punkte der einzelnen Spieler").closest("details")!;
  points.open = true;

  fireEvent.click(screen.getByRole("button", { name: "English" }));

  expect(screen.getByText("Points of each player").closest("details")!.open).toBe(true);
  expect(screen.getByRole("article").textContent).toContain("3.2 (higher than 81% of the other");
  expect(screen.getByRole<HTMLTextAreaElement>("textbox").value).toBe(
    "Außenverteidiger, der viel flankt",
  );
  expect(searches).toBe(1);
});

test("switching the language while a search runs does not lose its result", async () => {
  let controller: ReadableStreamDefaultController<Uint8Array>;
  const body = new ReadableStream<Uint8Array>({ start: (c) => void (controller = c) });
  backendAnswers(() => new Response(body));
  searchInGerman("Außenverteidiger, der viel flankt");

  fireEvent.click(screen.getByRole("button", { name: "English" }));
  const last = JSON.stringify({ type: "finished", result: RESULT });
  controller!.enqueue(new TextEncoder().encode(last + "\n"));

  expect(await screen.findByRole("article")).toBeTruthy();
  expect(searches).toBe(1);
});

test.each([
  [
    { code: "rate_limited", minutes: 10 },
    "Zu viele Suchen von deiner Adresse. Bitte in 10 Minuten erneut versuchen.",
  ],
  [
    { code: "budget_spent" },
    "Die Suche ist fehlgeschlagen. Das Tagesbudget für das Sprachmodell ist aufgebraucht. Um Mitternacht (UTC) wird es erneuert.",
  ],
  [{ code: "added_later" }, "Die Suche ist fehlgeschlagen. Bitte später erneut versuchen."],
  [null, "Die Suche ist fehlgeschlagen. Bitte später erneut versuchen."],
])("says in German why a search failed: %o", async (error, text) => {
  failsWith(error);

  searchInGerman("Linksverteidiger");

  expect((await screen.findByRole("alert")).textContent).toBe(text);
});

test("marks the language of what is not available if there is nothing to search for", async () => {
  failsWith({ code: "nothing_to_search_for", not_applied: ["cheap", "from Spain"] });

  searchInGerman("cheap player from Spain");

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toMatch(
    /^Die Anfrage enthält nichts.*Nicht verfügbar: cheap; from Spain\.$/,
  );
  expect(languageOf(within(alert).getByText("cheap; from Spain"))).toBe("en");
});

test("names values in German that this page does not know", async () => {
  const unknown = {
    ...PLAYER,
    position: "libero",
    foot: "neither",
    rationale: null,
    problem: "added_later",
  } as unknown as Player;
  finishesWith({ ...RESULT, shortlist: [unknown] });

  searchInGerman("Libero");

  const player = await screen.findByRole("article");
  expect(player.textContent).toContain("unbekannte Position");
  expect(player.textContent).toContain("bevorzugter Fuß: unbekannt");
  expect(player.textContent).toContain("Für diesen Spieler gibt es keine Begründung.");
});

test("shows the traits of a player in German, with the passages as English originals", async () => {
  backendAnswers(() => new Response());
  window.location.hash = "#/traits/1/Serie%20A";

  render(<App />);

  const strengths = within(await screen.findByRole("region", { name: "Stärken" }));
  const trait = strengths.getByRole("article", { name: "Wenige Fouls" });
  expect(trait.textContent).toContain("Englisches Original.");
  expect(trait.textContent).toContain("Kein anderer Spieler teilt diese Eigenschaft.");
  expect(languageOf(within(trait).getByText("He rarely fouls."))).toBe("en");
  expect(screen.getByRole("region", { name: "Schwächen" }).textContent).toContain(
    "Im synthetischen Bericht wurden keine gefunden.",
  );
});

test("says in German that the traits cannot be loaded", async () => {
  vi.stubGlobal("fetch", () => Promise.reject(new TypeError("Failed to fetch")));
  window.location.hash = "#/traits/1/Serie%20A";

  render(<App />);

  expect((await screen.findByRole("alert")).textContent).toBe(
    "Die Stärken und Schwächen können im Moment nicht geladen werden.",
  );
  expect(screen.getByText("Backend nicht erreichbar")).toBeTruthy();
});

test("asks in German for a query, whatever the language of the browser", async () => {
  finishesWith(RESULT);

  searchInGerman("");

  const query = screen.getByRole<HTMLTextAreaElement>("textbox");
  expect(query.validationMessage).toBe("Bitte beschreibe zuerst einen Spieler.");
  expect(searches).toBe(0);

  fireEvent.change(query, { target: { value: "Linksverteidiger" } });
  fireEvent.click(screen.getByRole("button", { name: "Suchen" }));

  expect(await screen.findByRole("region", { name: "Shortlist" })).toBeTruthy();
});
