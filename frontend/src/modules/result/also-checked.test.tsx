// Story 4.9: "Also checked", the unverified observation card and the no-fault answer in ResultView,
// rendered from the typed result fixtures with a registered cite model so pins are buttons.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, render } from "@testing-library/react";
import { useMemo } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { AnalysisResult, AnalysisView } from "@/shared/api";
import { type EvidenceModel, EvidenceProvider, pinNumber, useRegisterEvidence } from "@/shared/evidence";
import { RESULT_FIXTURES } from "@/test/fixtures/results";

import { ResultView } from ".";

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      if (url !== "/api/config") throw new Error(`unexpected ${url}`);
      return new Response(JSON.stringify({ mock_mode: true, guide_steps: [] }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }),
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function Register({ result }: { result: AnalysisResult }) {
  const model = useMemo<EvidenceModel>(() => {
    const targets: Record<string, { n: number; name: string }> = {};
    for (const e of result.evidence ?? []) {
      const n = pinNumber(e.id);
      if (n !== null) targets[e.id] = { n, name: `Evidence ${n}, ${e.label}` };
    }
    return { subtitle: "", entries: [], targets };
  }, [result]);
  useRegisterEvidence(model);
  return null;
}

function renderView(view: AnalysisView | AnalysisResult) {
  const result = "status" in view ? view.result! : view;
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <EvidenceProvider>
        <Register result={result} />
        <ResultView result={result} time="18:03" />
      </EvidenceProvider>
    </QueryClientProvider>,
  );
}

type Name = keyof typeof RESULT_FIXTURES;
const NAMES = Object.keys(RESULT_FIXTURES) as Name[];
const clone = (name: Name) => structuredClone(RESULT_FIXTURES[name].result!);
const all = (root: ParentNode, selector: string) => Array.from(root.querySelectorAll<HTMLElement>(selector));
const slot = (root: ParentNode, name: string) => root.querySelector<HTMLElement>(`[data-slot='${name}']`);
const follows = (a: Node, b: Node) => Boolean(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
const rows = (root: ParentNode) => all(root, "[data-slot='also-checked-row']");

const OBSERVATION_LABEL = "Unverified — confirm with a coach";
const NO_DRILL = "No drill: this is not in my rule table.";
const LINE_WITH_OBSERVATION = "None of my three rules fired. That's a real answer, so I won't invent a drill.";
const LINE_NO_OBSERVATION =
  "None of my three rules fired, and nothing else stood out that I can measure. That's a real answer.";

describe("Also checked: verified + others", () => {
  it("after practise: card, count, one row per other fault with chip, band, pin and line; no observation card", () => {
    const { container } = renderView(RESULT_FIXTURES.earlyExtension);
    const section = slot(container, "also-checked")!;
    expect(section.tagName).toBe("SECTION");
    expect(section.getAttribute("aria-label")).toBe("Also checked");
    expect(follows(slot(container, "practise")!, section)).toBe(true);
    expect(follows(slot(container, "why")!, section)).toBe(true);

    const card = slot(section, "also-checked-card")!;
    for (const cls of ["bg-card", "border-hairline", "rounded-md"]) expect(card.className).toMatch(new RegExp(`\\b${cls}\\b`));
    const title = card.querySelector<HTMLElement>(".type-card-title-sm")!;
    expect(title.textContent).toBe("Also checked");
    const count = slot(card, "also-checked-count")!;
    expect(count.textContent).toBe("2 other faults in my rule table");
    expect(count.className).toContain("type-meta");
    expect(count.className).toContain("text-ink-2");

    const list = rows(card);
    expect(list.map((r) => [r.getAttribute("data-fault"), r.getAttribute("data-outcome")])).toEqual([
      ["loss_of_posture", "absent"],
      ["over_the_top", "absent"],
    ]);
    expect(list.map((r) => r.querySelector(".type-label-strong")!.textContent)).toEqual(["Loss of posture", "Over the top"]);
    expect(list.map((r) => slot(r, "status-chip")!.textContent)).toEqual(["not found", "not found"]);
    expect(list.map((r) => slot(r, "confidence-band")!.textContent)).toEqual(["confidence: high", "confidence: medium"]);
    expect(list.map((r) => slot(r, "cite-pin")!.textContent)).toEqual(["4", "5"]);
    expect(list.map((r) => slot(r, "also-checked-line")!.textContent)).toEqual([
      "Posture angle change: 6°, below the 30° fault line.",
      "Hand path over the top: 1% of body height, below the 4% fault line.",
    ]);
    expect(slot(list[0], "also-checked-line")!.className).toMatch(/type-meta.*text-ink-2|text-ink-2.*type-meta/);
    // Rows split by hairlines.
    expect(list[0].className).not.toContain("border-t");
    expect(list[1].className).toContain("border-t");
    expect(list[1].className).toContain("border-hairline");

    expect(slot(container, "observation-card")).toBeNull();
  });

  it("a row pin lights its item (Story 4.6)", async () => {
    const { container } = renderView(RESULT_FIXTURES.earlyExtension);
    const pin = rows(container)[0].querySelector<HTMLElement>("[data-slot='cite-pin']")!;
    expect(pin.tagName).toBe("BUTTON");
    expect(pin.getAttribute("data-entry")).toBe("E4");
    expect(pin.getAttribute("aria-label")).toBe("Evidence 4, Posture angle change");
    await act(async () => pin.click());
    expect(pin.getAttribute("data-lit")).toBe("true");
  });
});

describe("StatusChip variants", () => {
  it("possible: card fill + hairline, medium colour; not found: paper-2, ink-2; text only", () => {
    const { container } = renderView(RESULT_FIXTURES.verifiedWithPossibleAndObservation);
    const [lop, otp] = rows(container);
    expect(lop.getAttribute("data-outcome")).toBe("possible");
    const possible = slot(lop, "status-chip")!;
    expect(possible.textContent).toBe("possible");
    expect(possible.getAttribute("data-variant")).toBe("possible");
    for (const cls of ["bg-card", "border", "border-hairline", "text-confidence-medium", "rounded-full", "h-6", "px-2.5", "type-label-sm"]) {
      expect(possible.className.split(/\s+/)).toContain(cls);
    }
    expect(possible.className).not.toContain("bg-paper-2");
    expect(possible.querySelector("svg")).toBeNull();
    expect(slot(lop, "confidence-band")!.textContent).toBe("confidence: medium");
    expect(slot(lop, "also-checked-line")!.textContent).toBe("Posture angle change: 6°, below the 30° fault line. No drill.");

    const notFound = slot(otp, "status-chip")!;
    expect(notFound.textContent).toBe("not found");
    for (const cls of ["bg-paper-2", "text-ink-2", "rounded-full"]) expect(notFound.className.split(/\s+/)).toContain(cls);
    expect(notFound.className).not.toContain("bg-card");
    expect(notFound.className).not.toContain("text-confidence-medium");
  });
});

describe("observation card", () => {
  it("verified + observation: after Also checked, outside verdict / why / practise; label, text, band low, no-drill", () => {
    const { container } = renderView(RESULT_FIXTURES.verifiedWithPossibleAndObservation);
    const cards = all(container, "[data-slot='observation-card']");
    expect(cards).toHaveLength(1);
    const card = cards[0];
    expect(follows(slot(container, "also-checked")!, card)).toBe(true);
    expect(card.closest("[data-slot='verdict'], [data-slot='why'], [data-slot='practise'], [data-slot='also-checked']")).toBeNull();
    expect(card.className).toContain("bg-paper");
    expect(card.className).toContain("rounded-md");
    expect(card.className).toContain("p-5");
    const label = slot(card, "observation-label")!;
    expect(label.textContent).toBe(OBSERVATION_LABEL);
    expect(label.className).toContain("type-label-sm");
    expect(label.className).toContain("text-ink-2");
    const text = slot(card, "observation-text")!;
    expect(text.textContent).toBe("Your trail hip moved 4° away from the target in the backswing.");
    expect(text.className).toContain("type-feel-cue-mobile");
    expect(text.className).toContain("md:type-feel-cue");
    expect(all(card, "[data-slot='confidence-band']").map((b) => b.getAttribute("data-level"))).toEqual(["low"]);
    expect(slot(card, "confidence-band")!.textContent).toBe("confidence: low");
    expect(slot(card, "observation-no-drill")!.textContent).toBe(NO_DRILL);
    // Never a drill or mobility name.
    expect(card.textContent).not.toContain("Chair drill");
    expect(card.textContent).not.toContain("Hip hinge");
    const rect = slot(card, "observation-outline")!.querySelector("rect")!;
    expect(rect.getAttribute("stroke-dasharray")).toBe("5 4");
    expect(rect.getAttribute("stroke-width")).toBe("1.2");
    expect(rect.getAttribute("rx")).toBe("13.4");
  });

  it("blank observation text → no card", () => {
    const r = clone("noFaultWithObservation");
    r.observation = { ...r.observation!, text: "  " };
    const { container } = renderView(r);
    expect(slot(container, "observation-card")).toBeNull();
    expect(slot(container, "no-fault-line")!.textContent).toBe(LINE_NO_OBSERVATION);
  });
});

describe("no verified fault", () => {
  it("with observation: title, coach line, Checked line, then the observation card, then the explanation row", () => {
    const r = clone("noFaultWithObservation");
    r.explanation = { source: "mock", text: "No verified fault found in this swing." };
    const { container } = renderView(r);
    const message = slot(container, "no-fault")!;
    expect(message.closest("[data-slot='coach-message']")).not.toBeNull();
    expect(slot(message, "no-fault-title")!.textContent).toBe("No verified fault found");
    expect(slot(message, "no-fault-title")!.className).toContain("type-fault-name");
    expect(slot(message, "no-fault-line")!.textContent).toBe(LINE_WITH_OBSERVATION);
    const checked = slot(message, "checked-line")!;
    expect(checked.textContent).toBe("Checked: early extension · loss of posture · over the top");
    expect(checked.className).toContain("type-meta");
    expect(checked.className).toContain("text-ink-2");
    const card = slot(container, "observation-card")!;
    expect(follows(checked, card)).toBe(true);
    expect(slot(card, "observation-label")!.textContent).toBe(OBSERVATION_LABEL);
    expect(slot(card, "observation-text")!.textContent).toBe("Your posture angle changed by 6°.");
    expect(slot(card, "confidence-band")!.textContent).toBe("confidence: low");
    expect(slot(card, "observation-no-drill")!.textContent).toBe(NO_DRILL);
    expect(follows(card, slot(container, "explanation-row")!)).toBe(true);
    for (const name of ["verdict", "verdict-card", "chain-card", "exercise-card", "also-checked"]) {
      expect(slot(container, name), name).toBeNull();
    }
  });

  it("without observation: the no-observation line, no observation card, no suggested prompt or ask button", () => {
    const { container } = renderView(RESULT_FIXTURES.noFaultNoObservation);
    expect(slot(container, "no-fault-line")!.textContent).toBe(LINE_NO_OBSERVATION);
    expect(slot(container, "observation-card")).toBeNull();
    expect(slot(container, "also-checked")).toBeNull();
    expect(container.textContent).not.toContain("What did you check in my swing?");
    expect(container.textContent).not.toContain("Ask the coach about this");
  });

  it("possible only: possible tagged in the Checked line, no Also checked", () => {
    const { container } = renderView(RESULT_FIXTURES.possibleFault);
    expect(slot(container, "no-fault-title")!.textContent).toBe("No verified fault found");
    expect(slot(container, "checked-line")!.textContent).toBe(
      "Checked: early extension (possible) · loss of posture · over the top",
    );
    expect(slot(container, "also-checked")).toBeNull();
  });

  it("no faults at all: no Checked line", () => {
    const r = clone("noFaultNoObservation");
    r.faults = [];
    const { container } = renderView(r);
    expect(slot(container, "no-fault-title")).not.toBeNull();
    expect(slot(container, "checked-line")).toBeNull();
  });
});

describe("edge cases", () => {
  it("all verified → no Also checked section", () => {
    const r = clone("twoVerifiedFaults");
    r.faults[2] = { ...r.faults[0], key: "over_the_top", label: "Over the top", deciding_measurement: "hand_path_over_top" };
    const { container } = renderView(r);
    expect(slot(container, "also-checked")).toBeNull();
  });

  it("one other fault: '1 other fault in my rule table'", () => {
    const { container } = renderView(RESULT_FIXTURES.twoVerifiedFaults);
    expect(slot(container, "also-checked-count")!.textContent).toBe("1 other fault in my rule table");
    expect(rows(container)).toHaveLength(1);
  });

  it("missing measurement and evidence item: name + chip, band from the fault, no pin, line per rule", () => {
    const r = clone("verifiedWithPossibleAndObservation");
    r.measurements = r.measurements.filter((m) => m.key !== "posture_angle_change" && m.key !== "hand_path_over_top");
    r.evidence = r.evidence.filter((e) => !(e.kind === "measurement" && e.measurement_key !== "hip_toward_ball"));
    const { container } = renderView(r);
    const [lop, otp] = rows(container);
    expect(lop.querySelector(".type-label-strong")!.textContent).toBe("Loss of posture");
    expect(slot(lop, "status-chip")!.textContent).toBe("possible");
    expect(slot(lop, "confidence-band")!.textContent).toBe("confidence: medium");
    expect(slot(lop, "cite-pin")).toBeNull();
    expect(lop.querySelector("[data-slot='evidence-pin']")).toBeNull();
    expect(slot(lop, "also-checked-line")!.textContent).toBe("No drill.");
    expect(slot(otp, "status-chip")!.textContent).toBe("not found");
    expect(slot(otp, "confidence-band")).toBeNull();
    expect(slot(otp, "also-checked-line")).toBeNull();
  });
});

describe("over every fixture", () => {
  it.each(NAMES)("%s: every row and the observation carry a band; the observation's is low; no chat prompts", (name) => {
    const { container } = renderView(RESULT_FIXTURES[name]);
    const result = RESULT_FIXTURES[name].result!;
    expect(rows(container)).toHaveLength(
      result.faults.some((f) => f.outcome === "verified") ? result.faults.filter((f) => f.outcome !== "verified").length : 0,
    );
    for (const row of rows(container)) expect(slot(row, "confidence-band"), row.getAttribute("data-fault")!).not.toBeNull();
    const cards = all(container, "[data-slot='observation-card']");
    expect(cards.length).toBeLessThanOrEqual(1);
    expect(cards.length).toBe(result.observation?.text?.trim() ? 1 : 0);
    for (const card of cards) expect(slot(card, "confidence-band")!.getAttribute("data-level")).toBe("low");
    expect(container.textContent).not.toContain("What did you check in my swing?");
    expect(container.textContent).not.toContain("Ask the coach about this");
  });
});
