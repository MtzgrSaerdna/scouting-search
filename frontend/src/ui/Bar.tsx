/** Shows a number that is also written next to it, so it is hidden from screen readers. */
export function Bar({ percent, accent = false }: { percent: number; accent?: boolean }) {
  return (
    <span aria-hidden="true" className="block h-1.5 bg-line">
      <span
        className={`block h-full min-w-px ${accent ? "bg-accent" : "bg-ink"}`}
        style={{ width: `${percent}%` }}
      />
    </span>
  );
}
