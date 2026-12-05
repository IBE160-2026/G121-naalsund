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
  jumpId,
  jumpTargetsOf,
  leadLine,
  lowerFirst,
  otherFaults,
  practiseCountOf,
  verdictFrameKeysOf,
  verifiedFaults,
} from "./select";
import { RESULT_COPY } from "./copy";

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

describe("jumpId and jumpTargetsOf (Story 4.10)", () => {
  it("builds one id per kind and fault", () => {
    expect(jumpId("verdict", "early_extension")).toBe("jump-verdict-early_extension");
    expect(jumpId("also-checked")).toBe("jump-also-checked");
    expect(jumpId("no-fault")).toBe("jump-no-fault");
  });

  it("one verified fault: Verdict · Why · Practise · Also checked", () => {
    expect(jumpTargetsOf(result("earlyExtension"))).toEqual([
      { id: "jump-verdict-early_extension", label: "Verdict" },
      { id: "jump-why-early_extension", label: "Why" },
      { id: "jump-practise-early_extension", label: "Practise" },
      { id: "jump-also-checked", label: "Also checked" },
    ]);
  });

  it("two verified faults: the verdicts first (band order), then each fault's Why and Practise, labelled with the fault", () => {
    expect(jumpTargetsOf(result("twoVerifiedFaults")).map((t) => t.label)).toEqual([
      "Verdict · Early extension",
      "Verdict · Loss of posture",
      "Why · Early extension",
      "Practise · Early extension",
      "Why · Loss of posture",
      "Practise · Loss of posture",
      "Also checked",
    ]);
    // Over the top (medium) comes first in the result, early extension (high) leads.
    expect(jumpTargetsOf(result("twoVerifiedOutOfOrder")).map((t) => t.id).slice(0, 2)).toEqual([
      "jump-verdict-early_extension",
      "jump-verdict-over_the_top",
    ]);
  });

  it.each(["noFaultNoObservation", "noFaultWithObservation", "possibleFault"] as const)(
    "%s: only one Verdict chip on the no-fault answer",
    (name) => {
      expect(jumpTargetsOf(result(name))).toEqual([{ id: "jump-no-fault", label: "Verdict" }]);
    },
  );

  it("leaves out a section that does not render: no chain, no exercises, no other fault", () => {
    const r = result("earlyExtension");
    const f = fault(r, "early_extension");
    f.chain = [];
    f.drill = null;
    f.mobility = null;
    r.faults = [f];
    expect(jumpTargetsOf(r)).toEqual([{ id: "jump-verdict-early_extension", label: "Verdict" }]);
  });

  it("a mobility exercise without its notice does not count; the drill alone keeps Practise", () => {
    const r = result("mobilityNoNotice");
    expect(jumpTargetsOf(r).map((t) => t.label)).toContain("Practise");
    fault(r, "early_extension").drill = null;
    expect(jumpTargetsOf(r).map((t) => t.label)).not.toContain("Practise");
  });

  it("never offers an 'Ask the coach' chip", () => {
    for (const name of Object.keys(RESULT_FIXTURES) as (keyof typeof RESULT_FIXTURES)[]) {
      expect(jumpTargetsOf(result(name)).map((t) => t.label).join(" ")).not.toMatch(/ask/i);
    }
  });
});

describe("Story 4.11: phone order, practise count and verdict frames", () => {
  const names = Object.keys(RESULT_FIXTURES) as (keyof typeof RESULT_FIXTURES)[];

  it("desktop is the default and unchanged", () => {
    for (const name of names) {
      expect(jumpTargetsOf(result(name), "desktop")).toEqual(jumpTargetsOf(result(name)));
    }
  });

  it("phone over every fixture: the same chips as desktop, ordered Verdicts · Practise · Also checked · Why", () => {
    const kindRank = (id: string) =>
      ["jump-verdict", "jump-no-fault", "jump-practise", "jump-also-checked", "jump-why"].findIndex((p) => id.startsWith(p));
    for (const name of names) {
      const r = result(name);
      const phone = jumpTargetsOf(r, "phone");
      const desktop = jumpTargetsOf(r);
      expect([...phone].sort((a, b) => a.id.localeCompare(b.id))).toEqual([...desktop].sort((a, b) => a.id.localeCompare(b.id)));
      const ranks = phone.map((t) => kindRank(t.id));
      expect(ranks).toEqual([...ranks].sort((a, b) => a - b));
      // Within a kind the faults keep band order.
      const faultOrder = verifiedFaults(r).map((f) => f.key);
      for (const kind of ["verdict", "practise", "why"]) {
        const keys = phone.filter((t) => t.id.startsWith(`jump-${kind}-`)).map((t) => t.id.slice(`jump-${kind}-`.length));
        expect(keys).toEqual(faultOrder.filter((k) => keys.includes(k)));
      }
    }
  });

  it("phone, one fault: Verdict · Practise · Also checked · Why", () => {
    expect(jumpTargetsOf(result("earlyExtension"), "phone").map((t) => t.label)).toEqual([
      "Verdict",
      "Practise",
      "Also checked",
      "Why",
    ]);
  });

  it("phone, two faults: both verdicts, both practise, also checked, both why", () => {
    expect(jumpTargetsOf(result("twoVerifiedFaults"), "phone").map((t) => t.label)).toEqual([
      "Verdict · Early extension",
      "Verdict · Loss of posture",
      "Practise · Early extension",
      "Practise · Loss of posture",
      "Also checked",
      "Why · Early extension",
      "Why · Loss of posture",
    ]);
  });

  it("phone, no fault: one Verdict chip", () => {
    expect(jumpTargetsOf(result("noFaultNoObservation"), "phone")).toEqual([{ id: "jump-no-fault", label: "Verdict" }]);
  });

  it("practiseCountOf sums shown drills and mobility exercises over the verified faults", () => {
    expect(practiseCountOf(result("earlyExtension"))).toEqual({ drills: 1, mobility: 1 });
    expect(practiseCountOf(result("twoVerifiedFaults"))).toEqual({ drills: 2, mobility: 2 });
    // A mobility exercise without its notice is not shown, so not counted.
    expect(practiseCountOf(result("mobilityNoNotice"))).toEqual({ drills: 1, mobility: 0 });
    expect(practiseCountOf(result("noFaultWithObservation"))).toEqual({ drills: 0, mobility: 0 });
    // A possible fault's exercises never count.
    expect(practiseCountOf(result("possibleFault"))).toEqual({ drills: 0, mobility: 0 });
  });

  it("practiseCount copy: singular/plural drills, uncountable mobility, zero parts dropped", () => {
    expect(RESULT_COPY.practiseNext).toBe("Next: what to practise");
    expect(RESULT_COPY.practiseCount(1, 1)).toBe("1 drill · 1 mobility");
    expect(RESULT_COPY.practiseCount(2, 2)).toBe("2 drills · 2 mobility");
    expect(RESULT_COPY.practiseCount(1, 0)).toBe("1 drill");
    expect(RESULT_COPY.practiseCount(0, 2)).toBe("2 mobility");
  });

  it("verdictFrameKeysOf: the fault's cited key frames in event order, at most two", () => {
    const r = result("earlyExtension");
    expect(verdictFrameKeysOf(r, fault(r, "early_extension"))).toEqual(["E1", "E2"]);
    const two = result("twoVerifiedOutOfOrder");
    // Over the top cites the top (E7) and impact (E2) frames: event order top, impact.
    expect(verdictFrameKeysOf(two, fault(two, "over_the_top"))).toEqual(["E7", "E2"]);
    // Three cited frames: address, top, impact → the first two in event order.
    const f = fault(r, "early_extension");
    f.chain = f.chain.map((link) => ({ ...link, evidence_ids: ["E2", "E7", "E1"] }));
    expect(verdictFrameKeysOf(r, f)).toEqual(["E1", "E7"]);
  });

  it("verdictFrameKeysOf: none cited → address and impact; missing frames and bad IDs are skipped", () => {
    const r = result("earlyExtension");
    const f = fault(r, "early_extension");
    f.chain = f.chain.map((link) => ({ ...link, evidence_ids: ["E3"] }));
    expect(verdictFrameKeysOf(r, f)).toEqual(["E1", "E2"]);
    r.evidence = (r.evidence ?? []).filter((e) => e.id !== "E1");
    expect(verdictFrameKeysOf(r, f)).toEqual(["E2"]);
    r.evidence = (r.evidence ?? []).map((e) => (e.id === "E2" ? { ...e, id: "X2" } : e));
    expect(verdictFrameKeysOf(r, f)).toEqual([]);
  });
});
