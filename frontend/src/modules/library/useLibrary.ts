"use client";

import { useQuery } from "@tanstack/react-query";

import { type LibraryOut, apiGet, queryKeys } from "@/shared/api";

/** Poll about every 2 s while a row is still analysing or its playback copy is being made. */
export const LIBRARY_POLL_MS = 2000;

export function libraryPollInterval(data: LibraryOut | undefined): number | false {
  const busy = data?.rows.some((row) => row.state === "analysing" || row.playback_state === "pending") ?? false;
  return busy ? LIBRARY_POLL_MS : false;
}

/** The player's swing library from `GET /api/clips` (newest first). The rail reuses the same query key. */
export function useLibrary() {
  return useQuery({
    queryKey: queryKeys.clips,
    queryFn: ({ signal }) => apiGet("/api/clips", { signal }),
    refetchInterval: (query) => libraryPollInterval(query.state.data),
  });
}
