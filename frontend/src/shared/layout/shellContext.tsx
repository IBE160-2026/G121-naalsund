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

/** Publish a page's title, meta and back target to the shell while the page is mounted. */
export function useRegisterShellHeader({ title, meta, backHref }: ShellHeader): void {
  const { setHeader } = useContext(ShellHeaderContext);
  useLayoutEffect(() => {
    const mine: ShellHeader = { title, meta, backHref };
    setHeader(mine);
    // Clear only our own header: a newer PageHeader may already have registered its own.
    return () => setHeader((prev) => (prev === mine ? null : prev));
  }, [setHeader, title, meta, backHref]);
}
