"use client";

import { type ReactNode, useState } from "react";

import { ApiError, type AnalysisView, type ChatMessage } from "@/shared/api";
import { CoachMessage, DisabledComposer, PlayerMessage, PoliteAnnouncer, TypingIndicator } from "@/shared/conversation";
import { CitedText } from "@/shared/evidence";
import { Button, InlineMessage, LoadFailed, Placeholder } from "@/shared/ui";

import { BasedOn } from "./BasedOn";
import { CHAT_COMPOSER_ID, Composer } from "./Composer";
import { CHAT_COPY as COPY } from "./copy";
import { clockTime, spokenAnswer } from "./format";
import { GroundingNote } from "./GroundingNote";
import { SuggestedPrompts } from "./SuggestedPrompts";
import { isChatNetworkError, isFeatureDisabled, isLlmUnavailable, useAskCoach, useChatEnabled, useChatHistory } from "./useChat";
import { isShownCoachMessage, useLitAnswerPins } from "./useLitAnswerPins";

type Status = AnalysisView["status"];

/** A failed send whose question went back into the composer. */
type SendError = { network: true; question: string } | { network: false; message: string };

function ChatSection({ children }: { children: ReactNode }) {
  return (
    <section data-slot="coach-chat" aria-label={COPY.chatLabel} className="flex min-w-0 flex-col gap-6">
      {children}
    </section>
  );
}

/**
 * One stored message: the player's question, or the coach's answer with `[n]` citations and its
 * "Based on:" footnote (Story 6.6). A coach message with nothing in `based_on` is never shown: it
 * would have no footnote, and the frontend derives none.
 */
function StoredMessage({ message }: { message: ChatMessage }) {
  const time = clockTime(message.created_at);
  if (message.role === "player") return <PlayerMessage time={time}>{message.text}</PlayerMessage>;
  if (!isShownCoachMessage(message)) return null;
  return (
    <CoachMessage time={time}>
      <CitedText text={message.text} />
      <BasedOn items={message.based_on} className="mt-2" />
    </CoachMessage>
  );
}

/** History loading: dashed boxes where a question and an answer will sit (never a spinner). */
function HistoryPlaceholders() {
  return (
    <div aria-busy="true" data-slot="chat-placeholders" className="flex flex-col gap-6">
      <Placeholder className="ml-auto h-[64px] w-full max-w-[280px] rounded-lg" />
      <Placeholder className="h-[96px] w-full rounded-md" />
    </div>
  );
}

/** The chat on a finished result: history, the pending exchange, the composer and its states. */
function LiveChat({ analysisId }: { analysisId: string }) {
  const history = useChatHistory(analysisId);
  const ask = useAskCoach(analysisId);
  const [text, setText] = useState("");
  const [sentAt, setSentAt] = useState("");
  // Sticky until reload: the model is down, so the composer stays disabled.
  const [unavailable, setUnavailable] = useState(false);
  const [sendError, setSendError] = useState<SendError | null>(null);
  const [announcement, setAnnouncement] = useState("");
  useLitAnswerPins(history.data?.messages);

  const send = (question: string) => {
    setSendError(null);
    // Cleared on every send, so a second identical answer is still a change the live region reads.
    setAnnouncement("");
    setText("");
    setSentAt(clockTime(new Date().toISOString()));
    ask.mutate(question.trim(), {
      onSuccess: (exchange) => setAnnouncement(spokenAnswer(exchange.answer.text)),
      onError: (error) => {
        // A cut hides the whole chat through the shared flag: no message of its own.
        if (isFeatureDisabled(error)) return;
        if (isLlmUnavailable(error)) {
          setUnavailable(true);
          return;
        }
        setText(question);
        setSendError(
          isChatNetworkError(error)
            ? { network: true, question }
            : { network: false, message: error instanceof ApiError ? error.message : "" },
        );
      },
    });
  };

  // Prompts only while the composer can send: history loaded, no answer pending, the model not down.
  const prompts = history.data !== undefined && !ask.isPending && !unavailable ? history.data.suggested_prompts : [];

  // A tapped prompt goes the composer's way, but a draft the player typed stays in the composer.
  const pick = (prompt: string) => {
    const draft = text;
    send(prompt);
    setText(draft);
  };

  const change = (value: string) => {
    setText(value);
    setSendError(null);
  };

  return (
    <ChatSection>
      {history.isPending ? <HistoryPlaceholders /> : null}
      {history.isError && history.data === undefined ? <LoadFailed onRetry={() => void history.refetch()} /> : null}
      {history.data?.messages.map((message) => <StoredMessage key={message.id} message={message} />)}
      {ask.isPending ? (
        <>
          <PlayerMessage time={sentAt}>{ask.variables}</PlayerMessage>
          <TypingIndicator label={null} />
        </>
      ) : null}
      <div className="flex min-w-0 flex-col gap-3">
        <SuggestedPrompts prompts={prompts} onPick={pick} />
        {unavailable ? (
          <DisabledComposer id={CHAT_COMPOSER_ID} focusable text={COPY.unavailable} />
        ) : (
          <Composer value={text} onChange={change} onSend={send} pending={ask.isPending} />
        )}
        {sendError?.network ? (
          <div data-slot="chat-network-error" className="flex flex-col items-start gap-3">
            <InlineMessage>{COPY.network}</InlineMessage>
            <Button variant="secondary" onClick={() => send(sendError.question)}>
              {COPY.retry}
            </Button>
          </div>
        ) : null}
        {sendError !== null && !sendError.network && sendError.message ? (
          <InlineMessage>{sendError.message}</InlineMessage>
        ) : null}
        <GroundingNote />
      </div>
      <PoliteAnnouncer message={announcement} />
    </ChatSection>
  );
}

/**
 * The coach chat in the result thread (Story 6.5), placed by the route layer. Nothing while chat is
 * cut (or the config is not loaded) and nothing on a rejection; before the result the disabled
 * line with the grounding note; on a result the live chat.
 */
export function CoachChat({ analysisId, status }: { analysisId: string; status: Status }) {
  const enabled = useChatEnabled();
  if (!enabled || status === "rejection") return null;
  if (status !== "result") {
    return (
      <ChatSection>
        <div className="flex min-w-0 flex-col gap-3">
          <DisabledComposer />
          <GroundingNote />
        </div>
      </ChatSection>
    );
  }
  return <LiveChat analysisId={analysisId} />;
}
