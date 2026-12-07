"use client";

import { Fragment, type ReactNode } from "react";

import { cn } from "@/lib/utils";

import { splitCitations } from "./citations";
import { EvidencePin } from "./EvidencePin";
import { useEvidence } from "./EvidenceProvider";
import { pinNumber } from "./model";

/** Below 768px a pin or citation keeps a 44px hit area (an 18px pin + 13px each side). */
export const PHONE_HIT_AREA = "relative max-md:after:absolute max-md:after:-inset-[13px]";

/** The target a key leads to in the registered model, and its cite handlers; null without one. */
function useCiteTarget(evidenceKey: string) {
  const { model, cite, isLit } = useEvidence();
  const target = model?.targets?.[evidenceKey];
  if (!target) return null;
  return {
    target,
    lit: isLit(evidenceKey),
    onClick: (event: { currentTarget: HTMLElement }) => cite(evidenceKey, event.currentTarget),
  };
}

/**
 * A pin in the thread (Story 4.6): the 18px teal pin as a button named by its target ("Evidence 3,
 * hip movement toward the ball, 7% of body height, confidence high"). Activating it highlights the
 * item and scrolls to it in the panel, or opens the drawer/tray at it. Lit (selected or in the lit
 * pins): a static 2px teal outline. A key without a target shows the plain pin (if numbered).
 */
export function CitePin({ evidenceKey, className }: { evidenceKey: string; className?: string }) {
  const cite = useCiteTarget(evidenceKey);
  if (!cite) {
    const n = pinNumber(evidenceKey);
    return n === null ? null : <EvidencePin n={n} className={className} />;
  }
  return (
    <button
      type="button"
      data-slot="cite-pin"
      data-entry={evidenceKey}
      data-lit={cite.lit || undefined}
      aria-label={cite.target.name}
      onClick={cite.onClick}
      className={cn(
        PHONE_HIT_AREA,
        "inline-flex shrink-0 cursor-pointer rounded-pin",
        cite.lit && "outline-2 outline-offset-2 outline-evidence-teal",
        className,
      )}
    >
      <EvidencePin n={cite.target.n} />
    </button>
  );
}

/**
 * One `[E<n>]` citation in coach text (Story 4.6): a raised teal `[n]` button (n from the ID, never
 * renumbered) named by its target. An ID with no target stays its raw text, so nothing that looks
 * like a pin leads nowhere. `raised={false}` keeps it on the line (the "Based on:" footnote, Story 6.6).
 */
export function InlineCitation({
  evidenceKey,
  raw,
  raised = true,
}: {
  evidenceKey: string;
  raw: string;
  raised?: boolean;
}) {
  const cite = useCiteTarget(evidenceKey);
  if (!cite) return <>{raw}</>;
  return (
    <button
      type="button"
      data-slot="citation"
      data-entry={evidenceKey}
      data-lit={cite.lit || undefined}
      aria-label={cite.target.name}
      onClick={cite.onClick}
      className={cn(
        PHONE_HIT_AREA,
        // DESIGN.md citation: mono pin type in teal, raised 7px.
        raised && "-top-[7px]",
        "mx-px inline cursor-pointer rounded-sm px-px type-pin text-evidence-teal",
        cite.lit && "bg-evidence-tint",
      )}
    >
      [{cite.target.n}]
    </button>
  );
}

/** Coach text with its `[E<n>]` citations as `InlineCitation`s; the rest is plain text. */
export function CitedText({ text }: { text: string }) {
  const segments = splitCitations(text);
  const out: ReactNode[] = [];
  // A citation button is an atomic inline, so the browser may break the line between it and the
  // punctuation after it ("[3]" / ". The…"). Keep that punctuation on the citation's line.
  let carry = "";
  segments.forEach((segment, i) => {
    if (segment.type === "text") {
      out.push(<Fragment key={`t-${i}`}>{carry ? segment.text.slice(carry.length) : segment.text}</Fragment>);
      carry = "";
      return;
    }
    const next = segments[i + 1];
    const glued = next?.type === "text" ? (TRAILING_PUNCTUATION.exec(next.text)?.[0] ?? "") : "";
    const citation = <InlineCitation evidenceKey={segment.id} raw={segment.raw} />;
    out.push(
      glued ? (
        <span key={`c-${i}`} className="whitespace-nowrap">
          {citation}
          {glued}
        </span>
      ) : (
        <Fragment key={`c-${i}`}>{citation}</Fragment>
      ),
    );
    carry = glued;
  });
  return <>{out}</>;
}

/** Punctuation that must not start a line after a citation. */
const TRAILING_PUNCTUATION = /^[.,;:!?)\]]+/;

/**
 * A cited value (Story 4.6): its children (pin, label, value with band) as one button named by the
 * target, activating like `CitePin`; lit, the evidence tint. A key without a target renders the
 * children as they are.
 */
export function CitedValue({
  evidenceKey,
  children,
  className,
}: {
  evidenceKey: string;
  children: ReactNode;
  className?: string;
}) {
  const cite = useCiteTarget(evidenceKey);
  if (!cite)
    return (
      <div data-slot="cited-value" data-entry={evidenceKey} className={className}>
        {children}
      </div>
    );
  return (
    <button
      type="button"
      data-slot="cited-value"
      data-entry={evidenceKey}
      data-lit={cite.lit || undefined}
      aria-label={cite.target.name}
      onClick={cite.onClick}
      className={cn(
        "flex min-h-11 w-full cursor-pointer flex-col items-start gap-2 rounded-sm text-left",
        cite.lit && "bg-evidence-tint",
        className,
      )}
    >
      {children}
    </button>
  );
}
