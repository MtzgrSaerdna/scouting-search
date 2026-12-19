import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { App } from "./App";

function backendAnswers(status: number, body: unknown) {
  vi.stubGlobal("fetch", () => Promise.resolve(Response.json(body, { status })));
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("shows that the backend is healthy and which version is running", async () => {
  backendAnswers(200, { status: "ok", version: "abc123", database: "ok" });

  render(<App />);

  expect((await screen.findByText("Backend healthy (version abc123)")).getAttribute("role")).toBe(
    "status",
  );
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

  expect((await screen.findByText("Database unavailable")).getAttribute("role")).toBe("status");
});

test("says that the backend is unreachable when the request fails", async () => {
  vi.stubGlobal("fetch", () => Promise.reject(new TypeError("Failed to fetch")));

  render(<App />);

  expect((await screen.findByText("Backend unreachable")).getAttribute("role")).toBe("status");
});

test("says that the backend is unreachable when the proxy answers instead", async () => {
  vi.stubGlobal("fetch", () => Promise.resolve(new Response("Bad gateway", { status: 502 })));

  render(<App />);

  expect((await screen.findByText("Backend unreachable")).getAttribute("role")).toBe("status");
});
