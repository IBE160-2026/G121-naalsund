"use client";

import { useSyncExternalStore } from "react";

/** From here the chip opens the drawer instead of the tray. */
export const MD_QUERY = "(min-width: 768px)";
/** From here the Evidence panel is a column beside the thread. */
export const WIDE_QUERY = "(min-width: 1344px)";
/** The player asked for less motion: scrolls jump instead of gliding. */
export const REDUCED_MOTION_QUERY = "(prefers-reduced-motion: reduce)";

function media(query: string): MediaQueryList | null {
  return typeof window !== "undefined" && typeof window.matchMedia === "function" ? window.matchMedia(query) : null;
}

/** Whether `query` matches. The server snapshot (and a browser without matchMedia) is `true`. */
export function useMedia(query: string): boolean {
  return useSyncExternalStore(
    (onChange) => {
      const list = media(query);
      if (!list) return () => {};
      list.addEventListener("change", onChange);
      return () => list.removeEventListener("change", onChange);
    },
    () => media(query)?.matches ?? true,
    () => true,
  );
}

export type EvidenceViewport = "phone" | "drawer" | "wide";

/** <768px: tray; 768–1343px: drawer; ≥1344px: the panel column. */
export function useEvidenceViewport(): EvidenceViewport {
  const md = useMedia(MD_QUERY);
  const wide = useMedia(WIDE_QUERY);
  if (wide) return "wide";
  return md ? "drawer" : "phone";
}

/** The short one-shot pulse an Evidence entry plays when an answer lights it (Story 6.6). */
export const LIT_PULSE = "motion-safe:animate-lit-pulse";

/** `LIT_PULSE`, or nothing under `prefers-reduced-motion: reduce` (no pulse at all then). */
export function useLitPulse(): string | undefined {
  return useMedia(REDUCED_MOTION_QUERY) ? undefined : LIT_PULSE;
}
