// @vitest-environment node
// Guide copy: one entry per slug, a one-line rule and a 2-4 sentence reason; together the six
// steps state every FR-4 filming rule.
import { describe, expect, it } from "vitest";

import { GUIDE_COPY, GUIDE_STEP_COPY } from "./copy";
import { GUIDE_STEPS } from "./slugs";

const sentences = (text: string) => text.split(/(?<=[.!?])\s+/).filter(Boolean);

describe("guide copy", () => {
  it("has a one-line rule and a short reason for every slug, and nothing else", () => {
    expect(Object.keys(GUIDE_STEP_COPY).sort()).toEqual([...GUIDE_STEPS].sort());
    for (const slug of GUIDE_STEPS) {
      const { rule, reason } = GUIDE_STEP_COPY[slug];
      expect(rule).not.toMatch(/\n/);
      expect(rule.length).toBeLessThanOrEqual(40);
      expect(sentences(reason).length).toBeGreaterThanOrEqual(2);
      expect(sentences(reason).length).toBeLessThanOrEqual(4);
    }
  });

  it("uses the mockup's rules, step 6 with good light", () => {
    expect(GUIDE_STEPS.map((s) => GUIDE_STEP_COPY[s].rule)).toEqual([
      "Down the line only",
      "Phone at hand height, level",
      "2.4–3.7 m away, stable",
      "120 fps recommended",
      "Whole body + club in frame",
      "One swing per clip, in good light",
    ]);
  });

  it("keeps the mockup's step 3 reason verbatim", () => {
    expect(GUIDE_STEP_COPY.distance.reason).toContain(
      "Put the phone on a stand or your bag, behind your hands. Closer cuts off the club; further makes your joints too small to read.",
    );
  });

  it("states every FR-4 item across the six steps", () => {
    const all = GUIDE_STEPS.map((s) => `${GUIDE_STEP_COPY[s].rule} ${GUIDE_STEP_COPY[s].reason}`).join(" ").toLowerCase();
    for (const phrase of ["down the line", "hand height", "level", "2.4–3.7 m", "8–12 ft", "120 fps", "whole body", "club", "one swing", "light"]) {
      expect(all).toContain(phrase);
    }
    expect(all.includes("tripod") || all.includes("stable")).toBe(true);
    expect(all).toMatch(/hands line/);
    expect(all).toMatch(/full swing/);
  });

  it("has the overview's fixed lines", () => {
    expect(GUIDE_COPY.rightHanded).toBe("AIcoach reads right-handed swings for now.");
    expect(GUIDE_COPY.stepOf(3, 6)).toBe("Step 3 of 6");
  });
});
