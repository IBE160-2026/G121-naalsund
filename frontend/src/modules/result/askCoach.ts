/**
 * Bring the coach composer into view and focus it (Story 6.5): the "Ask the coach" chip and the
 * no-fault "Ask the coach about this" button. The composer's id comes from the route layer, so this
 * slice never imports the chat slice. Smooth unless the player asked for less motion; no-op when
 * the composer is not in the page.
 */
export function focusComposer(id: string, reduced: boolean): void {
  const composer = document.getElementById(id);
  if (!composer) return;
  composer.scrollIntoView({ block: "center", behavior: reduced ? "auto" : "smooth" });
  composer.focus({ preventScroll: true });
}
