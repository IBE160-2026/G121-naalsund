// The one citation parser in the frontend (Story 4.6). Mirrors `CITATION_RE` and `count_words` in
// `backend/app/modules/coach/grounding.py`; both are tested against `tests/fixtures/citations.json`.
// The only citation syntax is `[E<n>]` (n ≥ 1, no leading zero). Every call builds its own RegExp,
// so no `lastIndex` state is shared between calls.

/** The same source as Python's `CITATION_RE.pattern`. */
export const CITATION_PATTERN = String.raw`\[(E[1-9][0-9]*)\]`;

const citationRe = () => new RegExp(CITATION_PATTERN, "g");

/** A token counts as a word when it holds a letter or digit (Python `[^\W_]`). */
const WORD_CHAR = new RegExp(String.raw`[\p{L}\p{N}]`, "u");

/** Every cited ID in order, duplicates kept (like `findall`). */
export function citationIds(text: string): string[] {
  return Array.from(text.matchAll(citationRe()), (match) => match[1]);
}

/** Whitespace tokens holding a letter or digit, citations replaced by a space (like `count_words`). */
export function countWords(text: string): number {
  return text
    .replace(citationRe(), " ")
    .split(/\s+/)
    .filter((token) => WORD_CHAR.test(token)).length;
}

export type CitationSegment =
  | { type: "text"; text: string }
  | {
      type: "citation";
      /** The evidence ID, e.g. "E3". */
      id: string;
      /** The pin number from the ID (never renumbered). */
      n: number;
      /** The token as written, e.g. "[E3]". */
      raw: string;
    };

/** The text cut at its citations; the text segments joined with each `raw` give back the input. */
export function splitCitations(text: string): CitationSegment[] {
  const out: CitationSegment[] = [];
  let at = 0;
  for (const match of text.matchAll(citationRe())) {
    const start = match.index;
    if (start > at) out.push({ type: "text", text: text.slice(at, start) });
    const id = match[1];
    out.push({ type: "citation", id, n: Number(id.slice(1)), raw: match[0] });
    at = start + match[0].length;
  }
  if (at < text.length) out.push({ type: "text", text: text.slice(at) });
  return out;
}
