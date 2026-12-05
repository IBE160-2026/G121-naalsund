// Story 4.7: pure selection for the result view.
import { describe, expect, it } from "vitest";

import type { AnalysisResult } from "@/shared/api";
import { RESULT_FIXTURES } from "@/test/fixtures/results";

import {
  alsoCheckedRowOf,
  cardValueOf,
  checkedLine,
  filmBetterOf,
  impactFrameOf,
  leadLine,
  lowerFirst,
  otherFaults,
  verifiedFaults,
} from "./select";

const result = (name: keyof typeof RESULT_FIXTURES): AnalysisResult => structuredClone(RESULT_FIXTURES[name].result!);
const fault = (r: AnalysisResult, key: string) => r.faults.find((f) => f.key === key)!;

describe("verifiedFaults", () => {
  it("keeps only verified faults, high → medium → low", () => {
    expect(verifiedFaults(result("twoVerifiedOutOfOrder")).map((f) => f.key)).toEqual(["early_extension", "over_the_top"]);
    expect(verifiedFaults(result("twoVerifiedFaults")).map((f) => f.key)).toEqual(["early_extension", "loss_of_posture"]);
  });

  it("keeps the result's order on a tie", () => {
    expect(verifiedFaults(result("twoVerifiedTie")).map((f) => f.key)).toEqual(["loss_of_posture", "early_extension"]);
  });

  it("never lists possible or absent faults; a null band sorts last", () => {
    expect(verifiedFaults(result("possibleFault"))).toEqual([]);
    expect(verifiedFaults(result("noFaultWithObservation"))).toEqual([]);
    const r = result("twoVerifiedTie");
    r.faults[0] = { ...r.faults[0], band: null };
    expect(verifiedFaults(r).map((f) => f.key)).toEqual(["early_extension", "loss_of_posture"]);
  });
});

describe("leadLine", () => {
  it("joins the snapshotted lead and the band phrase", () => {
    expect(leadLine(fault(result("earlyExtension"), "early_extension"))).toBe(
      "Your hips are moving toward the ball through impact. That's early extension, and I'm sure of it.",
    );
    expect(leadLine(fault(result("sixtyFps"), "early_extension"))).toMatch(/That's early extension, I'm fairly sure\.$/);
    expect(leadLine(fault(result("lowBand"), "early_extension"))).toMatch(
      /That's early extension, but I can't be sure from this clip\.$/,
    );
  });

  it("an old result without a lead uses the fault label", () => {
    expect(leadLine(fault(result("oldResult"), "early_extension"))).toBe("Early extension, and I'm sure of it.");
  });
});

describe("cardValueOf", () => {
  it("the deciding measurement's ruler strings and its evidence ID", () => {
    expect(cardValueOf(result("earlyExtension"), fault(result("earlyExtension"), "early_extension"))).toEqual({
      key: "E3",
      label: "Hip movement toward the ball",
      value: "7%",
      unitLine: "of body height",
      rule: "9%",
    });
  });

  it("without a ruler: the full display and the threshold's full display", () => {
    const r = result("oldResult");
    expect(cardValueOf(r, fault(r, "early_extension"))).toEqual({
      key: "E3",
      label: "Hip movement toward the ball",
      value: "7% of body height",
      unitLine: null,
      rule: "9% of body height",
    });
  });

  it("null without the measurement or its numbered evidence item", () => {
    const r = result("earlyExtension");
    const f = fault(r, "early_extension");
    expect(cardValueOf({ ...r, evidence: r.evidence!.filter((e) => e.id !== "E3") }, f)).toBeNull();
    expect(cardValueOf({ ...r, measurements: [] }, f)).toBeNull();
  });
});

describe("impactFrameOf", () => {
  it("the impact key frame among the fault's chain evidence", () => {
    const r = result("earlyExtension");
    expect(impactFrameOf(r, fault(r, "early_extension"))?.id).toBe("E2");
  });

  it("falls back to any impact key frame; none → null", () => {
    const r = result("earlyExtension");
    const f = { ...fault(r, "early_extension"), chain: [] };
    expect(impactFrameOf(r, f)?.id).toBe("E2");
    expect(impactFrameOf({ ...r, evidence: r.evidence!.filter((e) => e.event !== "impact") }, f)).toBeNull();
  });

  it("lowers only the first letter of the frame label", () => {
    expect(lowerFirst("Impact frame")).toBe("impact frame");
  });
});

describe("filmBetterOf", () => {
  it("the first hint, only for a low band", () => {
    const low = result("lowBand");
    expect(filmBetterOf(low, fault(low, "early_extension"))?.guide_step).toBe("framing");
    const high = { ...result("earlyExtension"), film_better: low.film_better };
    expect(filmBetterOf(high, fault(high, "early_extension"))).toBeNull();
    expect(filmBetterOf({ ...low, film_better: [] }, fault(low, "early_extension"))).toBeNull();
  });
});

describe("Story 4.9: otherFaults, alsoCheckedRowOf, checkedLine", () => {
  it("otherFaults: the non-verified faults in result order", () => {
    expect(otherFaults(result("earlyExtension")).map((f) => f.key)).toEqual(["loss_of_posture", "over_the_top"]);
    expect(otherFaults(result("twoVerifiedOutOfOrder")).map((f) => f.key)).toEqual(["loss_of_posture"]);
  });

  it("a not-found row: measurement band, numbered pin, the line without 'No drill.'", () => {
    const r = result("earlyExtension");
    expect(alsoCheckedRowOf(r, fault(r, "loss_of_posture"))).toEqual({
      band: "high",
      pinKey: "E4",
      line: "Posture angle change: 6°, below the 30° fault line.",
    });
    expect(alsoCheckedRowOf(r, fault(r, "over_the_top"))).toEqual({
      band: "medium",
      pinKey: "E5",
      line: "Hand path over the top: 1% of body height, below the 4% fault line.",
    });
  });

  it("a possible row ends with 'No drill.'", () => {
    const r = result("verifiedWithPossibleAndObservation");
    expect(alsoCheckedRowOf(r, fault(r, "loss_of_posture")).line).toBe(
      "Posture angle change: 6°, below the 30° fault line. No drill.",
    );
  });

  it("fault side down → 'above'; without a ruler the threshold's full display", () => {
    const r = result("oldResult");
    const m = r.measurements.find((x) => x.key === "posture_angle_change")!;
    m.thresholds = { potential: { value: 20, display: "20°" }, fault: { value: 10, display: "10°" } };
    expect(alsoCheckedRowOf(r, fault(r, "loss_of_posture")).line).toBe("Posture angle change: 6°, above the 10° fault line.");
    expect(alsoCheckedRowOf(r, fault(r, "over_the_top")).line).toBe(
      "Hand path over the top: 1% of body height, below the 4% of body height fault line.",
    );
  });

  it("missing measurement and evidence item: fault band, no pin, 'No drill.' only for possible", () => {
    const r = result("possibleFault");
    r.measurements = [];
    r.evidence = [];
    expect(alsoCheckedRowOf(r, fault(r, "early_extension"))).toEqual({ band: "medium", pinKey: null, line: "No drill." });
    expect(alsoCheckedRowOf(r, fault(r, "loss_of_posture"))).toEqual({ band: null, pinKey: null, line: null });
  });

  it("checkedLine: result order, lowered labels, possible tagged; no faults → null", () => {
    expect(checkedLine(result("noFaultWithObservation"))).toBe("Checked: early extension · loss of posture · over the top");
    expect(checkedLine(result("possibleFault"))).toBe("Checked: early extension (possible) · loss of posture · over the top");
    const r = result("noFaultNoObservation");
    r.faults = [];
    expect(checkedLine(r)).toBeNull();
  });
});
