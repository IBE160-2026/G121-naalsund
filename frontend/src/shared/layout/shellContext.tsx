"use client";

import {
  createContext,
  useContext,
  useLayoutEffect,
  useMemo,
  useState,
  type Dispatch,
  type ReactNode,
  type SetStateAction,
} from "react";

/** What the current page declares about itself for the shell's top bar (UX-DR4, UX-DR5). */
export type ShellHeader = {
  title: string;
  meta?: string;
  /** A page that declares a back target gets a back chevron instead of ≡. */
  backHref?: string;
  /** The library status the phone top bar shows under the meta (Story 4.11); absent = no status. */
  library?: { clipId: string | null };
};

type ShellHeaderContextValue = {
  header: ShellHeader | null;
  setHeader: Dispatch<SetStateAction<ShellHeader | null>>;
};

const ShellHeaderContext = createContext<ShellHeaderContextValue>({ header: null, setHeader: () => {} });

/** Holds the current page's header for the shell (the top bar reads it). */
export function ShellHeaderProvider({ children }: { children: ReactNode }) {
  const [header, setHeader] = useState<ShellHeader | null>(null);
  const value = useMemo(() => ({ header, setHeader }), [header]);
  return <ShellHeaderContext.Provider value={value}>{children}</ShellHeaderContext.Provider>;
}

/** The current page's header, or null when no `PageHeader` is mounted. */
export function useShellHeader(): ShellHeader | null {
  return useContext(ShellHeaderContext).header;
}

/**
 * Publish a page's title, meta, back target and library status to the shell while the page is
 * mounted. The library status is compared by its `clipId`, so a new `{ clipId }` object each render
 * does not re-register the header.
 */
export function useRegisterShellHeader({ title, meta, backHref, library }: ShellHeader): void {
  const { setHeader } = useContext(ShellHeaderContext);
  // Compare the library by its primitive parts: a new `{ clipId }` object each render must not re-register.
  const hasLibrary = library !== undefined;
  const clipId = library?.clipId ?? null;
  useLayoutEffect(() => {
    const mine: ShellHeader = { title, meta, backHref, ...(hasLibrary ? { library: { clipId } } : {}) };
    setHeader(mine);
    // Clear only our own header: a newer PageHeader may already have registered its own.
    return () => setHeader((prev) => (prev === mine ? null : prev));
  }, [setHeader, title, meta, backHref, hasLibrary, clipId]);
}

const RailNavigateContext = createContext<(() => void) | undefined>(undefined);

/** Carries the rail's `onNavigate` to slot content (the menu sheet closes even when the path stays). */
export function RailNavigateProvider({ onNavigate, children }: { onNavigate?: () => void; children: ReactNode }) {
  return <RailNavigateContext.Provider value={onNavigate}>{children}</RailNavigateContext.Provider>;
}

/** The rail's navigate callback for links in a slot: call it on click; undefined outside the menu sheet. */
export function useRailNavigate(): (() => void) | undefined {
  return useContext(RailNavigateContext);
}
