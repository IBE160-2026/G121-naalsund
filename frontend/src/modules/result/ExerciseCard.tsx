import { cn } from "@/lib/utils";
import type { Exercise, FaultItem } from "@/shared/api";
import { CoachMessage } from "@/shared/conversation";

import { RESULT_COPY as COPY } from "./copy";
import { JUMP_SCROLL_MARGIN, JumpHeading } from "./JumpHeading";
import { exercisesOf, jumpId, lowerFirst } from "./select";

function ExerciseHalf({
  slot,
  label,
  exercise,
  divided,
}: {
  slot: "exercise-drill" | "exercise-mobility";
  label: string;
  exercise: Exercise;
  /** Not the first half: a hairline above it, beside it from `md`. */
  divided: boolean;
}) {
  const notice = slot === "exercise-mobility" ? exercise.notice : null;
  return (
    <div
      data-slot={slot}
      className={cn(
        "flex min-w-0 flex-1 flex-col gap-2 p-5",
        divided && "border-t border-hairline md:border-t-0 md:border-l",
      )}
    >
      <p className="type-label-sm text-ink-2">{label}</p>
      <p className="type-exercise-name break-words text-clay">{exercise.name}</p>
      <p className="type-dose text-ink">{exercise.dose}</p>
      {exercise.instructions.length > 0 ? (
        <ul className="flex flex-col gap-1 type-body text-ink-2">
          {exercise.instructions.map((line, i) => (
            <li key={i} className="break-words">
              {line}
            </li>
          ))}
        </ul>
      ) : null}
      {notice ? (
        <p data-slot="medical-notice" role="note" className="mt-1 rounded-frame bg-paper-2 px-3 py-2 type-meta text-ink-2">
          {notice}
        </p>
      ) : null}
    </div>
  );
}

/**
 * The Practise section for one verified fault (Story 4.8; DESIGN.md Exercise card): the coach's intro
 * line, then one card with the drill and the mobility exercise split by a hairline (vertical from
 * `md`). The mobility half always carries the undismissible medical notice from the result; without
 * a notice it is not shown. No exercise → no section.
 */
export function PractiseSection({ fault, several, time }: { fault: FaultItem; several: boolean; time: string }) {
  const { drill, mobility } = exercisesOf(fault);
  if (drill === null && mobility === null) return null;
  return (
    <section
      data-slot="practise"
      data-fault={fault.key}
      aria-label={COPY.practiseLabel(fault.label)}
      className={cn("flex min-w-0 flex-col gap-4", JUMP_SCROLL_MARGIN)}
    >
      <JumpHeading id={jumpId("practise", fault.key)}>{COPY.practiseLabel(fault.label)}</JumpHeading>
      <CoachMessage time={time}>
        <p data-slot="practise-intro">{COPY.practiseIntro(several)}</p>
      </CoachMessage>
      <div data-slot="exercise-card" className="flex min-w-0 flex-col rounded-md border border-hairline bg-card md:flex-row">
        {drill !== null ? (
          <ExerciseHalf slot="exercise-drill" label={COPY.drillFor(lowerFirst(fault.label))} exercise={drill} divided={false} />
        ) : null}
        {mobility !== null ? (
          <ExerciseHalf slot="exercise-mobility" label={COPY.mobilityFor} exercise={mobility} divided={drill !== null} />
        ) : null}
      </div>
    </section>
  );
}
