"use client";

import { type DragEvent, useState } from "react";

import type { UploadLimits } from "@/shared/api";
import { cn } from "@/lib/utils";

import { NEW_SWING_COPY as COPY } from "./copy";

const STROKE_PX = 1.4;
/** `rounded-lg` (18px) minus half the stroke, so the dashed rect follows the card's corner. */
const RX = 18 - STROKE_PX / 2;

type DropZoneProps = {
  limits: UploadLimits;
  /** An upload runs, or the library is full: no picker, drops ignored. */
  disabled: boolean;
  /** The library-full look: paper-2 fill, ink-2 text. */
  full?: boolean;
  /** Opens the hidden file input. */
  onChoose: () => void;
  /** A file was dropped (desktop). */
  onDrop: (files: FileList) => void;
  /** The id of the inline message under the zone, for `aria-describedby`. */
  describedBy?: string;
};

/** The library note: information, never a control (no toggle, UX-DR30). */
export function LibraryNote({ className }: { className?: string }) {
  return (
    <div data-slot="library-note" className={cn("flex flex-col gap-1", className)}>
      <p className="type-card-title-sm text-ink">{COPY.libraryNote}</p>
      <p className="type-meta text-ink-2">{COPY.libraryDetail}</p>
    </div>
  );
}

function UploadCircle() {
  return (
    <svg viewBox="0 0 48 48" width={48} height={48} aria-hidden="true" focusable="false" className="shrink-0">
      <circle cx="24" cy="24" r="24" className="fill-paper-2" />
      <path
        d="M24 32 V17 M17.5 23 L24 16.5 L30.5 23"
        className="fill-none stroke-clay"
        strokeWidth={2.2}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

/**
 * The drop zone (UX-DR30): a thread-wide card with a 1.4px dashed ink-2 outline (dash 7 6), the
 * title, "or choose a file · formats · max n s" (from config), a hairline and the library note.
 * Desktop drops a clip on it; anywhere on the card, or the "choose a file" button, opens the picker.
 */
export function DropZone({ limits, disabled, full = false, onChoose, onDrop, describedBy }: DropZoneProps) {
  const [over, setOver] = useState(false);

  const onDragOver = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    event.dataTransfer.dropEffect = disabled ? "none" : "copy";
    if (!disabled) setOver(true);
  };
  const onDropFiles = (event: DragEvent<HTMLDivElement>) => {
    // Always prevent the default, so a refused drop never makes the browser open the file.
    event.preventDefault();
    setOver(false);
    if (disabled) return;
    if (event.dataTransfer.files.length > 0) onDrop(event.dataTransfer.files);
  };
  const open = () => {
    if (!disabled) onChoose();
  };

  return (
    <div
      data-slot="drop-zone"
      data-disabled={disabled ? "true" : undefined}
      data-full={full ? "true" : undefined}
      onDragOver={onDragOver}
      onDragEnter={onDragOver}
      onDragLeave={(event) => {
        // Moving onto a child element also fires dragleave; only leaving the card clears the highlight.
        if (event.currentTarget.contains(event.relatedTarget as Node | null)) return;
        setOver(false);
      }}
      onDrop={onDropFiles}
      onClick={open}
      className={cn(
        "relative flex w-full min-w-0 flex-col items-center gap-4 rounded-lg px-6 pt-7 pb-6 text-center",
        full ? "bg-paper-2 text-ink-2" : "bg-card text-ink",
        disabled ? "cursor-not-allowed" : "cursor-pointer",
        over && "bg-paper",
      )}
    >
      <svg
        data-slot="drop-zone-outline"
        aria-hidden="true"
        focusable="false"
        className="pointer-events-none absolute top-[0.7px] left-[0.7px] size-[calc(100%-1.4px)] overflow-visible"
      >
        <rect
          width="100%"
          height="100%"
          rx={RX}
          ry={RX}
          className={cn("fill-none", over ? "stroke-clay" : "stroke-ink-2")}
          strokeWidth={STROKE_PX}
          strokeDasharray="7 6"
        />
      </svg>
      <UploadCircle />
      <div className="relative flex flex-col items-center gap-1">
        <p className={cn("type-card-title-lg", full ? "text-ink-2" : "text-ink")}>{COPY.dropTitle}</p>
        <p className="type-body text-ink-2">
          {COPY.dropLinePrefix}
          <button
            type="button"
            // aria-disabled, not disabled: a keyboard user who just activated it keeps focus while
            // the clip is read and sent. `open` does nothing while disabled.
            aria-disabled={disabled ? true : undefined}
            aria-describedby={describedBy}
            onClick={(event) => {
              event.stopPropagation();
              open();
            }}
            className={cn(
              "inline-flex min-h-11 items-center type-body underline underline-offset-2 aria-disabled:cursor-not-allowed",
              disabled ? "text-ink-2" : "text-clay",
            )}
          >
            {COPY.chooseFile}
          </button>
          {COPY.dropLineSuffix(limits)}
        </p>
      </div>
      <div className="relative w-full border-t border-hairline pt-4">
        <LibraryNote />
      </div>
    </div>
  );
}
