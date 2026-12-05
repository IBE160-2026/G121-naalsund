// Story 4.8: the Why (fault chain) and Practise (exercise card) sections of ResultView, rendered from
// the typed result fixtures with a registered cite model so pins are buttons.
import fs from "node:fs";
import path from "node:path";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, render } from "@testing-library/react";
import { useMemo } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { parse } from "yaml";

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

const clone = (name: keyof typeof RESULT_FIXTURES) => structuredClone(RESULT_FIXTURES[name].result!);
const all = (root: ParentNode, selector: string) => Array.from(root.querySelectorAll<HTMLElement>(selector));
const slot = (root: ParentNode, name: string) => root.querySelector<HTMLElement>(`[data-slot='${name}']`);
const follows = (a: Node, b: Node) => Boolean(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);

describe("one verified fault", () => {
  it("Why: intro, three links in role order with value, pins and band; dashed only on the cause; legend under the card", () => {
    const { container } = renderView(RESULT_FIXTURES.earlyExtension);
    const why = slot(container, "why")!;
    expect(why.tagName).toBe("SECTION");
    expect(why.getAttribute("data-fault")).toBe("early_extension");
    expect(slot(why, "coach-message")!.textContent).toContain("Here's how it connects, from cause to what you see.");

    const card = slot(why, "chain-card")!;
    expect(card.className).toMatch(/\bbg-card\b/);
    expect(card.className).toMatch(/\bborder-hairline\b/);
    expect(card.className).toMatch(/\brounded-md\b/);
    expect(card.className).toContain("md:flex-row");

    const links = all(card, "[data-slot='chain-link']");
    expect(links.map((l) => l.getAttribute("data-role"))).toEqual(["cause", "mechanism", "fault"]);
    expect(links.map((l) => l.querySelector(".type-label-sm")!.textContent)).toEqual([
      "Likely cause",
      "Mechanism",
      "Fault · verified",
    ]);
    expect(links.map((l) => l.querySelector(".type-card-title")!.textContent)).toEqual([
      "Early extension cause",
      "Early extension mechanism",
      "Early extension fault",
    ]);
    expect(links[0].className).toContain("chain-link-inferred");
    expect(links[0].className).toContain("bg-paper");
    expect(links[1].className).toContain("chain-link-measured");
    expect(links[1].className).toContain("bg-card");
    expect(links[2].className).toContain("chain-link-verified");
    expect(links[2].className).toContain("bg-paper-2");
    for (const link of links) {
      expect(link.className).toContain("rounded-frame");
      const value = slot(link, "chain-value")!;
      const shown = value.querySelector<HTMLElement>(".type-measure-inline")!;
      expect(shown.textContent).toBe("7%");
      expect(shown.className).toContain("text-evidence-teal");
      const pins = all(value, "[data-slot='cite-pin']");
      expect(pins.map((p) => p.textContent)).toEqual(["1", "2", "3"]);
      expect(pins.map((p) => p.getAttribute("data-entry"))).toEqual(["E1", "E2", "E3"]);
      expect(slot(link, "confidence-band")!.textContent).toBe("confidence: high");
    }
    // The dashed 5 4 outline only on the cause link.
    const outlines = all(card, "[data-slot='chain-link-outline']");
    expect(outlines).toHaveLength(1);
    expect(links[0].contains(outlines[0])).toBe(true);
    const rect = outlines[0].querySelector("rect")!;
    expect(rect.getAttribute("stroke-dasharray")).toBe("5 4");
    expect(rect.getAttribute("stroke-width")).toBe("1.2");

    // Two 18px decorative arrows between the links, rotated down below md.
    const arrows = all(card, "[data-slot='chain-arrow']");
    expect(arrows).toHaveLength(2);
    for (const arrow of arrows) {
      expect(arrow.getAttribute("aria-hidden")).toBe("true");
      expect(arrow.getAttribute("width")).toBe("18");
      expect(arrow.getAttribute("class")).toContain("md:rotate-0");
    }
    expect(follows(links[0], arrows[0]) && follows(arrows[0], links[1]) && follows(arrows[1], links[2])).toBe(true);

    // The legend directly after the chain card.
    const legend = slot(why, "chain-legend")!;
    expect(card.nextElementSibling).toBe(legend);
    expect(legend.textContent).toBe("Dashed = inferred from a pointer, not measured directly.");
    expect(legend.className).toContain("type-meta");
    expect(legend.className).toContain("text-ink-2");
    const swatch = legend.querySelector("svg")!;
    expect(swatch.getAttribute("aria-hidden")).toBe("true");
    expect(swatch.querySelector("[stroke-dasharray='5 4']")).not.toBeNull();
  });

  it("Practise: intro, drill and mobility halves split by a hairline, the result's medical notice", () => {
    const { container } = renderView(RESULT_FIXTURES.earlyExtension);
    const practise = slot(container, "practise")!;
    expect(practise.getAttribute("data-fault")).toBe("early_extension");
    expect(slot(practise, "coach-message")!.textContent).toContain(
      "One drill and one mobility exercise. Nothing else this bucket.",
    );
    const card = slot(practise, "exercise-card")!;
    expect(card.className).toMatch(/\bbg-card\b/);
    expect(card.className).toMatch(/\bborder-hairline\b/);
    expect(card.className).toMatch(/\brounded-md\b/);
    expect(card.className).toContain("md:flex-row");

    const drill = slot(card, "exercise-drill")!;
    expect(drill.querySelector(".type-label-sm")!.textContent).toBe("Drill · for early extension");
    const drillName = drill.querySelector<HTMLElement>(".type-exercise-name")!;
    expect(drillName.textContent).toBe("Chair drill");
    expect(drillName.className).toContain("text-clay");
    expect(drill.querySelector(".type-dose")!.textContent).toBe("10 reps");
    expect(all(drill, "li").map((li) => li.textContent)).toEqual(["Set a chair behind you.", "Keep contact."]);
    expect(drill.querySelector("ul")!.className).toContain("text-ink-2");
    expect(slot(drill, "medical-notice")).toBeNull();

    const mobility = slot(card, "exercise-mobility")!;
    expect(mobility.className).toContain("border-t");
    expect(mobility.className).toContain("md:border-l");
    expect(mobility.querySelector(".type-label-sm")!.textContent).toBe("Mobility · for the likely cause");
    expect(mobility.querySelector(".type-exercise-name")!.textContent).toBe("Hip hinge");
    expect(mobility.querySelector(".type-dose")!.textContent).toBe("2 × 8");
    expect(all(mobility, "li").map((li) => li.textContent)).toEqual(["Hinge.", "Return."]);
    const notice = slot(mobility, "medical-notice")!;
    expect(notice.getAttribute("role")).toBe("note");
    expect(notice.textContent).toBe("Not medical advice.");
    expect(notice.className).toContain("bg-paper-2");
    expect(notice.className).toContain("rounded-frame");
    expect(notice.className).toContain("type-meta");
    expect(notice.querySelector("button")).toBeNull();
  });

  it("order: verdict, explanation row, why, practise", () => {
    const { container } = renderView(RESULT_FIXTURES.earlyExtension);
    const order = all(
      container,
      "[data-slot='verdict'], [data-slot='explanation'], [data-slot='why'], [data-slot='practise']",
    ).map((el) => el.getAttribute("data-slot"));
    expect(order).toEqual(["verdict", "explanation", "why", "practise"]);
  });

  it("activating a chain pin lights that item", async () => {
    const { container } = renderView(RESULT_FIXTURES.earlyExtension);
    const pin = container.querySelector<HTMLElement>("[data-slot='chain-link'][data-role='cause'] [data-slot='cite-pin'][data-entry='E2']")!;
    expect(pin.tagName).toBe("BUTTON");
    expect(pin.getAttribute("aria-label")).toBe("Evidence 2, Impact frame");
    await act(async () => pin.click());
    expect(pin.getAttribute("data-lit")).toBe("true");
  });
});

describe("two verified faults", () => {
  it("why/practise per fault in band order, intro without 'Nothing else this bucket.'", () => {
    const { container } = renderView(RESULT_FIXTURES.twoVerifiedOutOfOrder);
    const order = all(container, "[data-slot='why'], [data-slot='practise']").map(
      (el) => `${el.getAttribute("data-slot")}:${el.getAttribute("data-fault")}`,
    );
    expect(order).toEqual(["why:early_extension", "practise:early_extension", "why:over_the_top", "practise:over_the_top"]);
    for (const practise of all(container, "[data-slot='practise']")) {
      expect(slot(practise, "coach-message-body")!.textContent).toBe("One drill and one mobility exercise.");
    }
    const otp = container.querySelector<HTMLElement>("[data-slot='practise'][data-fault='over_the_top']")!;
    expect(slot(otp, "exercise-drill")!.querySelector(".type-label-sm")!.textContent).toBe("Drill · for over the top");
    const otpWhy = container.querySelector<HTMLElement>("[data-slot='why'][data-fault='over_the_top']")!;
    expect(slot(otpWhy, "chain-value")!.querySelector(".type-measure-inline")!.textContent).toBe("1%");
    expect(slot(otpWhy, "confidence-band")!.textContent).toBe("confidence: medium");
  });
});

describe("no verified fault", () => {
  it.each(["possibleFault", "noFaultWithObservation", "noFaultNoObservation"] as const)(
    "%s: no why, practise, legend or medical notice",
    (name) => {
      const { container } = renderView(RESULT_FIXTURES[name]);
      for (const name of ["why", "practise", "chain-card", "chain-legend", "exercise-card", "medical-notice"]) {
        expect(slot(container, name), name).toBeNull();
      }
    },
  );
});

describe("missing parts", () => {
  it("mobility without notice: no mobility half, the drill half alone", () => {
    const { container } = renderView(RESULT_FIXTURES.mobilityNoNotice);
    const card = slot(container, "exercise-card")!;
    expect(slot(card, "exercise-drill")).not.toBeNull();
    expect(slot(card, "exercise-mobility")).toBeNull();
    expect(slot(card, "medical-notice")).toBeNull();
    expect(slot(card, "exercise-drill")!.className).not.toContain("border-t");
  });

  it("an empty notice also hides the mobility half", () => {
    const r = clone("earlyExtension");
    r.faults[0].mobility!.notice = "  ";
    const { container } = renderView(r);
    expect(slot(container, "exercise-mobility")).toBeNull();
  });

  it("chain: [] → no Why section; drill: null → no drill half, mobility undivided", () => {
    const r = clone("earlyExtension");
    r.faults[0].chain = [];
    r.faults[0].drill = null;
    const { container } = renderView(r);
    expect(slot(container, "why")).toBeNull();
    expect(slot(container, "chain-legend")).toBeNull();
    expect(slot(container, "exercise-drill")).toBeNull();
    const mobility = slot(container, "exercise-mobility")!;
    expect(mobility.className).not.toContain("border-t");
  });

  it("no drill and no mobility → no Practise section", () => {
    const r = clone("earlyExtension");
    r.faults[0].drill = null;
    r.faults[0].mobility = null;
    const { container } = renderView(r);
    expect(slot(container, "practise")).toBeNull();
    expect(slot(container, "why")).not.toBeNull();
  });

  it("links with an unknown role are skipped; links are put in role order", () => {
    const r = clone("earlyExtension");
    const [cause, mechanism, fault] = r.faults[0].chain;
    r.faults[0].chain = [fault, { ...mechanism, role: "other" as never }, cause];
    const { container } = renderView(r);
    expect(all(container, "[data-slot='chain-link']").map((l) => l.getAttribute("data-role"))).toEqual(["cause", "fault"]);
    expect(all(container, "[data-slot='chain-arrow']")).toHaveLength(1);
  });

  it("a likely link is labelled 'Likely cause'", () => {
    const r = clone("earlyExtension");
    r.faults[0].chain[1].likely = true;
    const { container } = renderView(r);
    const mech = container.querySelector<HTMLElement>("[data-slot='chain-link'][data-role='mechanism']")!;
    expect(mech.querySelector(".type-label-sm")!.textContent).toBe("Likely cause");
    // Inferred, so dashed: the outline and the inferred class, no solid measured border.
    expect(mech.querySelector("[data-slot='chain-link-outline'] rect")!.getAttribute("stroke-dasharray")).toBe("5 4");
    expect(mech.className).toContain("chain-link-inferred");
    expect(mech.className).toContain("bg-paper");
    expect(mech.className).not.toContain("chain-link-measured");
    expect(mech.className).not.toMatch(/\bborder-/);
  });

  it("no inferred link shown (only mechanism and fault, likely false) → no legend", () => {
    const r = clone("earlyExtension");
    r.faults[0].chain = r.faults[0].chain.filter((l) => l.role !== "cause").map((l) => ({ ...l, likely: false }));
    const { container } = renderView(r);
    expect(all(container, "[data-slot='chain-link']")).toHaveLength(2);
    expect(slot(container, "chain-link-outline")).toBeNull();
    expect(slot(container, "chain-legend")).toBeNull();
  });

  it("no deciding measurement: no value text, pins still shown, the fault's band", () => {
    const r = clone("earlyExtension");
    r.measurements = r.measurements.filter((m) => m.key !== "hip_toward_ball");
    const { container } = renderView(r);
    const link = container.querySelector<HTMLElement>("[data-slot='chain-link'][data-role='cause']")!;
    expect(link.querySelector(".type-measure-inline")).toBeNull();
    expect(all(link, "[data-slot='cite-pin']")).toHaveLength(3);
    expect(slot(link, "confidence-band")!.textContent).toBe("confidence: high");
  });

  it("old result: the link value is the full display", () => {
    const { container } = renderView(RESULT_FIXTURES.oldResult);
    for (const link of all(container, "[data-slot='chain-link']")) {
      expect(link.querySelector(".type-measure-inline")!.textContent).toBe("7% of body height");
    }
  });
});

describe("medical notice over every fixture", () => {
  it.each(Object.keys(RESULT_FIXTURES) as (keyof typeof RESULT_FIXTURES)[])(
    "%s: every mobility half carries the result's notice; none renders without it",
    (name) => {
      const result = RESULT_FIXTURES[name].result!;
      const { container } = renderView(result);
      const halves = all(container, "[data-slot='exercise-mobility']");
      const withNotice = result.faults.filter((f) => f.outcome === "verified" && f.mobility?.notice?.trim());
      expect(halves).toHaveLength(withNotice.length);
      for (const half of halves) {
        const fault = result.faults.find((f) => f.key === half.closest("[data-slot='practise']")!.getAttribute("data-fault"))!;
        const notice = slot(half, "medical-notice");
        expect(notice).not.toBeNull();
        expect(notice!.getAttribute("role")).toBe("note");
        expect(notice!.textContent).toBe(fault.mobility!.notice);
      }
      expect(all(container, "[data-slot='medical-notice']")).toHaveLength(halves.length);
    },
  );
});

describe("result slice source", () => {
  it("holds no medical notice text (it comes only from the result)", () => {
    const rules = parse(fs.readFileSync(path.resolve(__dirname, "../../../../config/rules.yaml"), "utf8"));
    const notice: string = rules.coach.medical_notice;
    expect(notice.length).toBeGreaterThan(10);
    const files = fs.readdirSync(__dirname).filter((f) => /\.tsx?$/.test(f) && !/\.test\.tsx?$/.test(f));
    expect(files).toContain("ExerciseCard.tsx");
    for (const file of files) {
      const source = fs.readFileSync(path.join(__dirname, file), "utf8");
      expect(source, file).not.toContain(notice);
      expect(source, file).not.toMatch(/not medical advice|physiotherapist/i);
    }
  });
});
