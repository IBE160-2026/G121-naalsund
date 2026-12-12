import { describe, expect, it } from "vitest";

import { guideStepNumber } from ".";

const GUIDE_STEPS = ["view", "position", "distance", "frame-rate", "framing", "one-swing-light"];

describe("guideStepNumber", () => {
  it("is the slug's 1-based position in guide_steps", () => {
    expect(guideStepNumber("view", GUIDE_STEPS)).toBe(1);
    expect(guideStepNumber("frame-rate", GUIDE_STEPS)).toBe(4);
    expect(guideStepNumber("framing", GUIDE_STEPS)).toBe(5);
  });

  it("is null without config or for an unknown slug", () => {
    expect(guideStepNumber("view", undefined)).toBeNull();
    expect(guideStepNumber("nope", GUIDE_STEPS)).toBeNull();
  });
});
