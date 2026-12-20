import { useTexts } from "../i18n/context";
import type { Source } from "./api";
import { sourceLabel } from "./messages";

/** A passage of a report. It is Evidence, so it is never translated. */
export function Passage({ text, source }: { text: string; source: Source }) {
  const t = useTexts();
  return (
    <figure>
      <blockquote lang="en">{text}</blockquote>
      <figcaption>
        {[sourceLabel(source, t), t.englishOriginal].filter(Boolean).join(" ")}
      </figcaption>
    </figure>
  );
}
