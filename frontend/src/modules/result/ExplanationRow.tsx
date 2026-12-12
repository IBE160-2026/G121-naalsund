import type { Explanation } from "@/shared/api";
import { CitedText, countWords, Disclosure } from "@/shared/evidence";

import { RESULT_COPY as COPY } from "./copy";

/**
 * "Read my full explanation · n words" (DESIGN.md Disclosure rows, Story 4.7): a text row, collapsed
 * by default and never persisted, opening the coach's explanation with its citations. A mock-sourced
 * explanation carries a plain "Mock mode" label beside the row (outside the button); `template` and
 * `llm` show none and never an error. No text → no row.
 */
export function ExplanationRow({ explanation }: { explanation: Explanation | null | undefined }) {
  const text = explanation?.text?.trim() ? explanation.text : null;
  if (explanation == null || text === null) return null;
  return (
    <div data-slot="explanation" data-source={explanation.source} className="flex min-w-0 items-start gap-3">
      <Disclosure
        slot="explanation-row"
        variant="text"
        className="min-w-0 flex-1"
        summary={() => (
          <span className="flex min-w-0 flex-wrap items-baseline gap-x-2">
            <span className="type-row-title text-ink">{COPY.readExplanation}</span>
            {" "}
            <span className="type-meta text-ink-2">{COPY.words(countWords(text))}</span>
          </span>
        )}
      >
        <p data-slot="explanation-text" className="type-body break-words text-ink">
          <CitedText text={text} />
        </p>
      </Disclosure>
      {explanation.source === "mock" ? (
        <p data-slot="explanation-mock" className="flex min-h-11 shrink-0 items-center type-meta text-ink-2">
          {COPY.mockMode}
        </p>
      ) : null}
    </div>
  );
}
