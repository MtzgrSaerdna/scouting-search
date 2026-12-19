export interface Health {
  status: "ok" | "unavailable";
  version: string;
  database: "ok" | "unavailable";
}

/** The backend also describes its health in the body of a 503 response. */
export async function fetchHealth(signal: AbortSignal): Promise<Health> {
  const response = await fetch("/api/health", { signal });
  return (await response.json()) as Health;
}
