import { useEffect, useState } from "react";
import { fetchHealth, type Health } from "./health";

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
    <main>
      <h1>Scouting Search</h1>
      <p role="status">{message}</p>
    </main>
  );
}

function describe(health: Health): string {
  return health.database === "ok"
    ? `Backend healthy (version ${health.version})`
    : "Database unavailable";
}
