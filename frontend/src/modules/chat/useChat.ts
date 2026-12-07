"use client";

import { type QueryClient, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { ApiError, type ChatExchange, type ChatHistory, apiGet, apiSend, queryKeys, useConfig } from "@/shared/api";

/** True for `404 feature_disabled`: chat was cut while the page was open. */
export function isFeatureDisabled(error: unknown): boolean {
  return error instanceof ApiError && error.status === 404 && error.code === "feature_disabled";
}

/** True for `503 llm_unavailable`: the backend answered, but the model is down. */
export function isLlmUnavailable(error: unknown): boolean {
  return error instanceof ApiError && error.status === 503 && error.code === "llm_unavailable";
}

/**
 * No answer from the backend: the fetch itself failed, or Caddy answered for a stopped backend
 * (502/503/504 without the envelope). Mirrors the upload slice's rule, except that a `503
 * llm_unavailable` is the backend's own answer.
 */
export function isChatNetworkError(error: unknown): boolean {
  if (!(error instanceof ApiError)) return true;
  return [502, 503, 504].includes(error.status) && !isLlmUnavailable(error);
}

/** Hide everything chat-related for the rest of the session (a mid-session `feature_disabled`). */
function markCut(queryClient: QueryClient): void {
  queryClient.setQueryData(queryKeys.chatCut, true);
}

/** The client-only cut flag: never fetched, set by `markCut`. */
function useChatCut(): boolean {
  const query = useQuery({
    queryKey: queryKeys.chatCut,
    queryFn: () => false,
    enabled: false,
    initialData: false,
    staleTime: Infinity,
    gcTime: Infinity,
  });
  return query.data === true;
}

/**
 * The one gate for every chat element (composer, grounding note, chip, link): `/api/config` says
 * `chat_enabled: true` and no chat request has answered `404 feature_disabled` since. False while
 * the config is not loaded.
 */
export function useChatEnabled(): boolean {
  const config = useConfig();
  const cut = useChatCut();
  return config.data?.chat_enabled === true && !cut;
}

/** `GET /api/analyses/{id}/chat` (mounted only on a result with chat enabled). */
export function useChatHistory(analysisId: string) {
  const queryClient = useQueryClient();
  return useQuery({
    queryKey: queryKeys.chat(analysisId),
    queryFn: async ({ signal }): Promise<ChatHistory> => {
      try {
        return await apiGet("/api/analyses/{analysis_id}/chat", { params: { analysis_id: analysisId }, signal });
      } catch (error) {
        if (isFeatureDisabled(error)) markCut(queryClient);
        throw error;
      }
    },
  });
}

/**
 * `POST /api/analyses/{id}/chat` with one question. The stored question and answer are appended to
 * the cached history and its suggested prompts replaced by the exchange's (or the history is
 * refetched when none is cached); `feature_disabled` sets the cut flag.
 */
export function useAskCoach(analysisId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (question: string): Promise<ChatExchange> =>
      apiSend("post", "/api/analyses/{analysis_id}/chat", {
        params: { analysis_id: analysisId },
        body: { question },
      }),
    onSuccess: async (exchange) => {
      const key = queryKeys.chat(analysisId);
      const cached = queryClient.getQueryData<ChatHistory>(key);
      if (cached === undefined) {
        await queryClient.invalidateQueries({ queryKey: key });
        return;
      }
      // A history GET still in flight would overwrite the appended pair with an older list.
      await queryClient.cancelQueries({ queryKey: key });
      queryClient.setQueryData<ChatHistory>(key, (old) => {
        const base = old ?? cached;
        // A refetch that finished first may already hold the stored pair: never show it twice.
        const have = new Set(base.messages.map((m) => m.id));
        const added = [exchange.question, exchange.answer].filter((m) => !have.has(m.id));
        // The prompts left after this question (Story 6.6) replace the row.
        return { ...base, messages: [...base.messages, ...added], suggested_prompts: exchange.suggested_prompts };
      });
    },
    onError: (error) => {
      if (isFeatureDisabled(error)) markCut(queryClient);
    },
  });
}
