import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import type { Criteria, Player, SearchResult, SearchStep } from "./api";
import { Search } from "./Search";

const CRITERIA: Criteria = {
  positions: ["left_back"],
  competitions: [],
  feet: [],
  min_age: null,
  max_age: 22,
  min_height_cm: null,
  max_height_cm: null,
  min_minutes: null,
  max_minutes: null,
  style: "He crosses a lot.",
  wishes: [
    {
      wish: "flankt viel",
      statistics: [{ statistic: "crosses_per_90", preferred: "high" }],
    },
    {
      wish: "sicher im Spielaufbau",
      statistics: [
        { statistic: "pass_accuracy", preferred: "high" },
        { statistic: "dangerous_losses_per_90", preferred: "low" },
      ],
    },
  ],
  not_applied: [],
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
      text: "He often crosses.",
      evidence: [
        {
          type: "statistic",
          statistic: "crosses_per_90",
          value: 3.2,
          is_rate: false,
          percentile: 81,
        },
        { type: "passage", text: "Crosses are his strength.", source: "synthetic_report" },
      ],
    },
  ],
  problem: null,
};

const AVAILABLE = { available: true, reason: null, max_query_length: 500 };

const USAGE = { model: "claude-test", input_tokens: 1000, output_tokens: 500, cost_usd: 0.01 };

function interpreted(criteria: Criteria): SearchStep {
  return { type: "interpreted", seconds: 3, criteria, usage: USAGE };
}

const FILTERED: SearchStep = {
  type: "filtered",
  seconds: 0.02,
  searchable: 198,
  filters: [
    { filter: "position", remaining: 35 },
    { filter: "age", remaining: 12 },
  ],
};

const RANKED: SearchStep = {
  type: "ranked",
  seconds: 0.05,
  embedder: "test-embedder",
  weakest_wish_weight: 0.5,
  mean_weight: 0.5,
  players: [
    {
      name: "F. Example",
      competition: "Serie A",
      total: 0.655,
      style: 1,
      wishes: [
        { total: 0.81, statistics: [0.81] },
        { total: 0.6, statistics: [0.9, 0.3] },
      ],
    },
  ],
};

/** A search whose messages the test sends one by one. */
function backendSends() {
  let controller: ReadableStreamDefaultController<Uint8Array>;
  const body = new ReadableStream<Uint8Array>({ start: (c) => void (controller = c) });
  vi.stubGlobal("fetch", (_url: string, init?: RequestInit) =>
    Promise.resolve(init?.method === "POST" ? new Response(body) : Response.json(AVAILABLE)),
  );
  const write = (text: string) => controller.enqueue(new TextEncoder().encode(text));
  return {
    write,
    send: (message: unknown) => write(JSON.stringify(message) + "\n"),
    close: () => controller.close(),
  };
}

/** Answers the question whether searching is possible, and then a search. */
function backendAnswers(availability: unknown, status = 200, result: unknown = null) {
  const fetch = vi.fn((_url: string, init?: RequestInit) =>
    Promise.resolve(
      init?.method !== "POST"
        ? Response.json(availability)
        : status === 200
          ? new Response(messages(result as SearchResult))
          : Response.json(result, { status }),
    ),
  );
  vi.stubGlobal("fetch", fetch);
  return fetch;
}

function messages(result: SearchResult): string {
  return [interpreted(result.criteria), { type: "finished", result }]
    .map((message) => JSON.stringify(message) + "\n")
    .join("");
}

function searchFor(query: string) {
  render(<Search />);
  fireEvent.change(screen.getByRole("textbox"), { target: { value: query } });
  fireEvent.click(screen.getByRole("button", { name: "Search" }));
}

function result(changes: Partial<SearchResult>): SearchResult {
  return {
    criteria: CRITERIA,
    shortlist: [PLAYER],
    justification_error: null,
    warning: null,
    ...changes,
  };
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("an example only fills in the field, and is gone once a search has started", async () => {
  const fetch = backendAnswers(AVAILABLE, 200, result({}));
  render(<Search />);
  const examples = within(screen.getByRole("list", { name: "Examples" })).getAllByRole("button");
  expect(examples).toHaveLength(3);

  fireEvent.click(examples[1]!);

  const field = screen.getByRole<HTMLTextAreaElement>("textbox");
  expect(field.value).toBe(examples[1]!.textContent);
  expect(document.activeElement).toBe(field);
  expect(fetch.mock.calls.filter(([, init]) => init?.method === "POST")).toEqual([]);

  fireEvent.click(screen.getByRole("button", { name: "Search" }));

  expect(screen.queryByRole("list", { name: "Examples" })).toBeNull();
  expect(await screen.findByRole("region", { name: "Shortlist" })).toBeTruthy();
});

test("says beforehand where the data comes from and that the reports are synthetic", () => {
  backendAnswers(AVAILABLE);

  render(<Search />);

  const note = screen.getByRole("note").textContent;
  expect(note).toContain("2017/18 season");
  expect(note).toContain("Wyscout");
  expect(note).toContain("reports are synthetic");
});

test("sends the query and shows how it was understood", async () => {
  const fetch = backendAnswers(AVAILABLE, 200, result({}));

  searchFor("Linksverteidiger unter 23");

  const criteria = await screen.findByRole("region", { name: "How the query was understood" });
  expect(criteria.textContent).toContain("Positionleft-back");
  expect(criteria.textContent).toContain("Ageat most 22 years");
  expect(criteria.textContent).toContain("He crosses a lot.");
  expect(criteria.textContent).toContain("flankt viel: high crosses per 90 minutes");
  expect(criteria.textContent).toContain(
    "sicher im Spielaufbau: high pass accuracy, low dangerous losses per 90 minutes",
  );
  expect(criteria.textContent).not.toContain("Could not be applied");
  expect(fetch.mock.lastCall?.[1]?.body).toBe('{"query":"Linksverteidiger unter 23"}');
});

test("shows each player with club, rationale and labelled evidence", async () => {
  backendAnswers(AVAILABLE, 200, result({}));

  searchFor("left-back");

  const player = await screen.findByRole("article");
  expect(within(player).getByRole("heading", { name: "F. Example" })).toBeTruthy();
  expect(player.textContent).toContain("Old Club and New Club, Serie A");
  expect(player.textContent).toContain("20 years");
  expect(player.textContent).toContain("He often crosses.");
  const evidence = within(player).getByRole("list", { name: "Evidence" });
  expect(evidence.textContent).toContain(
    "crosses per 90 minutes: 3.2 (higher than 81% of the other left-backs)",
  );
  expect(within(evidence).getByRole("figure").textContent).toBe(
    "Crosses are his strength.Synthetic report, generated from match statistics. Not written by a scout.",
  );
});

test("shows what could not be applied", async () => {
  const criteria: Criteria = { ...CRITERIA, positions: ["forward"], not_applied: ["on the left"] };
  backendAnswers(AVAILABLE, 200, result({ criteria }));

  searchFor("winger on the left");

  expect(await screen.findByText("Could not be applied, or only roughly:")).toBeDefined();
  expect(screen.getByText("on the left")).toBeDefined();
  expect(screen.getByText(/does not divide midfielders and forwards/)).toBeDefined();
});

test("warns if only the style could be used for the order", async () => {
  const criteria: Criteria = {
    ...CRITERIA,
    style: "He is composed.",
    wishes: [{ wish: "abgeklärt", statistics: [] }],
  };
  const backend = backendSends();
  searchFor("abgeklärter Linksverteidiger");

  backend.send(interpreted(criteria));
  backend.send(FILTERED);
  backend.send({
    ...RANKED,
    players: [{ name: "F. Example", competition: "Serie A", total: 1, style: 1, wishes: [] }],
  });
  backend.send({
    type: "finished",
    result: result({ criteria, warning: "ranked_by_style_alone" }),
  });

  const shortlist = await screen.findByRole("region", { name: "Shortlist" });
  expect(within(shortlist).getByRole("alert").textContent).toBe(
    "This order is less reliable. No statistic shows directly what the query asks for, so the players are only ranked by how similar their synthetic reports are to the playing style.",
  );
  expect(screen.getByText(/Only the style counts/)).toBeDefined();
  expect(shortlist.textContent).not.toContain("Fit");
  expect([...document.querySelectorAll("thead th")].map((header) => header.textContent)).toEqual([
    "Player",
    "Style",
  ]);
  const understood = screen.getByRole("region", { name: "How the query was understood" });
  expect(understood.textContent).toContain("abgeklärt: no statistic shows this directly");
});

test("names the active filters if nobody matches", async () => {
  backendAnswers(AVAILABLE, 200, result({ shortlist: [] }));

  searchFor("left-back under 23");

  const shortlist = await screen.findByRole("region", { name: "Shortlist" });
  expect(shortlist.textContent).toContain("No player passes all of these filters");
  expect(
    within(shortlist)
      .getAllByRole("listitem")
      .map((item) => item.textContent),
  ).toEqual(["Position: left-back", "Age: at most 22 years"]);
});

const BUDGET_SPENT =
  "The daily budget for the language model is spent. It is renewed at midnight UTC.";
const UNUSABLE_ANSWER = "The language model gave an unusable answer. Trying again may help.";
const MODEL_UNAVAILABLE = "The language model is unavailable at the moment. Try again later.";

test.each([
  ["budget_spent", `The rationales are missing. ${BUDGET_SPENT}`],
  ["unusable_answer", `The rationales are missing. ${UNUSABLE_ANSWER}`],
  ["language_model_unavailable", `The rationales are missing. ${MODEL_UNAVAILABLE}`],
  ["added_later", "The rationales are missing."],
])("says why all rationales are missing: %s", async (code, text) => {
  const changes = { justification_error: code } as Partial<SearchResult>;
  backendAnswers(AVAILABLE, 200, result(changes));

  searchFor("left-back");

  expect((await screen.findByRole("alert")).textContent).toBe(text);
});

test.each([
  ["not_written", "No rationale was written for this player."],
  [
    "claim_without_evidence",
    "The rationale was rejected, because it contains a claim without evidence.",
  ],
  [
    "unknown_evidence",
    "The rationale was rejected, because it refers to evidence that was not supplied.",
  ],
  [
    "number_as_word",
    "The rationale was rejected, because it states a number as a word, which cannot be checked.",
  ],
  [
    "unsupported_number",
    "The rationale was rejected, because it states a number that its evidence does not contain in this form.",
  ],
  ["added_later", "There is no rationale for this player."],
])("says why a player has no rationale: %s", async (problem, text) => {
  const rejected = { ...PLAYER, rationale: null, problem } as Player;
  backendAnswers(AVAILABLE, 200, result({ shortlist: [rejected] }));

  searchFor("left-back");

  const player = await screen.findByRole("article");
  expect(within(player).getByText(text)).toBeDefined();
});

test("a warning that is not known is still shown", async () => {
  const changes = { warning: "added_later" } as unknown as Partial<SearchResult>;
  backendAnswers(AVAILABLE, 200, result(changes));

  searchFor("left-back");

  expect((await screen.findByRole("alert")).textContent).toBe("This order is less reliable.");
});

test("a passage from a source that is not known is not shown without a label", async () => {
  const evidence = [{ type: "passage", text: "Crosses.", source: "added_later" }];
  const player = { ...PLAYER, rationale: [{ text: "He crosses.", evidence }] } as unknown as Player;
  backendAnswers(AVAILABLE, 200, result({ shortlist: [player] }));

  searchFor("left-back");

  expect((await screen.findByRole("figure")).textContent).toBe(
    "Crosses.Source unknown. The text may be synthetic.",
  );
});

const NOTHING_TO_SEARCH_FOR =
  "The query contains nothing to search for. Describe a player by position, age, competition, minutes, preferred foot, height or playing style.";

test.each([
  [
    429,
    { code: "rate_limited", minutes: 1 },
    "Too many searches from your address. Try again in 1 minute.",
  ],
  [
    429,
    { code: "rate_limited", minutes: 10 },
    "Too many searches from your address. Try again in 10 minutes.",
  ],
  [422, { code: "nothing_to_search_for", not_applied: [] }, NOTHING_TO_SEARCH_FOR],
  [
    422,
    { code: "nothing_to_search_for", not_applied: ["cheap", "fast"] },
    `${NOTHING_TO_SEARCH_FOR} Not available: cheap; fast.`,
  ],
  [
    503,
    { code: "no_reports" },
    "Search is unavailable, because no synthetic reports have been loaded yet.",
  ],
  [503, { code: "budget_spent" }, `Search failed. ${BUDGET_SPENT}`],
  [503, { code: "unusable_answer" }, `Search failed. ${UNUSABLE_ANSWER}`],
  [503, { code: "language_model_unavailable" }, `Search failed. ${MODEL_UNAVAILABLE}`],
  [503, { code: "added_later" }, "Search failed. Try again later."],
])("says why a search failed with status %i and %o", async (status, detail, text) => {
  backendAnswers(AVAILABLE, status, { detail });

  searchFor("left-back");

  expect((await screen.findByRole("alert")).textContent).toBe(text);
  expect(screen.getByRole("button", { name: "Search" }).hasAttribute("disabled")).toBe(false);
});

test("a failure without a readable reason is still reported", async () => {
  backendAnswers(AVAILABLE, 422, { detail: [{ type: "missing" }] });

  searchFor("left-back");

  expect((await screen.findByRole("alert")).textContent).toBe("Search failed. Try again later.");
});

test.each([
  ["no_api_key", "Search is unavailable, because no API key for the language model is configured."],
  ["no_reports", "Search is unavailable, because no synthetic reports have been loaded yet."],
  ["added_later", "Search is unavailable."],
])("says beforehand if search is unavailable: %s", async (reason, text) => {
  backendAnswers({ available: false, reason, max_query_length: 500 });

  render(<Search />);

  expect((await screen.findByRole("alert")).textContent).toBe(text);
  expect(screen.getByRole("button", { name: "Search" }).hasAttribute("disabled")).toBe(true);
});

test("a search in progress cannot be started again", async () => {
  vi.stubGlobal("fetch", () => new Promise(() => {}));

  searchFor("left-back");

  expect(screen.getByRole("status").textContent).toContain("Searching");
  expect(screen.getByRole("button", { name: "Search" }).hasAttribute("disabled")).toBe(true);
});

test("shows each step as soon as it is finished", async () => {
  const backend = backendSends();
  searchFor("left-back under 23");
  const steps = await screen.findByRole("region", { name: "What happens in the background" });
  const step = (number: number) => steps.querySelectorAll("ol > li")[number - 1]?.textContent;
  expect(step(1)).toContain("running…");

  backend.send(interpreted(CRITERIA));
  await screen.findByRole("region", { name: "How the query was understood" });
  expect(step(1)).toContain("3.00 s");
  expect(step(1)).toContain("claude-test: 1,000 tokens read, 500 written, $0.0100");
  expect(step(2)).toContain("running…");

  backend.send(FILTERED);
  const funnel = await screen.findByRole("list", { name: "Players left after each filter" });
  expect(
    within(funnel)
      .getAllByRole("listitem")
      .map((item) => item.textContent),
  ).toEqual(["Players with a report: 198", "after position: 35", "after age: 12"]);

  backend.send(RANKED);
  await screen.findByText(/The best 1 of 12 matching players/);
  expect(step(3)).toContain(
    "The wish that a player meets least counts 50%, the mean of all wishes 50%. The style only decides between players with equal points.",
  );
  expect(step(3)).toContain("The graph of strengths and weaknesses is not used.");
  const rows = steps.querySelectorAll("tr");
  const cells = (row?: Element) => [...(row?.children ?? [])].map((cell) => cell.textContent);
  expect(cells(rows[0])).toEqual([
    "Player",
    "Fit",
    "flankt viel (high crosses per 90 minutes)",
    "sicher im Spielaufbau (high pass accuracy, low dangerous losses per 90 minutes)",
    "Style",
  ]);
  expect(cells(rows[1])).toEqual(["F. Example", "66", "81", "60 (90, 30)", "100"]);
  expect(step(4)).toContain("running…");

  backend.send({ type: "justified", seconds: 8, usage: USAGE, accepted: 1 });
  backend.send({ type: "finished", result: result({}) });
  await screen.findByText("He often crosses.");
  expect(step(4)).toContain("1 of 1 rationales passed the check");
  expect(steps.textContent).not.toContain("running…");
});

test("understands messages that arrive in pieces", async () => {
  const backend = backendSends();
  searchFor("left-back");
  const message = JSON.stringify(interpreted(CRITERIA)) + "\n";

  backend.write(message.slice(0, 40));
  backend.write(message.slice(40) + JSON.stringify(FILTERED).slice(0, 10));

  expect(await screen.findByRole("region", { name: "How the query was understood" })).toBeDefined();
});

test("keeps the finished steps if a later one fails", async () => {
  const backend = backendSends();
  searchFor("cheap");

  backend.send(interpreted(CRITERIA));
  backend.send({ type: "failed", error: { code: "nothing_to_search_for", not_applied: [] } });

  expect((await screen.findByRole("alert")).textContent).toBe(NOTHING_TO_SEARCH_FOR);
  const steps = screen.getByRole("region", { name: "What happens in the background" });
  expect(steps.textContent).toContain("3.00 s");
  expect(steps.textContent).toContain("skipped");
  expect(steps.textContent).not.toContain("running…");
});

test("reports a search that breaks off", async () => {
  const backend = backendSends();
  searchFor("left-back");

  backend.send(interpreted(CRITERIA));
  backend.close();

  expect((await screen.findByRole("alert")).textContent).toBe("Search failed. Try again later.");
});
