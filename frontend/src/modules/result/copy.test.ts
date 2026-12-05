// @vitest-environment node
// The UI band phrases are the rule table's `coach.band_phrases` (the same wording the template
// explanation uses): a change in config/rules.yaml fails here until copy.ts follows.
import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";
import { parse } from "yaml";

import { RESULT_COPY } from "./copy";

const rules = parse(fs.readFileSync(path.resolve(__dirname, "../../../../config/rules.yaml"), "utf8"));

describe("RESULT_COPY.bandPhrase", () => {
  it("equals coach.band_phrases in config/rules.yaml", () => {
    const { high, medium, low } = rules.coach.band_phrases;
    expect(RESULT_COPY.bandPhrase).toEqual({ high, medium, low });
  });
});
