"use client";

import { useEffect } from "react";

import type { ChatMessage } from "@/shared/api";
import { citationIds, useEvidence } from "@/shared/evidence";

/** A coach message the thread shows: never one without a "Based on:" footnote (Story 6.6). */
export function isShownCoachMessage(message: ChatMessage): boolean {
  return message.role === "coach" && message.based_on.length > 0;
}

/**
 * The evidence IDs the latest coach message (answer or refusal) rests on: its inline `[E<n>]`
 * citations, then its `based_on` evidence items, each once. Empty when it cites nothing, when there is
 * no coach message, or when the latest one is not shown (no `based_on`): an older answer never stays lit.
 */
export function litAnswerIds(messages: readonly ChatMessage[]): string[] {
  const latest = messages.findLast((m) => m.role === "coach");
  if (!latest || !isShownCoachMessage(latest)) return [];
  const fromBasedOn = latest.based_on.flatMap((item) => (item.type === "evidence" && item.id !== null ? [item.id] : []));
  return [...new Set([...citationIds(latest.text), ...fromBasedOn])];
}

/**
 * Light the latest coach message's evidence in the Evidence panel, drawer and tray (Story 6.6): they
 * stay lit until the next coach message replaces them, also after a reopen (the history holds them),
 * and go when the chat unmounts (cut, rejection, page left).
 */
export function useLitAnswerPins(messages: readonly ChatMessage[] | undefined): void {
  const { model, setLitPins } = useEvidence();
  // The provider drops lit pins while no page model is registered: light them again once one is.
  const hasModel = model !== null;
  const key = litAnswerIds(messages ?? []).join(" ");
  useEffect(() => {
    if (!hasModel) return;
    setLitPins(key ? key.split(" ") : []);
  }, [hasModel, key, setLitPins]);
  useEffect(() => () => setLitPins([]), [setLitPins]);
}
