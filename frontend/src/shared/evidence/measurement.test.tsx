// Story 4.5: threshold ruler positions, the measurement value with its required band, the
// measurement card (with and without ruler) and the disclosure row.
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it } from "vitest";

import type { MeasurementItem, MeasurementRuler } from "@/shared/api";
import { RESULT_FIXTURES } from "@/test/fixtures/results";

import {
  citedMeasurement,
  Disclosure,
  type EvidenceMeasurement,
  type EvidenceResult,
  MeasurementCard,
  MeasurementValue,
  rulerGeometry,
  rulerPos,
  ThresholdRuler,
  trayMeasurements,
} from ".";

afterEach(cleanup);

const mark = (value: number, display: string) => ({ value, display });

/** Early extension: value 0.07, potential 0.047, fault 0.094, direction above. */
const ABOVE: MeasurementRuler = {
  value_display: "7%",
  unit_line: "of body height",
  start: mark(0, "0%"),
  end: mark(0.1, "10%"),
  potential: mark(0.047, "5%"),
  fault: mark(0.094, "9%"),
};
/** Sway below the rule: value -6, potential 0, fault -3, direction below. */
const BELOW: MeasurementRuler = {
  value_display: "-6°",
  unit_line: null,
  start: mark(0, "0°"),
  end: mark(-10, "-10°"),
  potential: mark(0, "0°"),
  fault: mark(-3, "-3°"),
};
/** Value on the good side of a below rule: value 4, fault -3. */
const GOOD_SIDE: MeasurementRuler = { ...BELOW, value_display: "4°", start: mark(5, "5°"), end: mark(-5, "-5°") };

describe("ruler positions (proportional only)", () => {
  it("above: pos runs from start to end", () => {
    expect(rulerPos(0, ABOVE)).toBe(0);
    expect(rulerPos(0.1, ABOVE)).toBe(1);
    expect(rulerPos(0.07, ABOVE)).toBeCloseTo(0.7);
    expect(rulerPos(0.094, ABOVE)).toBeCloseTo(0.94);
  });

  it("below: the fault side (negative) is drawn on the right; the fill runs from 0 toward the end", () => {
    expect(rulerPos(0, BELOW)).toBe(0);
    expect(rulerPos(-10, BELOW)).toBe(1);
    expect(rulerPos(-3, BELOW)).toBeCloseTo(0.3);
    const g = rulerGeometry(BELOW, -6, false);
    expect(g.fill.left).toBe(0);
    expect(g.fill.width).toBeCloseTo(0.6);
    expect(g.marker).toBeCloseTo(0.6);
  });

  it("below, value on the good side: the fill runs from pos(0) back toward the start", () => {
    const g = rulerGeometry(GOOD_SIDE, 4, false);
    expect(rulerPos(0, GOOD_SIDE)).toBeCloseTo(0.5);
    expect(g.marker).toBeCloseTo(0.1);
    expect(g.fill.left).toBeCloseTo(0.1);
    expect(g.fill.width).toBeCloseTo(0.4);
    expect(g.fault).toBeCloseTo(0.8);
  });

  it("clamps to the ruler and survives a zero-width range", () => {
    expect(rulerPos(0.5, ABOVE)).toBe(1);
    expect(rulerPos(-1, ABOVE)).toBe(0);
    expect(rulerPos(3, { start: mark(0, "0"), end: mark(0, "0") })).toBe(0);
  });

  it("the potential tick only for a possible fault", () => {
    expect(rulerGeometry(ABOVE, 0.07, false).potential).toBeNull();
    expect(rulerGeometry(ABOVE, 0.07, true).potential).toBeCloseTo(0.47);
  });
});

describe("ThresholdRuler", () => {
  it("labels: the start, 'rule …' and the end, all engine strings; decorative", () => {
    const { container } = render(<ThresholdRuler ruler={ABOVE} value={0.07} possible={false} />);
    const ruler = container.querySelector("[data-slot='threshold-ruler']")!;
    expect(ruler.getAttribute("aria-hidden")).toBe("true");
    expect(ruler.querySelector("[data-slot='ruler-start']")!.textContent).toBe("0%");
    expect(ruler.querySelector("[data-slot='ruler-rule-label']")!.textContent).toBe("rule 9%");
    expect(ruler.querySelector("[data-slot='ruler-end']")!.textContent).toBe("10%");
    expect(ruler.querySelector("[data-slot='ruler-track']")!.className).toContain("bg-ruler-track");
    expect(ruler.querySelector("[data-slot='ruler-potential-tick']")).toBeNull();
    expect(ruler.querySelector("[data-slot='ruler-potential-label']")).toBeNull();
    const marker = ruler.querySelector<HTMLElement>("[data-slot='ruler-marker']")!;
    expect(marker.style.left).toBe("70%");
    expect(marker.className).toEqual(expect.stringContaining("border-[3px]"));
    expect(marker.className).toEqual(expect.stringContaining("bg-card"));
    expect(ruler.querySelector<HTMLElement>("[data-slot='ruler-rule-tick']")!.style.left).toBe("94%");
  });

  it("a possible fault adds the potential tick with its display", () => {
    const { container } = render(<ThresholdRuler ruler={ABOVE} value={0.07} possible />);
    expect(container.querySelector("[data-slot='ruler-potential-label']")!.textContent).toBe("5%");
    expect(container.querySelector<HTMLElement>("[data-slot='ruler-potential-tick']")!.style.left).toBe("47%");
  });

  it("below: start '0°' on the left, end '-10°' on the right, fill from the left", () => {
    const { container } = render(<ThresholdRuler ruler={BELOW} value={-6} possible={false} />);
    expect(container.querySelector("[data-slot='ruler-start']")!.textContent).toBe("0°");
    expect(container.querySelector("[data-slot='ruler-end']")!.textContent).toBe("-10°");
    const fill = container.querySelector<HTMLElement>("[data-slot='ruler-fill']")!;
    expect(fill.style.left).toBe("0%");
    expect(fill.style.width).toBe("60%");
  });
});

describe("MeasurementValue", () => {
  it("always shows the band next to the value", () => {
    const { container } = render(<MeasurementValue display="7%" unitLine="of body height" band="medium" size="hero" />);
    const value = container.querySelector("[data-slot='measurement-value']")!;
    expect(value.querySelector("[data-slot='measurement-display']")!.textContent).toBe("7%");
    expect(value.querySelector("[data-slot='measurement-display']")!.className).toContain("type-measure-hero");
    expect(value.querySelector("[data-slot='measurement-unit']")!.textContent).toBe("of body height");
    expect(value.querySelector("[data-slot='confidence-band']")!.textContent).toBe("confidence: medium");
  });

  it("the band is a required prop", () => {
    // @ts-expect-error: a measured value without its band does not type-check.
    const element = <MeasurementValue display="7%" size="row" />;
    expect(element).toBeTruthy();
  });
});

/** A result `MeasurementItem` as the Evidence model's measurement (what `modules/upload` maps). */
function asEvidence(m: MeasurementItem, i: number, possible = false): EvidenceMeasurement {
  return {
    key: `E${i + 3}`,
    n: i + 3,
    label: m.label,
    display: m.display,
    ruleDisplay: m.thresholds.fault.display,
    band: m.band,
    value: m.value,
    ...(m.ruler ? { ruler: m.ruler } : {}),
    possible,
  };
}

describe("MeasurementCard over every fixture", () => {
  it.each(Object.entries(RESULT_FIXTURES))("%s: each measurement value shows a confidence band", (_, view) => {
    const items = view.result!.measurements;
    const { container } = render(
      <>
        {items.map((m, i) => (
          <MeasurementCard key={m.key} measurement={asEvidence(m, i)} />
        ))}
      </>,
    );
    const values = container.querySelectorAll("[data-slot='measurement-value']");
    expect(values).toHaveLength(items.length);
    values.forEach((value, i) => {
      const band = value.querySelector("[data-slot='confidence-band']");
      expect(band?.textContent).toBe(`confidence: ${items[i].band}`);
    });
    // Never a percentage as a band: every band reads one of the three words.
    container
      .querySelectorAll("[data-slot='confidence-band']")
      .forEach((band) => expect(band.textContent).toMatch(/^confidence: (high|medium|low)$/));
  });

  it("60 fps: nothing reads 'confidence: high'", () => {
    const items = RESULT_FIXTURES.sixtyFps.result!.measurements;
    const { container } = render(
      <>
        {items.map((m, i) => (
          <MeasurementCard key={m.key} measurement={asEvidence(m, i)} />
        ))}
      </>,
    );
    expect(container.textContent).not.toContain("confidence: high");
  });

  it("early extension: label, 52px value, unit line, ruler labels, band; the rule in text", () => {
    const [hip] = RESULT_FIXTURES.earlyExtension.result!.measurements;
    const { container } = render(<MeasurementCard measurement={asEvidence(hip, 0)} />);
    const card = screen.getByRole("region", { name: "Hip movement toward the ball" });
    expect(card.className).toEqual(expect.stringContaining("bg-evidence-tint"));
    expect(card.className).toEqual(expect.stringContaining("border-evidence-teal"));
    expect(card.querySelector("[data-slot='pin']")!.textContent).toBe("3");
    expect(card.querySelector("[data-slot='measurement-display']")!.textContent).toBe("7%");
    expect(card.querySelector("[data-slot='measurement-unit']")!.textContent).toBe("of body height");
    expect(card.querySelector("[data-slot='ruler-start']")!.textContent).toBe("0%");
    expect(card.querySelector("[data-slot='ruler-rule-label']")!.textContent).toBe("rule 9%");
    expect(card.querySelector("[data-slot='ruler-end']")!.textContent).toBe("10%");
    expect(within(card).getByText("Rule: 9% of body height.")).toBeTruthy();
    expect(card.querySelector("[data-slot='confidence-band']")!.textContent).toBe("confidence: high");
    // The ruler sits between the value and the band.
    const order = Array.from(container.querySelectorAll("[data-slot='measurement-display'], [data-slot='threshold-ruler'], [data-slot='confidence-band']")).map((el) => el.getAttribute("data-slot"));
    expect(order).toEqual(["measurement-display", "threshold-ruler", "confidence-band"]);
  });

  it("old result without ruler: the full display, no ruler, the band still shown", () => {
    const [hip] = RESULT_FIXTURES.oldResult.result!.measurements;
    expect(hip.ruler).toBeUndefined();
    const { container } = render(<MeasurementCard measurement={asEvidence(hip, 0)} />);
    expect(container.querySelector("[data-slot='threshold-ruler']")).toBeNull();
    expect(container.querySelector("[data-slot='measurement-display']")!.textContent).toBe("7% of body height");
    expect(container.querySelector("[data-slot='confidence-band']")!.textContent).toBe("confidence: high");
  });
});

describe("cited measurement and tray order", () => {
  const items = RESULT_FIXTURES.earlyExtension.result!.measurements.map((m, i) => asEvidence(m, i));
  const result: EvidenceResult = {
    frames: [],
    legend: [],
    measurements: items,
    cited: "E4",
    clipChecks: { items: [], passed: 0, total: 0, warning: null },
    otherFrames: [],
  };

  it("the selection when it is a measurement, else the default", () => {
    expect(citedMeasurement(result, null)?.key).toBe("E4");
    expect(citedMeasurement(result, "E1")?.key).toBe("E4");
    expect(citedMeasurement(result, "E5")?.key).toBe("E5");
    expect(citedMeasurement({ ...result, cited: null }, null)?.key).toBe("E3");
    expect(citedMeasurement({ ...result, measurements: [] }, null)).toBeNull();
  });

  it("tray: the cited card first, then evidence order", () => {
    expect(trayMeasurements(result).map((m) => m.key)).toEqual(["E4", "E3", "E5", "E6"]);
  });
});

describe("Disclosure", () => {
  it("opens and closes in place, aria-expanded, 44px hit area, chevron", async () => {
    const user = userEvent.setup();
    const { container } = render(
      <Disclosure slot="demo" variant="filled" summary={(open) => (open ? "Open" : "Closed")}>
        <p>inside</p>
      </Disclosure>,
    );
    const button = screen.getByRole("button", { name: "Closed" });
    expect(button.getAttribute("aria-expanded")).toBe("false");
    expect(button.className).toEqual(expect.stringContaining("min-h-[66px]"));
    expect(container.querySelector("svg")).toBeTruthy();
    expect(screen.queryByText("inside")).toBeNull();
    await user.click(button);
    expect(button.getAttribute("aria-expanded")).toBe("true");
    expect(screen.getByText("inside")).toBeTruthy();
    expect(document.getElementById(button.getAttribute("aria-controls")!)!.hidden).toBe(false);
    await user.click(button);
    expect(button.getAttribute("aria-expanded")).toBe("false");
    expect(screen.queryByText("inside")).toBeNull();
  });
});
