import { splitCitations } from "@/shared/evidence";

const pad = (n: number) => String(n).padStart(2, "0");

/** "18:03": local 24-hour time, zero-padded (the same output as the thread's clock). */
export function clockTime(iso: string): string {
  const at = new Date(iso);
  return `${pad(at.getHours())}:${pad(at.getMinutes())}`;
}

/** The answer as a screen reader should hear it: every `[E<n>]` read as `[n]`, like on screen. */
export function spokenAnswer(text: string): string {
  return splitCitations(text)
    .map((segment) => (segment.type === "text" ? segment.text : `[${segment.n}]`))
    .join("");
}
