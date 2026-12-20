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
        { type: "passage", text: "Crosses are his strength.", label: "Synthetic, not real." },
      ],
    },
  ],
  problem: null,
};

const AVAILABLE = { available: true, message: null, max_query_length: 500 };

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
  return { criteria: CRITERIA, shortlist: [PLAYER], message: null, warning: null, ...changes };
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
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
  expect(within(player).getByRole("heading").textContent).toBe(
    "F. Example, Old Club and New Club (Serie A)",
  );
  expect(player.textContent).toContain("20 years");
  expect(player.textContent).toContain("He often crosses.");
  const evidence = within(player).getByRole("list", { name: "Evidence" });
  expect(evidence.textContent).toContain(
    "crosses per 90 minutes: 3.2 (higher than 81% of the other left-backs)",
  );
  expect(within(evidence).getByRole("figure").textContent).toBe(
    "Crosses are his strength.Synthetic, not real.",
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
  backend.send({ type: "finished", result: result({ criteria, warning: "Less reliable." }) });

  const shortlist = await screen.findByRole("region", { name: "Shortlist" });
  expect(within(shortlist).getByRole("alert").textContent).toBe("Less reliable.");
  expect(screen.getByText(/Only the style counts/)).toBeDefined();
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

test("says why rationales are missing", async () => {
  const rejected = { ...PLAYER, rationale: null, problem: "The rationale was rejected." };
  backendAnswers(AVAILABLE, 200, result({ shortlist: [rejected], message: "Budget is spent." }));

  searchFor("left-back");

  expect((await screen.findByRole("alert")).textContent).toBe("Budget is spent.");
  expect(screen.getByRole("article").textContent).toContain("The rationale was rejected.");
});

test.each([429, 503])("shows the reason given with status %i", async (status) => {
  backendAnswers(AVAILABLE, status, { detail: "Not now, because of this." });

  searchFor("left-back");

  expect((await screen.findByRole("alert")).textContent).toBe("Not now, because of this.");
  expect(screen.getByRole("button").hasAttribute("disabled")).toBe(false);
});

test("a failure without a readable reason is still reported", async () => {
  backendAnswers(AVAILABLE, 422, { detail: [{ type: "missing" }] });

  searchFor("left-back");

  expect((await screen.findByRole("alert")).textContent).toBe("Search failed. Try again later.");
});

test("says beforehand if search is unavailable", async () => {
  backendAnswers({ available: false, message: "There is no key.", max_query_length: 500 });

  render(<Search />);

  expect((await screen.findByRole("alert")).textContent).toBe("There is no key.");
  expect(screen.getByRole("button").hasAttribute("disabled")).toBe(true);
});

test("a search in progress cannot be started again", async () => {
  vi.stubGlobal("fetch", () => new Promise(() => {}));

  searchFor("left-back");

  expect(screen.getByRole("status").textContent).toContain("Searching");
  expect(screen.getByRole("button").hasAttribute("disabled")).toBe(true);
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
  expect(step(1)).toContain("claude-test: 1000 tokens read, 500 written, $0.0100");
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
    "Total",
    "flankt viel (high crosses per 90 minutes)",
    "sicher im Spielaufbau (high pass accuracy, low dangerous losses per 90 minutes)",
    "Style",
  ]);
  expect(cells(rows[1])).toEqual(["F. Example", "66", "81", "60 (90, 30)", "100"]);
  expect(step(4)).toContain("running…");
  expect(screen.queryByRole("region", { name: "Shortlist" })).toBeNull();

  backend.send({ type: "justified", seconds: 8, usage: USAGE, accepted: 1 });
  backend.send({ type: "finished", result: result({}) });
  await screen.findByRole("region", { name: "Shortlist" });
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
  backend.send({ type: "failed", message: "Nothing to search for." });

  expect((await screen.findByRole("alert")).textContent).toBe("Nothing to search for.");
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
