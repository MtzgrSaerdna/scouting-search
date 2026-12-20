import { useTexts } from "../i18n/context";

/** Says it in words, because colour alone does not reach everybody. Follows the wish. */
export function WeakestMark() {
  const t = useTexts();
  return (
    <>
      {" "}
      <span className="text-sm font-normal whitespace-nowrap text-accent">
        {t.shortlist.weakest}
      </span>
    </>
  );
}
