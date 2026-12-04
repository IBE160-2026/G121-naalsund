// All filming-guide copy (FR-4, UX-DR37), keyed by slug. Guide copy is UI copy: it lives here,
// not in `rules.yaml` or the backend. Rules 1-5 follow mockups/05-other-pages.svg; step 6 adds
// "in good light" (the AC wins over the mockup). Step 3's reason ends with the mockup text verbatim.
import type { GuideStep } from "@/shared/api";

export type GuideStepCopy = {
  /** One line: the overview row and the step page's headline. */
  rule: string;
  /** Two to four short lines in ink 2 under the diagram. */
  reason: string;
};

export const GUIDE_STEP_COPY: Record<GuideStep, GuideStepCopy> = {
  view: {
    rule: "Down the line only",
    reason:
      "Film from behind yourself, looking down the target line. AIcoach cannot read a face-on clip, so it says no rather than guess.",
  },
  position: {
    rule: "Phone at hand height, level",
    reason:
      "Set the phone at the height of your hands at address and keep it level. Put it on your hands line, or parallel to it, so your joints are where the coach expects them.",
  },
  distance: {
    rule: "2.4–3.7 m away, stable",
    reason:
      "Keep it 2.4–3.7 m (8–12 ft) from you, on a tripod or anything stable. Put the phone on a stand or your bag, behind your hands. Closer cuts off the club; further makes your joints too small to read.",
  },
  "frame-rate": {
    rule: "120 fps recommended",
    reason:
      "Use slow motion if your phone has it: 120 fps or higher shows the fast part of the swing. Below 30 fps the swing cannot be read.",
  },
  framing: {
    rule: "Whole body + club in frame",
    reason:
      "Keep your whole body and the club in frame for the full swing, from address to finish. Feet or a club cut off is a joint the coach cannot see.",
  },
  "one-swing-light": {
    rule: "One swing per clip, in good light",
    reason:
      "Send one swing per clip: start just before address and stop after the finish. Film in good, even light, not straight into the sun.",
  },
};

export const GUIDE_COPY = {
  /** The top-bar title on every guide page (the phone shell). */
  shellTitle: "Filming guide",
  title: "Film a readable swing",
  meta: "6 steps · about a minute to read",
  rightHanded: "AIcoach reads right-handed swings for now.",
  ready: "I'm ready to film",
  back: "Back",
  next: "Next step",
  stepOf: (n: number, total: number) => `Step ${n} of ${total}`,
} as const;

export const PLACEMENT_DIAGRAM_COPY = {
  label: "Top-down placement: phone 2.4–3.7 m (8–12 ft) behind the player, at hand height, on the target line",
  target: "target",
  phone: "phone",
  you: "you",
  distance: "2.4–3.7 m · 8–12 ft",
} as const;
