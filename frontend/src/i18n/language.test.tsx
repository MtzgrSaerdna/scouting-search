import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { App } from "../App";

function browserPrefers(...languages: string[]) {
  vi.spyOn(window.navigator, "languages", "get").mockReturnValue(languages);
}

beforeEach(() => {
  vi.stubGlobal("fetch", (url: string) =>
    Promise.resolve(
      url === "/api/health"
        ? Response.json({ status: "ok", version: "abc123", database: "ok" })
        : Response.json({ available: true, reason: null, max_query_length: 500 }),
    ),
  );
});

afterEach(() => {
  cleanup();
  localStorage.clear();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

const shownLanguage = () => document.documentElement.lang;

test.each([
  [["de-AT", "en"], "de"],
  [["en-GB", "de"], "en"],
  [["fr", "de"], "de"],
  [["fr"], "en"],
  [[], "en"],
])("on the first visit, a browser that prefers %o leads to %s", (languages, expected) => {
  browserPrefers(...languages);

  render(<App />);

  expect(shownLanguage()).toBe(expected);
});

test("the switch changes the language of the page and is remembered", async () => {
  browserPrefers("en");
  render(<App />);
  expect(await screen.findByText("Backend healthy (version abc123)")).toBeTruthy();
  expect(screen.getByRole("button", { name: "English" }).getAttribute("aria-pressed")).toBe("true");

  fireEvent.click(screen.getByRole("button", { name: "Deutsch" }));

  expect(shownLanguage()).toBe("de");
  expect(screen.getByRole("button", { name: "Deutsch" }).getAttribute("aria-pressed")).toBe("true");
  expect(screen.getByText("Backend erreichbar (Version abc123)")).toBeTruthy();
  expect(screen.getByRole("link", { name: "Stärken und Schwächen erkunden" })).toBeTruthy();
  expect(screen.getByRole("contentinfo").textContent).toContain("Historische Daten");
  expect(screen.getByRole("link", { name: "Soccer match event dataset" }).lang).toBe("en");

  cleanup();
  render(<App />);

  expect(shownLanguage()).toBe("de");
});

test("the switch also works if the browser does not allow to remember the choice", () => {
  const refuse = () => {
    throw new DOMException("denied", "SecurityError");
  };
  vi.spyOn(Storage.prototype, "getItem").mockImplementation(refuse);
  vi.spyOn(Storage.prototype, "setItem").mockImplementation(refuse);
  browserPrefers("en");
  render(<App />);

  fireEvent.click(screen.getByRole("button", { name: "Deutsch" }));

  expect(shownLanguage()).toBe("de");
});
