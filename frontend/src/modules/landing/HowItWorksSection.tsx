import type { ReactNode } from "react";

import { cn } from "@/lib/utils";
import { ConfidenceBand } from "@/shared/evidence";
import { CoachMark } from "@/shared/layout";

import { HOW_IT_WORKS_COPY as COPY, HOW_IT_WORKS_ID } from "./copy";
import { CameraDistance } from "./illustrations/CameraDistance";
import { KeyFrame } from "./illustrations/KeyFrame";
import { BAND_INNER, BAND_PADDING, SECTION_BODY, SECTION_TITLE } from "./layout";

const TITLE_ID = "how-it-works-title";

function Step({ meta, title, text, children }: { meta: string; title: string; text: string; children: ReactNode }) {
  return (
    <li className="flex min-w-0 flex-col gap-2">
      <p className="type-mono-meta text-ink-2">{meta}</p>
      <div className="flex flex-1 flex-col gap-4 rounded-md border border-hairline bg-card p-4">
        <div className="flex min-h-[138px] items-center justify-center rounded-frame bg-paper px-3">
          {children}
        </div>
        <div className="flex flex-col gap-2 px-2 pb-2">
          <h3 className="type-card-title-lg text-ink">{title}</h3>
          <p className="type-body text-ink-2">{text}</p>
        </div>
      </div>
    </li>
  );
}

/** The film → send → read row, `#how-it-works` (UX-DR44). */
export function HowItWorksSection() {
  const { film, send, read } = COPY.steps;
  return (
    <section
      id={HOW_IT_WORKS_ID}
      aria-labelledby={TITLE_ID}
      data-slot="how-it-works"
      className={cn("bg-paper", BAND_PADDING)}
    >
      <div className={cn(BAND_INNER, "flex flex-col gap-8")}>
        <div className="flex flex-col gap-3">
          <h2 id={TITLE_ID} className={SECTION_TITLE}>
            {COPY.title}
          </h2>
          <p className={SECTION_BODY}>{COPY.body}</p>
        </div>
        <ol className="grid gap-6 lg:grid-cols-3 lg:gap-10">
          <Step {...film}>
            <CameraDistance />
          </Step>
          <Step {...send}>
            <div data-slot="file-chip" className="flex items-center gap-3 rounded-lg bg-ink p-[9px] pr-5">
              <div className="w-[48px] shrink-0 overflow-hidden rounded-thumb">
                <KeyFrame variant="address-plain" />
              </div>
              <p className="flex min-w-0 flex-col gap-1">
                <span className="truncate type-step-name text-ink-on-dark">{COPY.file.name}</span>
                <span className="type-mono-meta text-ink-on-dark-2">{COPY.file.length}</span>
              </p>
            </div>
          </Step>
          <Step {...read}>
            <div data-slot="answer-preview" className="flex items-start gap-3">
              <CoachMark size={26} />
              <div className="flex flex-col gap-2">
                <p className="type-card-title-lg text-ink">{COPY.answer.fault}</p>
                <ConfidenceBand level="high" />
                <p className="type-label-strong text-clay">{COPY.answer.drills}</p>
              </div>
            </div>
          </Step>
        </ol>
      </div>
    </section>
  );
}
