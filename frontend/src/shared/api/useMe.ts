"use client";

import { useQuery } from "@tanstack/react-query";

import { apiGet } from "./client";
import { queryKeys } from "./queryKeys";

type UseMeOptions = {
  /** false on the public auth pages: a 401 there means "show the form", not "go to sign in". */
  authRedirect?: boolean;
};

/** The signed-in player from `GET /api/me` (`email`, counts). A 401 means signed out. */
export function useMe({ authRedirect = true }: UseMeOptions = {}) {
  return useQuery({
    queryKey: queryKeys.me,
    queryFn: ({ signal }) => apiGet("/api/me", { signal, authRedirect }),
  });
}
