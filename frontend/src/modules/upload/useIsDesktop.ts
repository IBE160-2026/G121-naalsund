"use client";

import { useSyncExternalStore } from "react";

/** Desktop sends on drop; below this width the phone flow with a ready-to-send preview applies. */
export const DESKTOP_QUERY = "(min-width: 768px)";

function media(): MediaQueryList | null {
  return typeof window !== "undefined" && typeof window.matchMedia === "function"
    ? window.matchMedia(DESKTOP_QUERY)
    : null;
}

function subscribe(onChange: () => void): () => void {
  const list = media();
  if (!list) return () => {};
  list.addEventListener("change", onChange);
  return () => list.removeEventListener("change", onChange);
}

/** True at 768px and wider. The server snapshot (and a browser without matchMedia) is desktop. */
export function useIsDesktop(): boolean {
  return useSyncExternalStore(
    subscribe,
    () => media()?.matches ?? true,
    () => true,
  );
}
