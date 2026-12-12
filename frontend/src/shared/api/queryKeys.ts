// All TanStack Query keys live here, so invalidation is in one place.
export const queryKeys = {
  config: ["config"] as const,
  me: ["me"] as const,
  /** `GET /api/clips`: the swing library list, shared by the library page and the rail (Epic 5). */
  clips: ["clips"] as const,
  /** `GET /api/analyses`: the player's analyses, for the account page (Story 5.6) and `/history` (Story 7.1). */
  analyses: ["analyses"] as const,
  analysis: (id: string) => ["analysis", id] as const,
  /** `GET /api/analyses/compare?a=&b=`: two analyses side by side (Story 7.2). */
  compare: (a: string, b: string) => ["compare", a, b] as const,
  /** `GET /api/clips/{id}`: one clip's library row, for the clip detail (Story 5.4). */
  clip: (id: string) => ["clip", id] as const,
  /** `GET /api/analyses/{id}/chat`: the chat on one result, oldest first (Story 6.5). */
  chat: (id: string) => ["chat", id] as const,
  /**
   * A client-only flag, never fetched: true once any chat request answered `404 feature_disabled`
   * mid-session, so every chat element hides like the cut (Story 6.5).
   */
  chatCut: ["chat-cut"] as const,
} as const;
