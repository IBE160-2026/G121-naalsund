"use client";

import { Dialog } from "@base-ui/react/dialog";
import {
  useEffect,
  useId,
  useRef,
  type ComponentProps,
  type PointerEvent,
  type ReactNode,
  type TouchEvent,
} from "react";

import { cn } from "@/lib/utils";

/** A downward drag of at least this many px on the sheet closes it (UX-DR42). */
export const SWIPE_CLOSE_PX = 80;

// One open sheet at a time (UX-DR42, UX-DR50): each open sheet registers its close function, and
// opening a sheet closes every other one, so sheets never stack.
const openSheets = new Map<string, () => void>();

/** Close every open sheet except `keep`. */
function closeOthers(keep: string) {
  for (const [id, close] of Array.from(openSheets)) {
    if (id !== keep) close();
  }
}

type PopupInitialFocus = ComponentProps<typeof Dialog.Popup>["initialFocus"];
type PopupFinalFocus = ComponentProps<typeof Dialog.Popup>["finalFocus"];

type SheetProps = {
  open: boolean;
  /** Called with false on Esc, a scrim tap or a swipe down (never while `busy`), and with false
   * when another sheet opens. The caller's own actions close the sheet by setting `open`. */
  onOpenChange: (open: boolean) => void;
  /** The `panel-title` heading; it labels the dialog. */
  title: string;
  /** Keep the title for assistive tech only (it still labels the dialog). */
  hideTitle?: boolean;
  /** The consequences line(s), in ink-2. */
  description?: ReactNode;
  children?: ReactNode;
  /** Full-width stacked actions at the bottom. */
  actions?: ReactNode;
  /** While true, Esc, the scrim and a swipe do not close the sheet (an action is in flight). */
  busy?: boolean;
  /** Where focus lands on open. Default (unset): Base UI's default, the first focusable element.
   * `"title"` focuses the title (made programmatically focusable), so a destructive first action
   * is never focused on open and Tab then walks the actions in order. Anything else is passed to
   * Base UI's `Dialog.Popup initialFocus`. */
  initialFocus?: PopupInitialFocus | "title";
  /** Where focus goes on close; passed to Base UI's `Dialog.Popup finalFocus` (default: the opener). */
  finalFocus?: PopupFinalFocus;
  /** Classes for the title (its colour, for example); without it the title is ink. */
  titleClassName?: string;
  className?: string;
};

/**
 * The shared bottom sheet (UX-DR42, UX-DR49, UX-DR50): a card with 18px top corners over the
 * scrim, a 40×5 hairline handle, a `panel-title` title, ink-2 consequences and full-width stacked
 * actions. A modal dialog (Base UI): focus moves in, is trapped, and returns to the opener on
 * close. Full width on a phone, centred at most 480px wide on wider screens; the content scrolls
 * when it is taller than the viewport.
 */
export function Sheet({
  open,
  onOpenChange,
  title,
  hideTitle = false,
  description,
  children,
  actions,
  busy = false,
  initialFocus,
  finalFocus,
  titleClassName,
  className,
}: SheetProps) {
  const id = useId();
  const titleRef = useRef<HTMLHeadingElement>(null);
  const focusTitle = initialFocus === "title";
  const busyRef = useRef(busy);
  const onOpenChangeRef = useRef(onOpenChange);
  useEffect(() => {
    busyRef.current = busy;
    onOpenChangeRef.current = onOpenChange;
  });

  useEffect(() => {
    if (!open) return;
    closeOthers(id);
    openSheets.set(id, () => onOpenChangeRef.current(false));
    return () => {
      openSheets.delete(id);
    };
  }, [open, id]);

  /** A close request from the user (Esc, scrim, swipe); ignored while busy. */
  const requestClose = () => {
    if (!busyRef.current) onOpenChangeRef.current(false);
  };

  // Swipe/drag down to close. Touch uses touch events (they keep firing while the browser pans,
  // unlike pointer events, which it cancels); mouse and pen use pointer events. A drag that starts
  // while the content is scrolled down scrolls it instead of closing.
  const scrollRef = useRef<HTMLDivElement>(null);
  const dragStart = useRef<number | null>(null);
  const atTop = () => (scrollRef.current?.scrollTop ?? 0) <= 0;
  const begin = (y: number) => {
    dragStart.current = atTop() ? y : null;
  };
  const end = (y: number | undefined) => {
    const start = dragStart.current;
    dragStart.current = null;
    if (start !== null && y !== undefined && y - start >= SWIPE_CLOSE_PX) requestClose();
  };
  const onTouchStart = (event: TouchEvent) => begin(event.touches[0]?.clientY ?? 0);
  const onTouchEnd = (event: TouchEvent) => end(event.changedTouches[0]?.clientY);
  // Mouse and pen drag only from the handle, so selecting text or dragging the scrollbar never closes it.
  const onPointerDown = (event: PointerEvent) => {
    if (event.pointerType === "touch") return;
    const onHandle = event.target instanceof Element && event.target.closest("[data-slot='sheet-handle']") !== null;
    if (onHandle) begin(event.clientY);
    else dragStart.current = null;
  };
  const onPointerUp = (event: PointerEvent) => {
    if (event.pointerType !== "touch") end(event.clientY);
  };

  return (
    <Dialog.Root
      open={open}
      onOpenChange={(next) => {
        if (next) onOpenChangeRef.current(true);
        else requestClose();
      }}
    >
      <Dialog.Portal>
        <Dialog.Backdrop data-slot="sheet-scrim" className="fixed inset-0 bg-scrim" />
        <Dialog.Popup
          data-slot="sheet"
          aria-modal="true"
          aria-busy={busy || undefined}
          initialFocus={focusTitle ? titleRef : initialFocus}
          finalFocus={finalFocus}
          onTouchStart={onTouchStart}
          onTouchEnd={onTouchEnd}
          onPointerDown={onPointerDown}
          onPointerUp={onPointerUp}
          className={cn(
            "fixed inset-x-0 bottom-0 mx-auto flex max-h-dvh w-full flex-col overscroll-contain rounded-t-lg bg-card text-ink outline-none md:max-w-[480px]",
            className,
          )}
        >
          <div
            data-slot="sheet-handle"
            aria-hidden="true"
            className="mx-auto mt-3 h-[5px] w-10 shrink-0 rounded-full bg-hairline"
          />
          <div
            ref={scrollRef}
            data-slot="sheet-body"
            className="flex min-h-0 flex-col gap-4 overflow-y-auto overscroll-contain px-6 pt-4 pb-6"
          >
            <Dialog.Title
              ref={titleRef}
              tabIndex={focusTitle ? -1 : undefined}
              className={cn("type-panel-title", titleClassName ?? "text-ink", hideTitle && "sr-only")}
            >
              {title}
            </Dialog.Title>
            {description ? (
              <Dialog.Description render={<div />} className="type-body text-ink-2">
                {description}
              </Dialog.Description>
            ) : null}
            {children}
            {actions ? (
              <div data-slot="sheet-actions" className="flex flex-col gap-3 pt-2 *:w-full">
                {actions}
              </div>
            ) : null}
          </div>
        </Dialog.Popup>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
