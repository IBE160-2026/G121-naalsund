"use client";

import { useQuery } from "@tanstack/react-query";
import { usePathname } from "next/navigation";
import { useEffect, useRef } from "react";

import { type LibraryOut, type LibraryRow, apiGet, queryKeys, useMe } from "@/shared/api";

import { libraryPollInterval } from "./useLibrary";

/** How many threads the rail lists. */
export const RECENT_SWINGS_LIMIT = 5;

/** A row the rail can list: it still has an analysis (a thread to open). */
export type RecentSwingRow = LibraryRow & { analysis_id: string };

/** The rail's rows: rows with an analysis, the first five in server order (newest first). */
export function recentRows(data: LibraryOut | undefined): RecentSwingRow[] {
  if (!data) return [];
  return data.rows.filter((row): row is RecentSwingRow => row.analysis_id !== null).slice(0, RECENT_SWINGS_LIMIT);
}

/** A thread's address. */
export const threadHref = (analysisId: string) => `/swing/${analysisId}`;

/**
 * The rail's recent swings from `GET /api/clips` (the library's query key, so both share one cache
 * entry). Runs only once `/api/me` has answered, polls about every 2 s while a listed row is
 * analysing or its playback copy is pending, and refetches once when the path changes (a new clip
 * lands on its thread). `cancelRefetch: false`, so the rail and the menu sheet do not cancel each other.
 */
export function useRecentSwings() {
  const me = useMe();
  const signedIn = me.data !== undefined;
  const pathname = usePathname();
  const query = useQuery({
    queryKey: queryKeys.clips,
    queryFn: ({ signal }) => apiGet("/api/clips", { signal }),
    enabled: signedIn,
    refetchInterval: (q) => {
      const data = q.state.data;
      return data ? libraryPollInterval({ ...data, rows: recentRows(data) }) : false;
    },
  });
  const { refetch } = query;
  const lastPath = useRef(pathname);
  useEffect(() => {
    if (lastPath.current === pathname) return;
    lastPath.current = pathname;
    if (signedIn) void refetch({ cancelRefetch: false });
  }, [pathname, signedIn, refetch]);

  const rows = recentRows(query.data);
  return { rows, newestThreadHref: rows.length > 0 ? threadHref(rows[0].analysis_id) : null };
}

/** The wordmark's target: the newest listed thread, or null until there is one. */
export function useNewestThreadHref(): string | null {
  return useRecentSwings().newestThreadHref;
}
