type PoliteAnnouncerProps = {
  /** The latest message; an empty string announces nothing. */
  message: string;
};

/**
 * The page's one visually hidden polite live region (UX-DR49). It renders only the latest
 * message, never moves focus, and starts empty, so nothing already on screen at first load is
 * announced.
 */
export function PoliteAnnouncer({ message }: PoliteAnnouncerProps) {
  return (
    <div role="status" aria-live="polite" aria-atomic="true" data-slot="polite-announcer" className="sr-only">
      {message}
    </div>
  );
}
