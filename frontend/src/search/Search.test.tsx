import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import type { Criteria, Player, SearchResult } from "./api";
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
  statistics: [{ statistic: "crosses_per_90", preferred: "high" }],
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

/** Answers the question whether searching is possible, and then a search. */
function backendAnswers(availability: unknown, status = 200, result: unknown = null) {
  const fetch = vi.fn((_url: string, init?: RequestInit) =>
    Promise.resolve(
      init?.method === "POST" ? Response.json(result, { status }) : Response.json(availability),
    ),
  );
  vi.stubGlobal("fetch", fetch);
  return fetch;
}

function searchFor(query: string) {
  render(<Search />);
  fireEvent.change(screen.getByRole("textbox"), { target: { value: query } });
  fireEvent.click(screen.getByRole("button", { name: "Search" }));
}

function result(changes: Partial<SearchResult>): SearchResult {
  return { criteria: CRITERIA, shortlist: [PLAYER], message: null, ...changes };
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
  expect(criteria.textContent).toContain("high crosses per 90 minutes");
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
