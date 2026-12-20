import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { screenIsWide } from "../testSetup";
import type { Criteria, Player, RationaleProblem, SearchResult, SearchStep, Wish } from "./api";
import { Search } from "./Search";

const WISHES: Wish[] = [
  { wish: "crosses a lot", statistics: [{ statistic: "crosses_per_90", preferred: "high" }] },
  {
    wish: "safe in build-up",
    statistics: [
      { statistic: "pass_accuracy", preferred: "high" },
      { statistic: "dangerous_losses_per_90", preferred: "low" },
    ],
  },
  { wish: "rarely fouls", statistics: [{ statistic: "fouls_per_90", preferred: "low" }] },
  { wish: "scores goals", statistics: [{ statistic: "goals_per_90", preferred: "high" }] },
];

function criteria(wishes: Wish[], style = ""): Criteria {
  return {
    positions: ["left_back"],
    competitions: [],
    feet: [],
    min_age: null,
    max_age: null,
    min_height_cm: null,
    max_height_cm: null,
    min_minutes: null,
    max_minutes: null,
    style,
    wishes,
    not_applied: [],
  };
}

function player(name: string, changes: Partial<Player> = {}): Player {
  return {
    id: 1,
    name,
    clubs: [`Club of ${name}`],
    competition: "Serie A",
    position: "left_back",
    age: 20,
    foot: "left",
    height_cm: 181,
    minutes: 1500,
    rationale: [
      {
        text: `${name} often crosses.`,
        evidence: [{ type: "passage", text: "He crosses.", source: "synthetic_report" }],
      },
    ],
    problem: null,
    ...changes,
  };
}

type Points = { total: number; statistics: number[] }[];

function ranked(players: { name: string; total: number; wishes: Points }[]): SearchStep {
  return {
    type: "ranked",
    seconds: 0.05,
    embedder: null,
    weakest_wish_weight: 0.5,
    mean_weight: 0.5,
    players: players.map((p) => ({ ...p, competition: "Serie A", style: null })),
  };
}

const TWO_WISHES = criteria(WISHES.slice(0, 2));
const TWO_PLAYERS = ranked([
  {
    name: "A. First",
    total: 0.655,
    wishes: [
      { total: 0.81, statistics: [0.81] },
      { total: 0.6, statistics: [0.9, 0.3] },
    ],
  },
  {
    name: "B. Second",
    total: 0.45,
    wishes: [
      { total: 0.4, statistics: [0.4] },
      { total: 0.6, statistics: [0.5, 0.7] },
    ],
  },
]);

let send: (message: unknown) => Promise<void>;
let breakOff: () => Promise<void>;

function startSearch() {
  render(<Search />);
  fireEvent.change(screen.getByRole("textbox"), { target: { value: "left-back" } });
  fireEvent.click(screen.getByRole("button", { name: "Search" }));
}

async function interpretedAs(understood: Criteria) {
  const usage = { model: "claude-test", input_tokens: 1000, output_tokens: 500, cost_usd: 0.01 };
  await send({ type: "interpreted", seconds: 3, criteria: understood, usage });
}

async function finishesWith(shortlist: Player[], changes: Partial<SearchResult> = {}) {
  const nothingWrong = { justification_error: null, warning: null };
  const result = { criteria: TWO_WISHES, shortlist, ...nothingWrong, ...changes };
  await send({ type: "finished", result });
}

const shortlist = () => within(screen.getByRole("region", { name: "Shortlist" }));
const rows = () =>
  within(shortlist().getByRole("list", { name: "Players, best match first" })).getAllByRole(
    "button",
  );
const details = () => screen.getByRole("article");

beforeEach(() => {
  let controller: ReadableStreamDefaultController<Uint8Array>;
  const body = new ReadableStream<Uint8Array>({ start: (c) => void (controller = c) });
  vi.stubGlobal("fetch", (_url: string, init?: RequestInit) =>
    Promise.resolve(
      init?.method === "POST"
        ? new Response(body)
        : Response.json({ available: true, reason: null, max_query_length: 500 }),
    ),
  );
  const settle = () => act(() => new Promise<void>((resolve) => setTimeout(resolve)));
  send = (message) => {
    controller.enqueue(new TextEncoder().encode(JSON.stringify(message) + "\n"));
    return settle();
  };
  breakOff = () => {
    controller.close();
    return settle();
  };
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  screenIsWide(true);
});

test("names and points appear with the ranking, and the rest follows with the result", async () => {
  startSearch();
  await interpretedAs(TWO_WISHES);
  await send(TWO_PLAYERS);

  expect(rows()).toHaveLength(2);
  expect(rows()[0]!.textContent).toContain("A. First");
  expect(rows()[0]!.textContent).toContain("Fit: 66");
  expect(rows()[0]!.textContent).not.toContain("Club");
  expect(details().textContent).toContain("The rationale is being written and checked.");

  fireEvent.click(rows()[1]!);
  await finishesWith([player("A. First"), player("B. Second")]);

  expect(rows()[0]!.textContent).toContain("Club of A. First · 20 years");
  expect(details().textContent).toContain("B. Second often crosses.");
  expect(details().textContent).not.toContain("being written");
});

test("the selected player is shown next to the list", async () => {
  startSearch();
  await interpretedAs(TWO_WISHES);
  await send(TWO_PLAYERS);
  await finishesWith([player("A. First"), player("B. Second")]);
  expect(within(details()).getByRole("heading", { name: "A. First" })).toBeTruthy();

  fireEvent.click(rows()[1]!);

  expect(within(details()).getByRole("heading", { name: "B. Second" })).toBeTruthy();
  expect(rows().map((row) => row.getAttribute("aria-current"))).toEqual([null, "true"]);
  expect(details().closest("li")).toBeNull();
});

test("on a small screen, each player opens and closes within the list", async () => {
  screenIsWide(false);
  startSearch();
  await interpretedAs(TWO_WISHES);
  await send(TWO_PLAYERS);
  await finishesWith([player("A. First"), player("B. Second")]);
  expect(screen.queryByRole("article")).toBeNull();

  fireEvent.click(rows()[1]!);

  expect(details().closest("li")).toBe(rows()[1]!.closest("li"));
  expect(rows().map((row) => row.getAttribute("aria-expanded"))).toEqual(["false", "true"]);

  fireEvent.click(rows()[1]!);

  expect(screen.queryByRole("article")).toBeNull();
});

test("each wish has its points, and the weakest one is named", async () => {
  startSearch();
  await interpretedAs(TWO_WISHES);
  await send(TWO_PLAYERS);

  expect(rows()[0]!.textContent).toContain("crosses a lot81");
  expect(rows()[0]!.textContent).toContain("safe in build-up weakest wish60");
  expect(rows()[1]!.textContent).toContain("crosses a lot weakest wish40");

  const wishes = within(details()).getByRole("list", { name: "Wishes" });
  expect(wishes.textContent).toContain("safe in build-up weakest wish60");
  expect(wishes.textContent).toContain("high pass accuracy90");
  expect(wishes.textContent).toContain("low dangerous losses per 90 minutes30");
});

test("no wish is the weakest if there is only one, or if all have equal points", async () => {
  startSearch();
  await interpretedAs(TWO_WISHES);
  const equal = [
    { total: 0.6, statistics: [0.6] },
    { total: 0.6000000001, statistics: [0.9, 0.3] },
  ];
  await send(ranked([{ name: "A. First", total: 0.6, wishes: equal }]));

  expect(screen.queryByText("weakest wish")).toBeNull();
});

test("with more than three wishes, the list shows the weakest three and the details all", async () => {
  startSearch();
  await interpretedAs(criteria(WISHES));
  const points = [0.5, 0.9, 0.7, 0.2].map((total) => ({ total, statistics: [total, total] }));
  await send(ranked([{ name: "A. First", total: 0.4, wishes: points }]));

  const row = rows()[0]!.textContent;
  expect(row).toContain("crosses a lot50");
  expect(row).toContain("rarely fouls70");
  expect(row).toContain("scores goals weakest wish20");
  expect(row).not.toContain("safe in build-up");
  expect(shortlist().getByText(/three weakest of 4 wishes/)).toBeTruthy();
  expect(within(details()).getByRole("list", { name: "Wishes" }).textContent).toContain(
    "safe in build-up90",
  );
});

test("the weakest three are chosen by their exact points, even if these look equal", async () => {
  startSearch();
  await interpretedAs(criteria(WISHES));
  const points = [0.404, 0.403, 0.402, 0.396].map((total) => ({ total, statistics: [total] }));
  await send(ranked([{ name: "A. First", total: 0.4, wishes: points }]));

  expect(rows()[0]!.textContent).toContain("scores goals40");
  expect(rows()[0]!.textContent).not.toContain("crosses a lot");
});

test("a query without wishes leads to no fit, but to the reason for the order", async () => {
  startSearch();
  await interpretedAs(criteria([]));
  await send(ranked([{ name: "A. First", total: 0, wishes: [] }]));
  await finishesWith([player("A. First")], { criteria: criteria([]) });

  const section = screen.getByRole("region", { name: "Shortlist" });
  expect(section.textContent).toContain("those who played most come first");
  expect(section.textContent).not.toContain("Fit");
  expect(within(details()).queryByRole("list", { name: "Wishes" })).toBeNull();
});

test("a rejected rationale is visible in the list and does not cast doubt on the points", async () => {
  startSearch();
  await interpretedAs(TWO_WISHES);
  await send(TWO_PLAYERS);
  const problem: RationaleProblem = "unsupported_number";
  await finishesWith([player("A. First", { rationale: null, problem }), player("B. Second")]);

  expect(rows()[0]!.textContent).toContain("No rationale");
  expect(rows()[1]!.textContent).not.toContain("No rationale");
  expect(details().textContent).toContain("The rationale was rejected");
  expect(details().textContent).toContain("The order and the points do not depend on it.");
});

test("says if a rationale does not refer to any report", async () => {
  const text = "This rationale rests on statistics alone and cites no report.";
  startSearch();
  await interpretedAs(TWO_WISHES);
  await send(TWO_PLAYERS);
  const evidence = {
    type: "statistic",
    statistic: "crosses_per_90",
    value: 3.2,
    is_rate: false,
    percentile: 81,
  } as const;
  const rationale = [{ text: "He crosses.", evidence: [evidence] }];
  await finishesWith([player("A. First", { rationale }), player("B. Second")]);

  expect(details().textContent).toContain(text);
  fireEvent.click(rows()[1]!);
  expect(details().textContent).not.toContain(text);
});

const steps = () => screen.getByRole("region", { name: "What happens in the background" });
const stepsLine = () => steps().querySelector("summary")!;
const areStepsOpen = () => steps().querySelector("details")!.open;
const FILTERED: SearchStep = {
  type: "filtered",
  seconds: 0.02,
  searchable: 198,
  filters: [{ filter: "position", remaining: 33 }],
};

test("the steps make room for the shortlist, as one line that can be opened", async () => {
  startSearch();
  await interpretedAs(TWO_WISHES);
  await send(FILTERED);
  expect(areStepsOpen()).toBe(true);

  await send(TWO_PLAYERS);

  expect(areStepsOpen()).toBe(false);
  expect(stepsLine().textContent).toContain("Write and check the rationales: running…");

  fireEvent.click(stepsLine());
  expect(areStepsOpen()).toBe(true);
  await finishesWith([player("A. First"), player("B. Second")]);

  expect(areStepsOpen()).toBe(true);
  expect(stepsLine().textContent).toContain(
    "198 players with a report · 33 matching · 2 on the shortlist · 3.07 s",
  );
  expect(stepsLine().textContent).not.toContain("running");
});

test("the steps also collapse if nobody matches", async () => {
  startSearch();
  await interpretedAs(TWO_WISHES);
  await send({ ...FILTERED, filters: [{ filter: "position", remaining: 0 }] });
  await finishesWith([]);

  expect(areStepsOpen()).toBe(false);
  expect(stepsLine().textContent).toContain("0 matching · 0 on the shortlist");
});

test("the steps stay open if the search fails before the ranking", async () => {
  startSearch();
  await interpretedAs(TWO_WISHES);
  await breakOff();

  expect(areStepsOpen()).toBe(true);
});

test("the ranking stays if the search breaks off after it", async () => {
  startSearch();
  await interpretedAs(TWO_WISHES);
  await send(TWO_PLAYERS);
  await breakOff();

  expect(screen.getByRole("alert").textContent).toContain("Search failed.");
  expect(rows()).toHaveLength(2);
  expect(details().textContent).not.toContain("being written");
});
