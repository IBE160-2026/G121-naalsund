"use client";

import { ArrowUp } from "lucide-react";
import { type KeyboardEvent, useLayoutEffect, useRef } from "react";

import { cn } from "@/lib/utils";

import { CHAT_COPY as COPY } from "./copy";

/** The composer's DOM id: the "Ask the coach" chip and link focus it (through the route layer). */
export const CHAT_COMPOSER_ID = "coach-composer";

/** The textarea grows with its text up to about five lines, then scrolls (also its max-height). */
const MAX_HEIGHT_PX = 128;

type ComposerProps = {
  value: string;
  onChange: (value: string) => void;
  /** Called with the text as typed when it holds more than whitespace. */
  onSend: (text: string) => void;
  /** Awaiting an answer: the text cannot change and nothing can be sent; focus stays. */
  pending: boolean;
};

/**
 * The live composer (DESIGN.md Composer): a card pill with an ink border, a textarea and a 36px
 * clay send circle. Enter sends (not with Shift, not while an IME composes), Shift+Enter adds a
 * line; an empty or whitespace-only text is not sendable.
 */
export function Composer({ value, onChange, onSend, pending }: ComposerProps) {
  const ref = useRef<HTMLTextAreaElement>(null);
  const sendable = value.trim() !== "" && !pending;

  useLayoutEffect(() => {
    const area = ref.current;
    if (!area) return;
    area.style.height = "auto";
    area.style.height = `${Math.min(area.scrollHeight, MAX_HEIGHT_PX)}px`;
  }, [value]);

  const send = () => {
    if (!sendable) return;
    onSend(value);
    // A click on Send disables the button, which would drop focus: keep it in the composer.
    ref.current?.focus();
  };

  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing || event.keyCode === 229) return;
    event.preventDefault();
    send();
  };

  return (
    <div
      data-slot="composer"
      data-pending={pending || undefined}
      className="flex min-h-[56px] min-w-0 items-center gap-2 rounded-full border-[1.4px] border-ink bg-card py-[9px] pr-[9px] pl-5"
    >
      <textarea
        ref={ref}
        id={CHAT_COMPOSER_ID}
        rows={1}
        value={value}
        placeholder={COPY.placeholder}
        aria-label={COPY.placeholder}
        readOnly={pending}
        aria-disabled={pending || undefined}
        onChange={(event) => onChange(event.target.value)}
        onKeyDown={onKeyDown}
        style={{ maxHeight: MAX_HEIGHT_PX }}
        className={cn(
          "min-w-0 flex-1 resize-none bg-transparent type-body text-ink outline-none placeholder:text-ink-2",
          pending && "text-ink-2",
        )}
      />
      <button
        type="button"
        data-slot="composer-send"
        aria-label={COPY.send}
        disabled={!sendable}
        onClick={send}
        className="inline-flex size-9 shrink-0 cursor-pointer items-center justify-center self-end rounded-full bg-clay text-paper disabled:cursor-not-allowed disabled:opacity-40"
      >
        <ArrowUp aria-hidden="true" focusable="false" className="size-5" />
      </button>
    </div>
  );
}
