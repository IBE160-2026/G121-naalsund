"use client";

import {
  createContext,
  useCallback,
  useContext,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type Dispatch,
  type ReactNode,
  type SetStateAction,
} from "react";

import type { EvidenceModel } from "./model";
import { type EvidenceViewport, useEvidenceViewport } from "./useMedia";

/** The open overlay: the drawer, the tray, or the key frame sheet (sheets never stack). */
export type Overlay = "drawer" | "tray" | "frame";

type EvidenceContextValue = {
  model: EvidenceModel | null;
  setModel: Dispatch<SetStateAction<EvidenceModel | null>>;
  viewport: EvidenceViewport;
  /** The open drawer, tray or key frame sheet (one at a time; no drawer or tray on the wide panel). */
  overlay: Overlay | null;
  /** The entry whose key frame the sheet shows. */
  frameKey: string | null;
  /** The selected entry's key. */
  selected: string | null;
  /** Select an entry; below 1344px also open the drawer or tray at it. */
  select: (key: string) => void;
  /** Open the drawer (768–1343px) or the tray (<768px); nothing on the wide panel. */
  openOverlay: () => void;
  /** Close the overlay; with `which`, only if that one is open. */
  closeOverlay: (which?: Overlay) => void;
  /** Select a key frame entry and open its sheet (closing the drawer or tray). */
  openFrame: (key: string, opener?: HTMLElement | null) => void;
  /** Where focus goes when the frame sheet closes: its opener if still in the document, else the
   * Evidence chip, else the dialog default (`true`). */
  frameReturnFocus: () => HTMLElement | true;
  /** Close the overlay and clear the selection and lit pins (a registering page unmounted). Stable. */
  reset: () => void;
  /** Follow a pin or citation (Story 4.6): select its item (below 1344px also open the drawer or
   * tray at it) and remember `opener`, where focus returns when that drawer or tray closes. */
  cite: (key: string, opener?: HTMLElement | null) => void;
  /** Counts `cite` calls, so the views scroll again when the same key is cited twice. */
  citeCount: number;
  /** Where focus goes when the drawer or tray closes: the cite opener if still in the document, else
   * the dialog default (`true`). */
  overlayReturnFocus: () => HTMLElement | true;
  /** Keys lit besides the selection (Epic 6: an answer's citations). */
  litPins: readonly string[];
  /** Light these keys; the selection stays as it is. */
  setLitPins: (keys: readonly string[]) => void;
  /** The key is the selection or one of `litPins`. */
  isLit: (key: string) => boolean;
};

const EvidenceContext = createContext<EvidenceContextValue>({
  model: null,
  setModel: () => {},
  viewport: "wide",
  overlay: null,
  frameKey: null,
  selected: null,
  select: () => {},
  openOverlay: () => {},
  closeOverlay: () => {},
  openFrame: () => {},
  frameReturnFocus: () => true,
  reset: () => {},
  cite: () => {},
  citeCount: 0,
  overlayReturnFocus: () => true,
  litPins: [],
  setLitPins: () => {},
  isLit: () => false,
});

/** The first Evidence chip on screen (the phone top bar or the page header). */
function visibleChip(): HTMLElement | null {
  const chips = Array.from(document.querySelectorAll<HTMLElement>("[data-slot='evidence-chip']"));
  return chips.find((chip) => chip.getClientRects().length > 0) ?? chips[0] ?? null;
}

const overlayFor = (viewport: EvidenceViewport): Overlay | null =>
  viewport === "phone" ? "tray" : viewport === "drawer" ? "drawer" : null;

const NO_PINS: readonly string[] = [];

/**
 * Holds the current page's Evidence model (registered with `useRegisterEvidence`, like
 * `PageHeader` publishes its header), the open drawer/tray/key frame sheet, the selected entry and
 * the cite state (Story 4.6): the selection stays lit until another item is activated or the page
 * unmounts (closing the drawer or tray keeps it), plus the extra lit pins Epic 6 sets.
 */
export function EvidenceProvider({ children }: { children: ReactNode }) {
  const [model, setModel] = useState<EvidenceModel | null>(null);
  const [overlay, setOverlay] = useState<Overlay | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [frameKey, setFrameKey] = useState<string | null>(null);
  const [citeCount, setCiteCount] = useState(0);
  const [litPins, setLitPinsState] = useState<readonly string[]>(NO_PINS);
  const opener = useRef<HTMLElement | null>(null);
  const citeOpener = useRef<HTMLElement | null>(null);
  const viewport = useEvidenceViewport();

  // Adjusting state while rendering: crossing a breakpoint closes an overlay that no longer belongs
  // there (the drawer at ≥1344px, for example), and a page leaving clears the overlay and selection.
  const [seenViewport, setSeenViewport] = useState(viewport);
  if (seenViewport !== viewport) {
    setSeenViewport(viewport);
    // The key frame sheet belongs to every viewport.
    if (overlay !== null && overlay !== "frame" && overlay !== overlayFor(viewport)) setOverlay(null);
  }
  if (model === null && (overlay !== null || selected !== null || litPins.length > 0)) {
    setOverlay(null);
    setSelected(null);
    setLitPinsState(NO_PINS);
  }

  const openOverlay = useCallback(() => {
    // Opened from the chip: focus returns to the chip (the dialog default), not to an old citation.
    citeOpener.current = null;
    setOverlay(overlayFor(viewport));
  }, [viewport]);
  const closeOverlay = useCallback(
    (which?: Overlay) => setOverlay((current) => (which === undefined || current === which ? null : current)),
    [],
  );
  const openFrame = useCallback((key: string, from?: HTMLElement | null) => {
    opener.current = from ?? null;
    setSelected(key);
    setFrameKey(key);
    setOverlay("frame");
  }, []);
  const frameReturnFocus = useCallback((): HTMLElement | true => {
    const from = opener.current;
    if (from?.isConnected) return from;
    return visibleChip() ?? true;
  }, []);
  const reset = useCallback(() => {
    setOverlay(null);
    setSelected(null);
    setLitPinsState(NO_PINS);
  }, []);
  const select = useCallback(
    (key: string) => {
      setSelected(key);
      const target = overlayFor(viewport);
      if (target) setOverlay(target);
    },
    [viewport],
  );
  const cite = useCallback(
    (key: string, from?: HTMLElement | null) => {
      citeOpener.current = from ?? null;
      select(key);
      setCiteCount((count) => count + 1);
    },
    [select],
  );
  const overlayReturnFocus = useCallback((): HTMLElement | true => {
    const from = citeOpener.current;
    return from?.isConnected ? from : true;
  }, []);
  const setLitPins = useCallback((keys: readonly string[]) => setLitPinsState([...keys]), []);
  const isLit = useCallback((key: string) => key === selected || litPins.includes(key), [selected, litPins]);

  const value = useMemo(
    () => ({
      model,
      setModel,
      viewport,
      overlay,
      frameKey,
      selected,
      select,
      openOverlay,
      closeOverlay,
      openFrame,
      frameReturnFocus,
      reset,
      cite,
      citeCount,
      overlayReturnFocus,
      litPins,
      setLitPins,
      isLit,
    }),
    [
      model,
      viewport,
      overlay,
      frameKey,
      selected,
      select,
      openOverlay,
      closeOverlay,
      openFrame,
      frameReturnFocus,
      reset,
      cite,
      citeCount,
      overlayReturnFocus,
      litPins,
      setLitPins,
      isLit,
    ],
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
