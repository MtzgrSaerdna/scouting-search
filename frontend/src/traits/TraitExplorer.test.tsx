import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { App } from "../App";
import type { SearchResult } from "../search/api";
import type { PlayerSummary, TraitsOfPlayer } from "./api";
import { traitsHref } from "./route";

const LABEL = "Synthetic report, generated from match statistics. Not written by a scout.";

function player(id: number, name: string, club: string): PlayerSummary {
  return {
    player_id: id,
    name,
    clubs: [club],
    position: "left_back",
    competition: "La Liga",
  };
}

const first = player(1, "A. Özil", "Club One");
const second = player(2, "A. Same", "Club Two");
const third = player(3, "A. Same", "Club Three");

const traitsOfFirst: TraitsOfPlayer = {
  player: first,
  source: "synthetic_report",
  traits: [
    {
      name: "few_fouls",
      kind: "strength",
      passage: "He rarely fouls.",
      shared_by: [third, second],
    },
    {
      name: "inaccurate_crossing",
      kind: "weakness",
      passage: "His crosses rarely arrive.",
      shared_by: [],
    },
  ],
};

const searchResult: SearchResult = {
  criteria: {
    positions: ["left_back"],
    competitions: [],
    feet: [],
    min_age: null,
    max_age: null,
    min_height_cm: null,
    max_height_cm: null,
    min_minutes: null,
    max_minutes: null,
    style: "",
    wishes: [],
    not_applied: [],
  },
  shortlist: [
    {
      id: first.player_id,
      name: first.name,
      clubs: first.clubs,
      competition: first.competition,
      position: "left_back",
      age: 20,
      foot: "left",
      height_cm: 181,
      minutes: 1500,
      rationale: null,
      problem: null,
    },
  ],
  justification_error: null,
  warning: null,
};

let answers: Record<string, Response>;

beforeEach(() => {
  answers = {
    "/api/search/steps": Response.json({ type: "finished", result: searchResult }),
    "/api/traits": Response.json([first, second, third]),
    "/api/traits/1/La%20Liga": Response.json(traitsOfFirst),
    "/api/traits/2/La%20Liga": Response.json({
      player: second,
      source: "synthetic_report",
      traits: [],
    }),
  };
  vi.stubGlobal("fetch", (url: string) =>
    Promise.resolve(
      answers[url]?.clone() ??
        (url === "/api/health"
          ? Response.json({ status: "ok", version: "test", database: "ok" })
          : new Response("{}", { status: 404 })),
    ),
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.location.hash = "";
});

function open(hash: string) {
  window.location.hash = hash;
  render(<App />);
}

test("is reachable from the start page and lists players with their club", async () => {
  open("");
  expect(screen.queryByText("Strengths and weaknesses")).toBeNull();

  fireEvent.click(screen.getByRole("link", { name: "Explore strengths and weaknesses" }));

  const link = await screen.findByRole("link", { name: "A. Özil" });
  expect(link.getAttribute("href")).toBe("#/traits/1/La%20Liga");
  expect(link.parentElement?.textContent).toBe("A. Özil Club One · left-back · La Liga");
});

test("filters the players by name or club, with or without accents", async () => {
  open("#/traits");
  const filter = await screen.findByRole("searchbox", { name: "Name or club" });
  const shown = () => screen.queryAllByRole("listitem").map((item) => item.textContent);

  fireEvent.change(filter, { target: { value: "ozil" } });
  expect(shown()).toEqual(["A. Özil Club One · left-back · La Liga"]);

  fireEvent.change(filter, { target: { value: "club three" } });
  expect(shown()).toEqual(["A. Same Club Three · left-back · La Liga"]);

  fireEvent.change(filter, { target: { value: "club two, left-back" } });
  expect(shown()).toEqual(["A. Same Club Two · left-back · La Liga"]);

  fireEvent.change(filter, { target: { value: "nobody" } });
  expect(screen.getByText("No player matches.")).toBeTruthy();
});

test("shows every trait with the labelled passage that supports it", async () => {
  open(traitsHref(first));

  const strengths = within(await screen.findByRole("region", { name: "Strengths" }));
  const strength = strengths.getByRole("article", { name: "Few fouls" });
  expect(strength.textContent).toContain("He rarely fouls.");
  expect(strength.textContent).toContain(LABEL);
  expect(strengths.queryByText("Inaccurate crossing")).toBeNull();

  const weaknesses = within(screen.getByRole("region", { name: "Weaknesses" }));
  const weakness = weaknesses.getByRole("article", { name: "Inaccurate crossing" });
  expect(weakness.textContent).toContain("His crosses rarely arrive.");
  expect(weakness.textContent).toContain(LABEL);
  expect(weakness.textContent).toContain("No other player shares this trait.");
});

test("marks every trait as a strength or a weakness by more than colour", async () => {
  open(traitsHref(first));

  const strength = within(await screen.findByRole("article", { name: "Few fouls" }));
  expect(strength.getByRole("img", { name: "Strength" })).toBeTruthy();
  const weakness = within(screen.getByRole("article", { name: "Inaccurate crossing" }));
  expect(weakness.getByRole("img", { name: "Weakness" })).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
});

test("leads to other players who share a trait", async () => {
  open(traitsHref(first));
  const strength = within(await screen.findByRole("article", { name: "Few fouls" }));
  expect(strength.getByText("Shared by 2 other players")).toBeTruthy();
  const links = strength.getAllByRole("link", { name: "A. Same", hidden: true });
  expect(links.map((link) => link.parentElement?.textContent)).toEqual([
    "A. Same Club Three · left-back · La Liga",
    "A. Same Club Two · left-back · La Liga",
  ]);

  fireEvent.click(links[1]!);

  expect(await screen.findByRole("heading", { name: "A. Same" })).toBeTruthy();
  await waitFor(() =>
    expect(screen.getAllByText("None found in the synthetic report.")).toHaveLength(2),
  );
});

test("leads from the shortlist to the traits of a player, and back without a new search", async () => {
  open("");
  fireEvent.change(screen.getByRole("textbox"), { target: { value: "left-back" } });
  fireEvent.click(screen.getByRole("button", { name: "Search" }));

  fireEvent.click(await screen.findByRole("link", { name: "Strengths and weaknesses of A. Özil" }));

  expect(await screen.findByRole("article", { name: "Few fouls" })).toBeTruthy();
  expect(screen.queryByRole("region", { name: "Shortlist" })).toBeNull();

  fireEvent.click(screen.getByRole("link", { name: "Back to the search" }));

  expect(await screen.findByRole("region", { name: "Shortlist" })).toBeTruthy();
  expect(screen.queryByRole("article", { name: "Few fouls" })).toBeNull();
});

test("says that a player has no known traits", async () => {
  open("#/traits/99/La%20Liga");

  expect(await screen.findByText("No traits are known for this player.")).toBeTruthy();
});

test("says that nothing has been extracted yet", async () => {
  answers["/api/traits"] = Response.json([]);
  open("#/traits");

  expect(await screen.findByText(/No traits have been extracted/)).toBeTruthy();
});

test.each(["#/traits", "#/traits/1/La%20Liga"])("says that %s cannot be loaded", async (hash) => {
  for (const url of Object.keys(answers)) answers[url] = new Response("{}", { status: 503 });
  open(hash);

  expect((await screen.findByRole("alert")).textContent).toContain("cannot be loaded");
});
