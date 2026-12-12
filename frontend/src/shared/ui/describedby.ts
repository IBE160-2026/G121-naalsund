/** Joins `aria-describedby` ids, skipping empty ones (never class-merge ids). */
export function joinIds(...ids: Array<string | false | null | undefined>): string | undefined {
  const joined = ids.filter(Boolean).join(" ");
  return joined || undefined;
}
