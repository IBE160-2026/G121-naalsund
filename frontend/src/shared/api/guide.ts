/**
 * The 1-based guide step of a slug: its position in `/api/config` `guide_steps` (AR-28). Null while
 * the config is not loaded or when the slug is not in it; no number is ever guessed. Shared by the
 * rejection rows (upload) and the low-band film-better line (result, Story 4.7).
 */
export function guideStepNumber(slug: string, guideSteps: readonly string[] | undefined): number | null {
  const index = guideSteps?.indexOf(slug) ?? -1;
  return index < 0 ? null : index + 1;
}
