import { act, cleanup, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { App } from "./App";

function backendAnswers(status: number, body: unknown) {
  const fetch = vi.fn(() => Promise.resolve(Response.json(body, { status })));
  vi.stubGlobal("fetch", fetch);
  return fetch;
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

/** The app has several status messages. */
const statusOf = (element: HTMLElement) => element.closest("[role=status]");

test("says nothing about the backend as long as it is healthy", async () => {
  const fetch = backendAnswers(200, { status: "ok", version: "abc123", database: "ok" });

  render(<App />);

  await waitFor(() => expect(fetch).toHaveBeenCalledWith("/api/health", expect.anything()));
  await act(async () => {});
  expect(screen.queryByText(/backend|abc123/i)).toBeNull();
});

test("names the data source, its licence and the season it describes", () => {
  backendAnswers(200, { status: "ok", version: "abc123", database: "ok" });

  render(<App />);

  const footer = screen.getByRole("contentinfo");
  expect(footer.textContent).toContain("Historical data from the 2017/18 season");
  expect(footer.textContent).toContain("Luca Pappalardo and Emanuele Massucco");
  expect(footer.textContent).toContain("provided by Wyscout");
  const link = (name: string) => within(footer).getByRole("link", { name }).getAttribute("href");
  expect(link("Soccer match event dataset")).toBe("https://doi.org/10.6084/m9.figshare.c.4415000");
  expect(link("CC BY 4.0")).toBe("https://creativecommons.org/licenses/by/4.0/");
});

test("says that the database is unavailable when the backend reports it", async () => {
  backendAnswers(503, { status: "unavailable", version: "abc123", database: "unavailable" });

  render(<App />);

  expect(statusOf(await screen.findByText("Database unavailable"))).toBeTruthy();
});

test("says that the backend is unreachable when the request fails", async () => {
  vi.stubGlobal("fetch", () => Promise.reject(new TypeError("Failed to fetch")));

  render(<App />);

  expect(statusOf(await screen.findByText("Backend unreachable"))).toBeTruthy();
});

test("says that the backend is unreachable when the proxy answers instead", async () => {
  vi.stubGlobal("fetch", () => Promise.resolve(new Response("Bad gateway", { status: 502 })));

  render(<App />);

  expect(statusOf(await screen.findByText("Backend unreachable"))).toBeTruthy();
});
