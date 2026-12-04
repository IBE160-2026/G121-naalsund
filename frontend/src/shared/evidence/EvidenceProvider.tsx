"use client";

import {
  createContext,
  useCallback,
  useContext,
  useLayoutEffect,
  useMemo,
  useState,
  type Dispatch,
  type ReactNode,
  type SetStateAction,
} from "react";

import type { EvidenceModel } from "./model";
import { type EvidenceViewport, useEvidenceViewport } from "./useMedia";

type Overlay = "drawer" | "tray";

type EvidenceContextValue = {
  model: EvidenceModel | null;
  setModel: Dispatch<SetStateAction<EvidenceModel | null>>;
  viewport: EvidenceViewport;
  /** The open drawer or tray (never both; never on the wide panel). */
  overlay: Overlay | null;
  /** The selected entry's key. */
  selected: string | null;
  /** Select an entry; below 1344px also open the drawer or tray at it. */
  select: (key: string) => void;
  /** Open the drawer (768–1343px) or the tray (<768px); nothing on the wide panel. */
  openOverlay: () => void;
  closeOverlay: () => void;
  /** Close the overlay and clear the selection (a registering page unmounted). Stable. */
  reset: () => void;
};

const EvidenceContext = createContext<EvidenceContextValue>({
  model: null,
  setModel: () => {},
  viewport: "wide",
  overlay: null,
  selected: null,
  select: () => {},
  openOverlay: () => {},
  closeOverlay: () => {},
  reset: () => {},
});

const overlayFor = (viewport: EvidenceViewport): Overlay | null =>
  viewport === "phone" ? "tray" : viewport === "drawer" ? "drawer" : null;

/**
 * Holds the current page's Evidence model (registered with `useRegisterEvidence`, like
 * `PageHeader` publishes its header), the open drawer/tray and the selected entry.
 */
export function EvidenceProvider({ children }: { children: ReactNode }) {
  const [model, setModel] = useState<EvidenceModel | null>(null);
  const [overlay, setOverlay] = useState<Overlay | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const viewport = useEvidenceViewport();

  // Adjusting state while rendering: crossing a breakpoint closes an overlay that no longer belongs
  // there (the drawer at ≥1344px, for example), and a page leaving clears the overlay and selection.
  const [seenViewport, setSeenViewport] = useState(viewport);
  if (seenViewport !== viewport) {
    setSeenViewport(viewport);
    if (overlay !== null && overlay !== overlayFor(viewport)) setOverlay(null);
  }
  if (model === null && (overlay !== null || selected !== null)) {
    setOverlay(null);
    setSelected(null);
  }

  const openOverlay = useCallback(() => setOverlay(overlayFor(viewport)), [viewport]);
  const closeOverlay = useCallback(() => setOverlay(null), []);
  const reset = useCallback(() => {
    setOverlay(null);
    setSelected(null);
  }, []);
  const select = useCallback(
    (key: string) => {
      setSelected(key);
      const target = overlayFor(viewport);
      if (target) setOverlay(target);
    },
    [viewport],
  );

  const value = useMemo(
    () => ({ model, setModel, viewport, overlay, selected, select, openOverlay, closeOverlay, reset }),
    [model, viewport, overlay, selected, select, openOverlay, closeOverlay, reset],
  );
  return <EvidenceContext.Provider value={value}>{children}</EvidenceContext.Provider>;
}

export function useEvidence(): EvidenceContextValue {
  return useContext(EvidenceContext);
}

/**
 * Publish a page's Evidence model while the page is mounted (`null`: nothing to show). Memoise the
 * model: a new object re-registers it.
 */
export function useRegisterEvidence(model: EvidenceModel | null): void {
  const { setModel, reset } = useContext(EvidenceContext);
  // When the registering page unmounts, its selection and open drawer/tray go with it, even when the
  // next page registers its model in the same commit (so `model` is never null in between). `reset`
  // is stable, so this runs on unmount only, never on each poll's new model.
  useLayoutEffect(() => reset, [reset]);
  useLayoutEffect(() => {
    if (model === null) return;
    setModel(model);
    // Clear only our own model: a newer page may already have registered its own.
    return () => setModel((prev) => (prev === model ? null : prev));
  }, [setModel, model]);
}
