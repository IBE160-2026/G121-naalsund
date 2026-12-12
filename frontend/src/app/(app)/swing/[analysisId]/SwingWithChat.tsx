"use client";

// The composition root of one swing's page (Story 6.5): the only file that imports both the upload
// slice (the thread) and the chat slice. A server page cannot hand a function to a client
// component, so the chat is composed here and handed to the thread as a render function.
import { CHAT_COMPOSER_ID, CoachChat, useChatEnabled } from "@/modules/chat";
import { SwingThread } from "@/modules/upload";

export function SwingWithChat({ analysisId }: { analysisId: string }) {
  const enabled = useChatEnabled();
  return (
    <SwingThread
      analysisId={analysisId}
      renderChat={(status) => <CoachChat analysisId={analysisId} status={status} />}
      askCoachTarget={enabled ? CHAT_COMPOSER_ID : undefined}
    />
  );
}
