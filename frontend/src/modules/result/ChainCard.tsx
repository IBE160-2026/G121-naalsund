import type { ReactNode } from "react";

import { cn } from "@/lib/utils";
import type { AnalysisResult, ChainLink, FaultItem } from "@/shared/api";
import { CoachMessage } from "@/shared/conversation";
import { CitePin, ConfidenceBand } from "@/shared/evidence";

import { RESULT_COPY as COPY } from "./copy";
import { JUMP_SCROLL_MARGIN, JumpHeading } from "./JumpHeading";
import { type ChainRole, type ChainValue, chainLinksOf, chainValueOf, jumpId } from "./select";

/** DESIGN.md chain-link tokens: inferred (dashed SVG outline), measured, verified. */
const INFERRED_CLASS = "chain-link-inferred bg-paper";
const SOLID_CLASS: Record<Exclude<ChainRole, "cause">, string> = {
  mechanism: "chain-link-measured border-[1.2px] border-ink-2 bg-card",
  fault: "chain-link-verified border-[1.4px] border-ink bg-paper-2",
};

/** A link is inferred (dashed, "Likely cause") when it is the cause or the engine marks it `likely`. */
const isInferred = (link: ChainLink) => link.role === "cause" || link.likely;

const DASH_STROKE = 1.2;
const FRAME_RADIUS = 10;

/**
 * The inferred link's 1.2px ink-2 dashed (5 4) outline, drawn as an SVG rect over the box because a
 * CSS dashed border cannot set the pattern (as `shared/ui/placeholder.tsx`).
 */
function DashedOutline() {
  const rx = FRAME_RADIUS - DASH_STROKE / 2;
  return (
    <svg
      data-slot="chain-link-outline"
      aria-hidden="true"
      focusable="false"
      className="pointer-events-none absolute top-[0.6px] left-[0.6px] size-[calc(100%-1.2px)] overflow-visible"
    >
      <rect
        width="100%"
        height="100%"
        rx={rx}
        ry={rx}
        strokeWidth={DASH_STROKE}
        strokeDasharray="5 4"
        className="fill-none stroke-ink-2"
      />
    </svg>
  );
}

/** The 18px ink-2 arrow between links: pointing right from `md` up, down below it. */
function ChainArrow() {
  return (
    <svg
      data-slot="chain-arrow"
      aria-hidden="true"
      focusable="false"
      width="18"
      height="18"
      viewBox="0 0 18 18"
      className="shrink-0 rotate-90 self-center text-ink-2 md:rotate-0"
    >
      <path
        d="M2 9h13M10 4l5 5-5 5"
        fill="none"
        stroke="currentColor"
        strokeWidth={1.4}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function ChainLinkBox({ link, value }: { link: ChainLink; value: ChainValue }) {
  const role = link.role;
  const inferred = isInferred(link);
  const label = inferred ? COPY.chainRole.cause : COPY.chainRole[role];
  const pins = link.evidence_ids ?? [];
  return (
    <div
      data-slot="chain-link"
      data-role={role}
      className={cn(
        "relative flex min-w-0 flex-1 flex-col gap-2 rounded-frame p-3",
        inferred || role === "cause" ? INFERRED_CLASS : SOLID_CLASS[role],
      )}
    >
      {inferred ? <DashedOutline /> : null}
      <p className="relative type-label-sm text-ink-2">{label}</p>
      <p className="relative type-card-title break-words text-ink">{link.label}</p>
      {value.value !== null || pins.length > 0 ? (
        <p data-slot="chain-value" className="relative flex min-w-0 flex-wrap items-center gap-2">
          {value.value !== null ? (
            <span className="type-measure-inline break-all text-evidence-teal">{value.value}</span>
          ) : null}
          {pins.map((id, i) => (
            <CitePin key={`${id}-${i}`} evidenceKey={id} />
          ))}
        </p>
      ) : null}
      {value.band !== null ? <ConfidenceBand level={value.band} className="relative" /> : null}
    </div>
  );
}

/**
 * The Why section for one verified fault (Story 4.8; DESIGN.md Fault chain): the coach's intro line,
 * the chain card (cause → mechanism → fault, left to right from `md`, stacked below) and the dashed
 * legend directly under it. No link → no section.
 */
export function WhySection({ result, fault, time }: { result: AnalysisResult; fault: FaultItem; time: string }) {
  const links = chainLinksOf(fault);
  if (links.length === 0) return null;
  const value = chainValueOf(result, fault);
  return (
    <section
      data-slot="why"
      data-fault={fault.key}
      aria-label={COPY.whyLabel(fault.label)}
      className={cn("flex min-w-0 flex-col gap-4", JUMP_SCROLL_MARGIN)}
    >
      <JumpHeading id={jumpId("why", fault.key)}>{COPY.whyLabel(fault.label)}</JumpHeading>
      <CoachMessage time={time}>
        <p data-slot="why-intro">{COPY.whyIntro}</p>
      </CoachMessage>
      <div className="flex min-w-0 flex-col gap-2">
        <div
          data-slot="chain-card"
          className="flex min-w-0 flex-col items-stretch gap-2 rounded-md border border-hairline bg-card p-4 md:flex-row"
        >
          {links.map((link, i) => (
            <ChainStep key={`${link.role}-${i}`} first={i === 0}>
              <ChainLinkBox link={link} value={value} />
            </ChainStep>
          ))}
        </div>
        {links.some(isInferred) ? (
          <p data-slot="chain-legend" className="flex items-center gap-2 type-meta text-ink-2">
            <svg aria-hidden="true" focusable="false" width="22" height="12" className="shrink-0 overflow-visible">
              <rect
                x="0.6"
                y="0.6"
                width="20.8"
                height="10.8"
                rx="2"
                strokeWidth={1.2}
                strokeDasharray="5 4"
                className="fill-none stroke-ink-2"
              />
            </svg>
            {COPY.chainLegend}
          </p>
        ) : null}
      </div>
    </section>
  );
}

/** A link preceded by its arrow (none before the first); the arrow is decorative. */
function ChainStep({ first, children }: { first: boolean; children: ReactNode }) {
  if (first) return <>{children}</>;
  return (
    <>
      <ChainArrow />
      {children}
    </>
  );
}
