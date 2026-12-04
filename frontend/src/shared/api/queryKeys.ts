// All TanStack Query keys live here, so invalidation is in one place.
export const queryKeys = {
  config: ["config"] as const,
  me: ["me"] as const,
  analysis: (id: string) => ["analysis", id] as const,
} as const;
