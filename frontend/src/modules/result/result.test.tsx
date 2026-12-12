// Story 4.7: the verdict, the feel cue and the full explanation (ResultView), rendered from the typed
// result fixtures with a registered cite model so pins and citations are buttons.
import fs from "node:fs";
import path from "node:path";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, render, screen, within } from "@testing-library/react";
import { useMemo } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { AnalysisResult, AnalysisView } from "@/shared/api";
import { type EvidenceModel, EvidenceProvider, pinNumber, useRegisterEvidence } from "@/shared/evidence";
import { RESULT_FIXTURES } from "@/test/fixtures/results";

import { ResultView } from ".";

const GUIDE_STEPS = ["view", "position", "distance", "frame-rate", "framing", "one-swing-light"];
let configOk = true;

beforeEach(() => {
  configOk = true;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      if (url !== "/api/config") throw new Error(`unexpected ${url}`);
      if (!configOk) return new Response(JSON.stringify({ error: { code: "internal_error", message: "x" } }), { status: 500 });
      return new Response(JSON.stringify({ mock_mode: true, guide_steps: GUIDE_STEPS }), {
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

/** Every evidence item with a valid ID as a cite target, named "Evidence n, label". */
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
  const result = "result" in view && "status" in view ? view.result! : (view as AnalysisResult);
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const ui = (r: AnalysisResult) => (
    <QueryClientProvider client={client}>
      <EvidenceProvider>
        <Register result={r} />
        <ResultView result={r} time="18:03" />
      </EvidenceProvider>
    </QueryClientProvider>
  );
  const rendered = render(ui(result));
  return { ...rendered, remount: () => { rendered.unmount(); return render(ui(result)); } };
}

const clone = (name: keyof typeof RESULT_FIXTURES) => structuredClone(RESULT_FIXTURES[name].result!);
const sections = (root: ParentNode = document) => Array.from(root.querySelectorAll<HTMLElement>("[data-slot='verdict']"));

describe("ResultView: one verified fault (high)", () => {
  it("lead with band phrase, split verdict card, feel cue with its impact frame, collapsed explanation", async () => {
    const { container } = renderView(RESULT_FIXTURES.earlyExtension);
    const [section] = sections(container);
    expect(sections(container)).toHaveLength(1);
    expect(section.getAttribute("data-fault")).toBe("early_extension");

    // 1. the coach lead
    const lead = section.querySelector("[data-slot='coach-message'] [data-slot='verdict-lead']")!;
    expect(lead.textContent).toBe(
      "Your hips are moving toward the ball through impact. That's early extension, and I'm sure of it.",
    );
    expect(section.querySelector("[data-slot='film-better']")).toBeNull();

    // 2. the verdict card
    const card = section.querySelector<HTMLElement>("[data-slot='verdict-card']")!;
    expect(card.className).toMatch(/\bbg-card\b/);
    expect(card.className).toMatch(/\bborder-hairline\b/);
    expect(card.className).toMatch(/\brounded-md\b/);
    expect(card.className).toContain("md:flex-row");
    const left = card.querySelector<HTMLElement>("[data-slot='verdict-card-fault']")!;
    expect(within(left).getByText("Verified fault")).toBeTruthy();
    expect(within(left).getByText("Early extension").className).toContain("type-fault-name");
    expect(left.querySelector("[data-slot='confidence-band']")!.textContent).toBe("confidence: high");
    const right = card.querySelector<HTMLElement>("[data-slot='verdict-card-value']")!;
    expect(right.className).toContain("md:border-l");
    expect(right.className).toContain("border-t");
    const pin = right.querySelector<HTMLElement>("[data-slot='cite-pin']")!;
    expect(pin.textContent).toBe("3");
    expect(within(right).getByText("Hip movement toward the ball")).toBeTruthy();
    const value = right.querySelector<HTMLElement>("[data-slot='cited-value']")!;
    expect(value.tagName).toBe("BUTTON");
    expect(value.getAttribute("data-entry")).toBe("E3");
    const shown = value.querySelector<HTMLElement>("[data-slot='verdict-value']")!;
    expect(shown.textContent).toBe("7%");
    expect(shown.className).toContain("type-measure-card");
    expect(shown.className).toContain("text-evidence-teal");
    expect(value.querySelector("[data-slot='verdict-unit']")!.textContent).toBe("of body height");
    const rule = value.querySelector<HTMLElement>("[data-slot='verdict-rule']")!;
    expect(rule.textContent).toBe("rule: 9%");
    expect(rule.className).toContain("font-mono");
    // Only inline elements inside the value button (no thumbnails on desktop).
    expect(container.querySelectorAll("button div, button p")).toHaveLength(0);
    expect(card.querySelector("[data-slot='verdict-thumbnails']")).toBeNull();
    expect(Array.from(value.children).every((c) => c.tagName === "SPAN")).toBe(true);

    // 3. the feel cue
    const cue = section.querySelector<HTMLElement>("[data-slot='feel-cue']")!;
    expect(within(cue).getByText("It may feel like you stay down, but at impact your hips have moved toward the ball.").className).toBe("");
    expect(cue.querySelector("blockquote")!.className).toContain("md:type-feel-cue");
    expect(cue.querySelector("blockquote")!.className).toContain("type-feel-cue-mobile");
    const mark = cue.querySelector<HTMLElement>("[aria-hidden='true']")!;
    expect(mark.className).toContain("text-clay");
    expect(mark.className).toContain("md:type-quote-mark");
    const meta = cue.querySelector<HTMLElement>("[data-slot='feel-cue-meta']")!;
    expect(meta.textContent).toBe("Feel cue · check it in the impact frame [2]");
    expect(within(meta).getByRole("button").getAttribute("data-entry")).toBe("E2");

    // Order: lead, card, cue; then the explanation row after the section.
    const order = Array.from(section.querySelectorAll("[data-slot='verdict-lead'], [data-slot='verdict-card'], [data-slot='feel-cue']"));
    expect(order.map((el) => el.getAttribute("data-slot"))).toEqual(["verdict-lead", "verdict-card", "feel-cue"]);
    const row = container.querySelector<HTMLElement>("[data-slot='explanation']")!;
    expect(section.compareDocumentPosition(row) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.queryByText("No verified fault found")).toBeNull();
  });
});

describe("ResultView: feel cue without an impact frame", () => {
  it("the caption is just 'Feel cue', with no citation", () => {
    const r = clone("earlyExtension");
    r.evidence = r.evidence!.filter((e) => !(e.kind === "key_frame" && e.event === "impact"));
    renderView(r);
    const meta = document.querySelector<HTMLElement>("[data-slot='feel-cue-meta']")!;
    expect(meta.textContent).toBe("Feel cue");
    expect(meta.querySelector("button")).toBeNull();
  });
});

describe("ResultView: ordering", () => {
  it("two verified: high before medium, whatever the result order", () => {
    renderView(RESULT_FIXTURES.twoVerifiedOutOfOrder);
    expect(sections().map((s) => s.getAttribute("data-fault"))).toEqual(["early_extension", "over_the_top"]);
    expect(sections()[1].querySelector("[data-slot='verdict-lead']")!.textContent).toBe(
      "Your hands start the downswing out and over the backswing path. That's over the top, I'm fairly sure.",
    );
  });

  it("a tie keeps the result order", () => {
    renderView(RESULT_FIXTURES.twoVerifiedTie);
    expect(sections().map((s) => s.getAttribute("data-fault"))).toEqual(["loss_of_posture", "early_extension"]);
  });
});

describe("ResultView: low band", () => {
  it("the lead ends with the low phrase, then the hint's detail and its guide link", async () => {
    renderView(RESULT_FIXTURES.lowBand);
    const [section] = sections();
    expect(section.querySelector("[data-slot='verdict-lead']")!.textContent).toMatch(
      /, but I can't be sure from this clip\.$/,
    );
    const line = section.querySelector<HTMLElement>("[data-slot='film-better']")!;
    expect(line.closest("[data-slot='coach-message']")).not.toBeNull();
    expect(line.textContent).toContain("Parts of your body were hard to see, so I'm less sure.");
    const link = within(line).getByRole("link");
    expect(link.getAttribute("href")).toBe("/guide/framing");
    expect(link.className).toContain("text-clay");
    await vi.waitFor(() => expect(link.textContent).toBe("Filming guide · step 5 ›"));
  });

  it("without config the link reads 'Filming guide ›'; a hint without detail is the link only", async () => {
    configOk = false;
    const r = clone("lowBand");
    r.film_better = [{ code: "low_visibility", guide_step: "framing" }];
    renderView(r);
    const line = document.querySelector<HTMLElement>("[data-slot='film-better']")!;
    const fetchMock = vi.mocked(fetch);
    await vi.waitFor(() => expect(fetchMock.mock.calls.some(([url]) => url === "/api/config")).toBe(true));
    await act(async () => {});
    expect(line.textContent).toBe("Filming guide ›");
  });

  it("a low band without film_better has no extra line", () => {
    const r = clone("lowBand");
    r.film_better = [];
    renderView(r);
    expect(document.querySelector("[data-slot='film-better']")).toBeNull();
  });
});

describe("ResultView: no verified fault", () => {
  it.each(["possibleFault", "noFaultWithObservation", "noFaultNoObservation"] as const)(
    "%s: no section, card, lead or cue; 'No verified fault found'",
    (name) => {
      const { container } = renderView(RESULT_FIXTURES[name]);
      expect(sections(container)).toHaveLength(0);
      expect(container.querySelector("[data-slot='verdict-card']")).toBeNull();
      expect(container.querySelector("[data-slot='feel-cue']")).toBeNull();
      expect(container.querySelector("[data-slot='verdict-lead']")).toBeNull();
      expect(screen.getByText("No verified fault found").closest("[data-slot='coach-message']")).not.toBeNull();
      expect(container.textContent).not.toContain("Early extension");
    },
  );
});

describe("ResultView: old result", () => {
  it("label lead, no feel cue, full display value and the threshold's full display", () => {
    const r = clone("oldResult");
    r.film_better = [{ code: "low_visibility", guide_step: "framing" }];
    const { container } = renderView(r);
    const [section] = sections(container);
    expect(section.querySelector("[data-slot='verdict-lead']")!.textContent).toBe("Early extension, and I'm sure of it.");
    expect(section.querySelector("[data-slot='feel-cue']")).toBeNull();
    expect(section.querySelector("[data-slot='verdict-value']")!.textContent).toBe("7% of body height");
    expect(section.querySelector("[data-slot='verdict-unit']")).toBeNull();
    expect(section.querySelector("[data-slot='verdict-rule']")!.textContent).toBe("rule: 9% of body height");
  });
});

describe("ResultView: the full explanation", () => {
  it("mock: collapsed row with the word count and 'Mock mode' beside it; opens the cited text", async () => {
    const { container } = renderView(RESULT_FIXTURES.earlyExtension);
    const row = container.querySelector<HTMLElement>("[data-slot='explanation']")!;
    const button = within(row).getByRole("button", { name: /Read my full explanation/ });
    expect(button.getAttribute("aria-expanded")).toBe("false");
    // 36 words in the fixture text (9 + 6 + 7 + 14 by sentence; citations excluded).
    expect(button.textContent).toBe("Read my full explanation · 36 words");
    expect(within(button).getByText("Read my full explanation").className).toContain("type-row-title");
    expect(button.className).toContain("min-h-11");
    expect(button.className).not.toMatch(/\bbg-|\bborder\b/);
    const mock = row.querySelector<HTMLElement>("[data-slot='explanation-mock']")!;
    expect(mock.tagName).toBe("P");
    expect(mock.textContent).toBe("Mock mode");
    expect(mock.className).toContain("type-meta");
    expect(button.contains(mock)).toBe(false);
    expect(row.querySelector("[data-slot='explanation-text']")).toBeNull();

    await act(async () => button.click());
    expect(button.getAttribute("aria-expanded")).toBe("true");
    const text = row.querySelector<HTMLElement>("[data-slot='explanation-text']")!;
    expect(text.tagName).toBe("P");
    expect(within(text).getByRole("button", { name: "Evidence 3, Hip movement toward the ball" }).textContent).toBe("[3]");
  });

  it("the open state is never persisted: a remount shows it collapsed", async () => {
    const { container, remount } = renderView(RESULT_FIXTURES.earlyExtension);
    await act(async () => within(container).getByRole("button", { name: /Read my full explanation/ }).click());
    expect(container.querySelector("[data-slot='explanation-text']")).not.toBeNull();
    const again = remount();
    expect(within(again.container).getByRole("button", { name: /Read my full explanation/ }).getAttribute("aria-expanded")).toBe(
      "false",
    );
  });

  it("template: the row without a label; no explanation: no row; never an error", () => {
    const { container, unmount } = renderView(RESULT_FIXTURES.oldResult);
    expect(container.querySelector("[data-slot='explanation']")!.getAttribute("data-source")).toBe("template");
    expect(container.querySelector("[data-slot='explanation-mock']")).toBeNull();
    unmount();
    const none = renderView(RESULT_FIXTURES.twoVerifiedFaults);
    expect(none.container.querySelector("[data-slot='explanation']")).toBeNull();
    expect(none.container.textContent).not.toMatch(/error|couldn't/i);
  });
});

describe("result slice source", () => {
  it("holds no fault-keyed constants (names, leads and cues come from the result)", () => {
    const dir = __dirname;
    const files = fs.readdirSync(dir).filter((f) => /\.tsx?$/.test(f) && !/\.test\.tsx?$/.test(f));
    expect(files.length).toBeGreaterThan(3);
    for (const file of files) {
      const source = fs.readFileSync(path.join(dir, file), "utf8");
      expect(source, file).not.toMatch(/early_extension|loss_of_posture|over_the_top|\bsway\b/i);
      expect(source, file).not.toMatch(/early extension|loss of posture|over the top|stay down/i);
    }
  });
});
