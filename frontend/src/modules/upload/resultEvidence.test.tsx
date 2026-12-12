// Story 4.5: the result section of the Evidence panel, drawer and tray, built from the typed result
// fixtures through this slice's model (`analysisEvidence`).
import { act, cleanup, render, screen, within } from "@testing-library/react";
import { useMemo } from "react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { AnalysisView } from "@/shared/api";
import { EvidenceChip, EvidencePanel, EvidenceProvider, useRegisterEvidence } from "@/shared/evidence";
import { RESULT_FIXTURES } from "@/test/fixtures/results";

import { analysisEvidence } from "./evidence";

let width = 1344;
function stubWidth(w: number) {
  width = w;
  vi.stubGlobal(
    "matchMedia",
    vi.fn((query: string) => {
      const min = Number(/min-width:\s*(\d+)px/.exec(query)?.[1] ?? 0);
      return {
        get matches() {
          return width >= min;
        },
        media: query,
        addEventListener: () => {},
        removeEventListener: () => {},
      };
    }),
  );
}

beforeEach(() => stubWidth(1344));
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function Register({ view }: { view: AnalysisView }) {
  // One model per view, like SwingThread's memo.
  const model = useMemo(() => analysisEvidence(view), [view]);
  useRegisterEvidence(model);
  return null;
}

function renderResult(view: AnalysisView) {
  return render(
    <EvidenceProvider>
      <Register view={view} />
      <EvidenceChip />
      <EvidencePanel />
    </EvidenceProvider>,
  );
}

const panel = () => screen.getByRole("complementary", { name: "Evidence" });
const slotOrder = (root: Element) =>
  Array.from(
    root.querySelectorAll(
      "[data-slot='evidence-header'], [data-slot='evidence-frames'], [data-slot='evidence-legend'], [data-slot='measurement-card'], [data-slot='more-measurements'], [data-slot='clip-checks'], [data-slot='evidence-other-frames']",
    ),
  ).map((el) => el.getAttribute("data-slot"));
const cardKey = (root: Element) => root.querySelector("[data-slot='measurement-card']")?.getAttribute("data-entry");

describe("Evidence panel on a finished result", () => {
  it("early extension: the panel reads top to bottom as the AC says; chip and count = evidence items", () => {
    const { container } = renderResult(RESULT_FIXTURES.earlyExtension);
    const aside = panel();
    expect(slotOrder(aside)).toEqual([
      "evidence-header",
      "evidence-frames",
      "evidence-legend",
      "measurement-card",
      "more-measurements",
      "clip-checks",
      "evidence-other-frames",
    ]);
    const header = aside.querySelector("[data-slot='evidence-header']")!;
    expect(header.querySelector("svg")).toBeTruthy();
    expect(within(aside).getByRole("heading", { level: 2, name: "Evidence" })).toBeTruthy();
    expect(header.querySelector("[data-slot='evidence-count']")!.textContent).toBe("7 pins");
    expect(header.querySelector("[data-slot='evidence-subtitle']")!.textContent).toBe("Measured from your clip. Cited pins light up.");
    const frames = aside.querySelector("[data-slot='evidence-frames']")!;
    expect(Array.from(frames.querySelectorAll("[data-entry]")).map((e) => e.getAttribute("data-entry"))).toEqual(["E1", "E2"]);
    expect(aside.querySelector("[data-slot='evidence-legend']")!.textContent).toBe("your hips at addressyour address pose");
    const card = aside.querySelector("[data-slot='measurement-card']")!;
    expect(card.getAttribute("data-entry")).toBe("E3");
    expect(card.querySelector("[data-slot='measurement-display']")!.className).toContain("type-measure-hero");
    expect(card.querySelector("[data-slot='measurement-display']")!.textContent).toBe("7%");
    expect(card.querySelector("[data-slot='measurement-unit']")!.textContent).toBe("of body height");
    expect(card.querySelector("[data-slot='ruler-start']")!.textContent).toBe("0%");
    expect(card.querySelector("[data-slot='ruler-rule-label']")!.textContent).toBe("rule 9%");
    expect(card.querySelector("[data-slot='ruler-end']")!.textContent).toBe("10%");
    expect(card.querySelector("[data-slot='ruler-potential-tick']")).toBeNull();
    expect(card.querySelector("[data-slot='confidence-band']")!.textContent).toBe("confidence: high");
    expect(within(aside).getByRole("button", { name: /3 more measurements/ })).toBeTruthy();
    expect(within(aside).getByRole("button", { name: "Clip checks passed · 5 of 5" })).toBeTruthy();
    const other = aside.querySelector("[data-slot='evidence-other-frames']")!;
    expect(Array.from(other.querySelectorAll("[data-entry]")).map((e) => e.getAttribute("data-entry"))).toEqual(["E7"]);
    expect(container.querySelector("[data-slot='evidence-chip']")!.textContent).toBe("Evidence · 7");
  });

  it("n more measurements: the collapsed line, then each with pin, label, value and band; activating one selects it", async () => {
    const user = userEvent.setup();
    renderResult(RESULT_FIXTURES.earlyExtension);
    const aside = panel();
    const row = within(aside).getByRole("button", { name: /3 more measurements/ });
    expect(row.getAttribute("aria-expanded")).toBe("false");
    expect(aside.querySelector("[data-slot='more-measurements-line']")!.textContent).toBe(
      "posture angle change · hand path over the top · trail hip sway",
    );
    expect(aside.querySelector("[data-slot='more-measurement']")).toBeNull();
    await user.click(row);
    expect(row.getAttribute("aria-expanded")).toBe("true");
    const rows = Array.from(aside.querySelectorAll("[data-slot='more-measurement']"));
    expect(rows.map((r) => r.getAttribute("data-entry"))).toEqual(["E4", "E5", "E6"]);
    expect(rows.map((r) => r.querySelector("[data-slot='pin']")!.textContent)).toEqual(["4", "5", "6"]);
    expect(rows[0].textContent).toContain("Posture angle change");
    expect(rows[0].querySelector("[data-slot='measurement-display']")!.textContent).toBe("6°");
    expect(rows.map((r) => r.querySelector("[data-slot='confidence-band']")!.textContent)).toEqual([
      "confidence: high",
      "confidence: medium",
      "confidence: low",
    ]);
    (rows[0] as HTMLElement).focus();
    await user.keyboard("{Enter}");
    expect(cardKey(aside)).toBe("E4");
    expect(aside.querySelector("[data-slot='measurement-card']")!.getAttribute("aria-current")).toBe("true");
    // The list stays put: the activated row is still there, focused and lit.
    expect(rows[0].isConnected).toBe(true);
    expect(document.activeElement).toBe(rows[0]);
    expect(rows[0].getAttribute("aria-current")).toBe("true");
    expect(rows[0].className).toEqual(expect.stringContaining("bg-evidence-tint"));
    expect(Array.from(aside.querySelectorAll("[data-slot='more-measurement']")).map((r) => r.getAttribute("data-entry"))).toEqual([
      "E4",
      "E5",
      "E6",
    ]);
    await user.click(rows[1] as HTMLElement);
    expect(cardKey(aside)).toBe("E5");
    expect(rows[0].getAttribute("aria-current")).toBeNull();
    await user.click(row);
    expect(row.getAttribute("aria-expanded")).toBe("false");
    expect(aside.querySelector("[data-slot='more-measurement']")).toBeNull();
  });

  it("clip checks: every check with its display; collapsed again on remount", async () => {
    const user = userEvent.setup();
    const { unmount } = renderResult(RESULT_FIXTURES.earlyExtension);
    const row = within(panel()).getByRole("button", { name: "Clip checks passed · 5 of 5" });
    await user.click(row);
    const checks = Array.from(panel().querySelectorAll("[data-slot='clip-check']"));
    expect(checks.map((c) => c.querySelector("[data-slot='clip-check-display']")!.textContent)).toEqual([
      "Down the line view",
      "Whole body and hands in frame",
      "120 fps",
      "Good light, sharp frames",
      "One swing found",
    ]);
    expect(panel().querySelector("[data-slot='clip-checks'] [data-slot='inline-message']")).toBeNull();
    unmount();
    renderResult(RESULT_FIXTURES.earlyExtension);
    expect(within(panel()).getByRole("button", { name: "Clip checks passed · 5 of 5" }).getAttribute("aria-expanded")).toBe("false");
  });

  it("60 fps: the warn check counts as passed, the shared warning line inside, no 'confidence: high'", async () => {
    const user = userEvent.setup();
    renderResult(RESULT_FIXTURES.sixtyFps);
    const aside = panel();
    await user.click(within(aside).getByRole("button", { name: "Clip checks passed · 5 of 5" }));
    const fps = aside.querySelector("[data-slot='clip-check'][data-outcome='warn']")!;
    expect(fps.querySelector("[data-slot='clip-check-display']")!.textContent).toBe("60 fps");
    expect(fps.querySelector("[aria-hidden='true']")!.textContent).toBe("!");
    const warning = aside.querySelector("[data-slot='clip-checks'] [data-slot='inline-message']")!;
    expect(warning.getAttribute("data-variant")).toBe("warning");
    expect(warning.textContent).toContain("Filmed at 60 fps");
    await user.click(within(aside).getByRole("button", { name: /more measurements/ }));
    expect(aside.textContent).not.toContain("confidence: high");
  });

  it.each([
    ["earlyExtension", "E3"],
    ["twoVerifiedFaults", "E3"],
    ["possibleFault", "E3"],
    ["noFaultWithObservation", "E4"],
    ["noFaultNoObservation", "E3"],
    ["sixtyFps", "E3"],
    ["oldResult", "E3"],
  ] as const)("%s: the card cites %s by default", (name, key) => {
    renderResult(RESULT_FIXTURES[name]);
    expect(cardKey(panel())).toBe(key);
  });

  it("a possible fault: the card's ruler ticks the potential threshold", () => {
    renderResult(RESULT_FIXTURES.possibleFault);
    const card = panel().querySelector("[data-slot='measurement-card']")!;
    expect(card.querySelector("[data-slot='ruler-potential-label']")!.textContent).toBe("5%");
  });

  it.each(Object.keys(RESULT_FIXTURES) as (keyof typeof RESULT_FIXTURES)[])(
    "%s: every measurement value in the panel shows its band",
    async (name) => {
      const user = userEvent.setup();
      renderResult(RESULT_FIXTURES[name]);
      await user.click(within(panel()).getByRole("button", { name: /more measurements/ }));
      const values = panel().querySelectorAll("[data-slot='measurement-value']");
      expect(values).toHaveLength(4);
      values.forEach((v) => expect(v.querySelector("[data-slot='confidence-band']")!.textContent).toMatch(/^confidence: /));
    },
  );

  it("old result: the card shows the full display, no ruler, its band", () => {
    renderResult(RESULT_FIXTURES.oldResult);
    const card = panel().querySelector("[data-slot='measurement-card']")!;
    expect(card.querySelector("[data-slot='threshold-ruler']")).toBeNull();
    expect(card.querySelector("[data-slot='measurement-display']")!.textContent).toBe("7% of body height");
    expect(card.querySelector("[data-slot='confidence-band']")!.textContent).toBe("confidence: high");
  });
});

describe("drawer and tray on a finished result", () => {
  it("the drawer (768–1343px) shows the panel's content", async () => {
    stubWidth(1100);
    const user = userEvent.setup();
    const { container } = renderResult(RESULT_FIXTURES.earlyExtension);
    await user.click(container.querySelector<HTMLElement>("[data-slot='evidence-chip']")!);
    const drawer = await screen.findByRole("dialog");
    expect(slotOrder(drawer)).toEqual([
      "evidence-header",
      "evidence-frames",
      "evidence-legend",
      "measurement-card",
      "more-measurements",
      "clip-checks",
      "evidence-other-frames",
    ]);
    expect(cardKey(drawer)).toBe("E3");
  });

  it("the tray (<768px): frames and measurement cards in one row under 'Evidence · pinned live'", async () => {
    stubWidth(390);
    const user = userEvent.setup();
    const { container } = renderResult(RESULT_FIXTURES.earlyExtension);
    await act(async () => user.click(container.querySelector<HTMLElement>("[data-slot='evidence-chip']")!));
    const tray = await screen.findByRole("dialog", { name: "Evidence · pinned live" });
    const row = tray.querySelector("[data-slot='evidence-tray-row']")!;
    const items = Array.from(row.children).map(
      (el) => `${el.getAttribute("data-slot")}:${el.getAttribute("data-entry") ?? el.querySelector("[data-entry]")?.getAttribute("data-entry")}`,
    );
    expect(items).toEqual([
      "evidence-entry:E1",
      "evidence-entry:E2",
      "measurement-card:E3",
      "measurement-card:E4",
      "measurement-card:E5",
      "measurement-card:E6",
      "evidence-entry:E7",
    ]);
    const cards = row.querySelectorAll("[data-slot='measurement-card']");
    cards.forEach((card) => {
      expect(card.className).toContain("w-[260px]");
      expect(card.querySelector("[data-slot='confidence-band']")).toBeTruthy();
    });
  });
});
