// @vitest-environment node
// The guide's slug list equals the `GuideStep` enum in the committed openapi.json (same values, same
// order), and `/api/config`'s `guide_steps` uses that enum: a renamed slug in rules.yaml fails here
// once the contract is regenerated (AR-28, AR-32).
import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { GUIDE_STEPS, guideStepHref, guideStepNumber, isGuideStep } from "./slugs";

const openapi = JSON.parse(fs.readFileSync(path.resolve(__dirname, "../../../openapi.json"), "utf8"));
const schemas = openapi.components.schemas;

describe("GUIDE_STEPS", () => {
  it("equals the GuideStep enum in openapi.json, in order", () => {
    expect(schemas.GuideStep.type).toBe("string");
    expect([...GUIDE_STEPS]).toEqual(schemas.GuideStep.enum);
  });

  it("is what /api/config's guide_steps items reference", () => {
    expect(schemas.ConfigOut.properties.guide_steps).toMatchObject({
      type: "array",
      items: { $ref: "#/components/schemas/GuideStep" },
    });
    expect(schemas.ConfigOut.required).toContain("guide_steps");
  });

  it("has six unique slugs with numbers and hrefs from their position", () => {
    expect(new Set(GUIDE_STEPS).size).toBe(6);
    expect(GUIDE_STEPS.map(guideStepNumber)).toEqual([1, 2, 3, 4, 5, 6]);
    expect(guideStepHref("frame-rate")).toBe("/guide/frame-rate");
  });

  it("knows its own slugs only", () => {
    for (const slug of GUIDE_STEPS) expect(isGuideStep(slug)).toBe(true);
    for (const slug of ["sway", "", "View", "guide", "frame_rate"]) expect(isGuideStep(slug)).toBe(false);
  });
});
