import { useTexts } from "../i18n/context";
import type { Source } from "./api";
import { sourceLabel } from "./messages";

/** A passage of a report. It is Evidence, so it is never translated. */
export function Passage({ text, source }: { text: string; source: Source }) {
  const t = useTexts();
  return (
    <figure className="rounded-card bg-raised px-4 py-3">
      <blockquote lang="en" className="text-base">
        {text}
      </blockquote>
      <figcaption className="mt-1 text-sm text-muted">
        {[sourceLabel(source, t), t.englishOriginal].filter(Boolean).join(" ")}
      </figcaption>
    </figure>
  );
}
