import { useEffect, useState } from "react";
import { fetchHealth, type Health } from "./health";
import { Search } from "./search/Search";

export function App() {
  const [message, setMessage] = useState("Checking the backend…");

  useEffect(() => {
    const controller = new AbortController();
    fetchHealth(controller.signal)
      .then(describe, () => "Backend unreachable")
      .then((text) => {
        if (!controller.signal.aborted) setMessage(text);
      });
    return () => controller.abort();
  }, []);

  return (
    <>
      <main>
        <h1>Scouting Search</h1>
        <p role="status">{message}</p>
        <Search />
      </main>
      <footer>
        <p>
          Historical data from the 2017/18 season, aggregated from the{" "}
          <a href="https://doi.org/10.6084/m9.figshare.c.4415000">Soccer match event dataset</a> by
          Luca Pappalardo and Emanuele Massucco, with data provided by Wyscout, licensed under{" "}
          <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.
        </p>
      </footer>
    </>
  );
}

function describe(health: Health): string {
  return health.database === "ok"
    ? `Backend healthy (version ${health.version})`
    : "Database unavailable";
}
