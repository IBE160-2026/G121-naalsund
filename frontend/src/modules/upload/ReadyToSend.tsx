"use client";

import type { UploadLimits } from "@/shared/api";
import { CoachMessage } from "@/shared/conversation";
import { Button } from "@/shared/ui";

import { NEW_SWING_COPY as COPY } from "./copy";
import { LibraryNote } from "./DropZone";
import { isKnownLength } from "./precheck";

export type ChosenClip = {
  file: File;
  durationS: number | null;
  thumbnailUrl: string | null;
};

type ReadyToSendProps = {
  clip: ChosenClip;
  limits: UploadLimits;
  /** "HH:MM" for the coach line. */
  time: string;
  onSend: () => void;
  onChooseDifferent: () => void;
};

function PlayMark() {
  return (
    <svg viewBox="0 0 40 40" width={40} height={40} aria-hidden="true" focusable="false">
      <circle cx="20" cy="20" r="20" className="fill-ink opacity-60" />
      <path d="M16 13 L28 20 L16 27 Z" className="fill-ink-on-dark" />
    </svg>
  );
}

/**
 * The phone's ready-to-send preview (UX-DR31, mockup 03-upload-mobile b): the first frame on
 * keyframe ground with a play mark, the file name, "n s of max s", the coach line, the library note
 * in a card, then "Send to the coach" (56px primary) and "Choose a different clip".
 */
export function ReadyToSend({ clip, limits, time, onSend, onChooseDifferent }: ReadyToSendProps) {
  return (
    <div data-slot="ready-to-send" className="flex min-w-0 flex-col gap-6">
      <div className="flex min-w-0 flex-col gap-3">
        <div
          data-slot="ready-preview"
          className="relative flex aspect-[4/3] w-full items-center justify-center overflow-hidden rounded-lg bg-keyframe-ground"
        >
          {clip.thumbnailUrl ? (
            // A local data URL captured in the browser: next/image adds nothing here.
            // eslint-disable-next-line @next/next/no-img-element
            <img src={clip.thumbnailUrl} alt="" className="absolute inset-0 size-full object-contain" />
          ) : null}
          <span className="relative">
            <PlayMark />
          </span>
        </div>
        <div className="flex min-w-0 flex-col gap-1">
          <p className="type-label break-all text-ink">{clip.file.name}</p>
          {isKnownLength(clip.durationS) ? (
            <p data-slot="ready-length" className="type-mono-meta text-ink-2">
              {COPY.preview.length(clip.durationS, limits)}
            </p>
          ) : null}
        </div>
      </div>
      <CoachMessage time={time}>{COPY.preview.coach}</CoachMessage>
      <LibraryNote className="rounded-md border border-hairline bg-card px-4 py-3" />
      <div className="flex flex-col gap-3">
        <Button className="w-full" onClick={onSend}>
          {COPY.preview.send}
        </Button>
        <button
          type="button"
          onClick={onChooseDifferent}
          className="inline-flex min-h-11 items-center justify-center self-center type-body text-ink underline underline-offset-2"
        >
          {COPY.preview.chooseDifferent}
        </button>
      </div>
    </div>
  );
}
