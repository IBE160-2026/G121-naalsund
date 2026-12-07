// Story 4.11: the result on the phone (<768px) and the unchanged desktop result, with matchMedia
// stubbed to a viewport width: section order, the "Next: what to practise" row, the phone verdict
// card (40px value, key-frame thumbnails), mobile type, touch targets and tab order.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, render } from "@testing-library/react";
import { type ReactNode, useMemo } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { AnalysisResult, FaultItem } from "@/shared/api";
import {
  type EvidenceEntry,
  type EvidenceModel,
  EvidenceProvider,
  pinNumber,
  useEvidence,
  useRegisterEvidence,
} from "@/shared/evidence";
import { RESULT_FIXTURES } from "@/test/fixtures/results";

import { JumpChips, ResultView } from ".";

let width = 390;
let reduced = false;
let chatEnabled = false;
const listeners = new Set<() => void>();

/** Resize the stubbed viewport and tell every media query listener. */
function resize(w: number) {
  width = w;
  act(() => listeners.forEach((fn) => fn()));
}

beforeEach(() => {
  width = 390;
  reduced = false;
  chatEnabled = false;
  listeners.clear();
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      if (url !== "/api/config") throw new Error(`unexpected ${url}`);
      return new Response(JSON.stringify({ mock_mode: true, chat_enabled: chatEnabled, guide_steps: [] }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }),
  );
  vi.stubGlobal(
    "matchMedia",
    vi.fn((query: string) => {
      const min = Number(/min-width:\s*(\d+)px/.exec(query)?.[1] ?? 0);
      const motion = query.includes("prefers-reduced-motion");
      return {
        get matches() {
          return motion ? reduced : width >= min;
        },
        media: query,
        addEventListener: (_: string, fn: () => void) => listeners.add(fn),
        removeEventListener: (_: string, fn: () => void) => listeners.delete(fn),
      };
    }),
  );
  // jsdom has no scrollIntoView; the tests spy on this stand-in.
  if (typeof Element.prototype.scrollIntoView !== "function") Element.prototype.scrollIntoView = () => {};
  vi.stubGlobal("requestAnimationFrame", (cb: FrameRequestCallback) => setTimeout(() => cb(0), 0) as unknown as number);
  vi.stubGlobal("cancelAnimationFrame", (id: number) => clearTimeout(id));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

type Name = keyof typeof RESULT_FIXTURES;
const clone = (name: Name): AnalysisResult => structuredClone(RESULT_FIXTURES[name].result!);

/** A finished result's model as the upload slice builds it: every numbered item a pin, key frames drawn. */
function modelOf(result: AnalysisResult): EvidenceModel {
  const entries: EvidenceEntry[] = [];
  const targets: Record<string, { n: number; name: string }> = {};
  for (const e of result.evidence ?? []) {
    const n = pinNumber(e.id);
    if (n === null) continue;
    targets[e.id] = { n, name: `Evidence ${n}, ${e.label}` };
    const frame =
      e.kind === "key_frame"
        ? { src: `/api/frames/${e.event}.jpg`, width: 1080, height: 1920, overlay: [], name: e.label, time: "1.00 s", alt: e.label }
        : undefined;
    entries.push({ kind: "pin", key: e.id, layout: e.kind === "key_frame" ? "frame" : "measurement", n, label: e.label, ...(frame ? { frame } : {}) });
  }
  return { subtitle: "", entries, targets };
}

function Register({ result }: { result: AnalysisResult }) {
  const model = useMemo(() => modelOf(result), [result]);
  useRegisterEvidence(model);
  return null;
}

function OverlayProbe() {
  const { overlay, frameKey } = useEvidence();
  return <p data-testid="overlay">{`${overlay ?? ""}|${frameKey ?? ""}`}</p>;
}

function renderResult(
  result: AnalysisResult,
  { model = true, chat }: { model?: boolean; chat?: ReactNode } = {},
) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <EvidenceProvider>
        {model ? <Register result={result} /> : null}
        <OverlayProbe />
        <JumpChips result={result} />
        <ResultView result={result} time="18:03" chat={chat} />
      </EvidenceProvider>
    </QueryClientProvider>,
  );
}

const view = (root: HTMLElement) => root.querySelector<HTMLElement>("[data-slot='result-view']")!;
/** The result's blocks in DOM order, by `data-slot` (with the fault key on per-fault sections). */
const order = (root: HTMLElement) =>
  Array.from(view(root).children).map((el) => {
    const slot = el.getAttribute("data-slot")!;
    const fault = el.getAttribute("data-fault");
    return fault ? `${slot}:${fault}` : slot;
  });
const chipLabels = (root: HTMLElement) =>
  Array.from(root.querySelectorAll<HTMLButtonElement>("[data-slot='jump-chips'] button")).map((c) => c.textContent);
const nextRow = (root: HTMLElement) => root.querySelector<HTMLButtonElement>("[data-slot='practise-next']");
const thumbnails = (root: ParentNode) =>
  Array.from(root.querySelectorAll<HTMLElement>("[data-slot='verdict-thumbnails'] [data-slot='evidence-entry']"));
const classes = (el: Element) => el.getAttribute("class")?.split(/\s+/) ?? [];

describe("phone order (<768px)", () => {
  it("one fault: verdict, Next row, explanation, practise, also checked, why; chips Verdict · Practise · Also checked · Why", () => {
    const { container } = renderResult(clone("earlyExtension"));
    expect(view(container).getAttribute("data-layout")).toBe("phone");
    expect(order(container)).toEqual([
      "verdict:early_extension",
      "practise-next",
      "explanation",
      "practise:early_extension",
      "also-checked",
      "why:early_extension",
    ]);
    expect(chipLabels(container)).toEqual(["Verdict", "Practise", "Also checked", "Why"]);
  });

  it("with an observation: it comes after the chain", () => {
    const { container } = renderResult(clone("verifiedWithPossibleAndObservation"));
    // This fixture has no explanation text, so no explanation row.
    expect(order(container)).toEqual([
      "verdict:early_extension",
      "practise-next",
      "practise:early_extension",
      "also-checked",
      "why:early_extension",
      "observation-card",
    ]);
  });

  it("two faults: both verdicts, one Next row counting both, both practise, also checked, both why", () => {
    const { container } = renderResult(clone("twoVerifiedFaults"));
    expect(order(container)).toEqual([
      "verdict:early_extension",
      "verdict:loss_of_posture",
      "practise-next",
      "practise:early_extension",
      "practise:loss_of_posture",
      "also-checked",
      "why:early_extension",
      "why:loss_of_posture",
    ]);
    expect(nextRow(container)!.textContent).toBe("Next: what to practise 2 drills · 2 mobility");
    expect(chipLabels(container)).toEqual([
      "Verdict · Early extension",
      "Verdict · Loss of posture",
      "Practise · Early extension",
      "Practise · Loss of posture",
      "Also checked",
      "Why · Early extension",
      "Why · Loss of posture",
    ]);
  });

  it.each(["earlyExtension", "twoVerifiedFaults"] as const)("%s: the chat slot comes last, also across 768px", async (name) => {
    const { container } = renderResult(clone(name), { chat: <section data-slot="slot-chat" /> });
    const chat = container.querySelector("[data-slot='slot-chat']")!;
    const phoneView = container.querySelector("[data-slot='result-view'][data-layout='phone']")!;
    expect(phoneView.lastElementChild).toBe(chat);
    resize(1024);
    const desktopView = container.querySelector("[data-slot='result-view']")!;
    expect(desktopView.getAttribute("data-layout")).toBeNull();
    // Keyed in the list: the same node, still last.
    expect(desktopView.lastElementChild).toBe(chat);
  });

  it("without a chat node nothing chat-related renders, even with chat_enabled", async () => {
    chatEnabled = true;
    const { container } = renderResult(clone("earlyExtension"));
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 10));
    });
    expect(container.querySelector("textarea, [data-slot='disabled-composer']")).toBeNull();
    expect(container.textContent).not.toMatch(/Ask the coach/);
  });

  it("the first fault has no exercise, a later one does: the Next row leads to the later fault's Practise", async () => {
    const r = clone("twoVerifiedFaults");
    r.faults = r.faults.map((f): FaultItem => (f.key === "early_extension" ? { ...f, drill: null, mobility: null } : f));
    const { container } = renderResult(r);
    const row = nextRow(container)!;
    expect(row.getAttribute("data-target")).toBe("jump-practise-loss_of_posture");
    expect(row.lastElementChild!.textContent).toBe("1 drill · 1 mobility");
    await act(async () => row.click());
    expect(document.activeElement).toBe(document.getElementById("jump-practise-loss_of_posture"));
  });

  it("crossing 768px only reorders the sections: an opened explanation stays open", async () => {
    const { container } = renderResult(clone("earlyExtension"));
    const toggle = () =>
      container.querySelector<HTMLButtonElement>("[data-slot='explanation'] button[aria-expanded]")!;
    await act(async () => toggle().click());
    expect(toggle().getAttribute("aria-expanded")).toBe("true");
    const before = toggle();
    resize(1024);
    expect(view(container).getAttribute("data-layout")).toBeNull();
    expect(order(container)).toContain("why:early_extension");
    expect(order(container).indexOf("why:early_extension")).toBeLessThan(order(container).indexOf("practise:early_extension"));
    expect(toggle()).toBe(before);
    expect(toggle().getAttribute("aria-expanded")).toBe("true");
    resize(390);
    expect(view(container).getAttribute("data-layout")).toBe("phone");
    expect(toggle()).toBe(before);
    expect(toggle().getAttribute("aria-expanded")).toBe("true");
  });

  it("no exercise on any fault: no Next row and no Practise section", () => {
    const r = clone("earlyExtension");
    r.faults = r.faults.map((f): FaultItem => (f.outcome === "verified" ? { ...f, drill: null, mobility: null } : f));
    const { container } = renderResult(r);
    expect(nextRow(container)).toBeNull();
    expect(order(container)).toEqual(["verdict:early_extension", "explanation", "also-checked", "why:early_extension"]);
  });

  it.each(["noFaultNoObservation", "noFaultWithObservation", "possibleFault"] as const)(
    "%s: the same as desktop, no Next row, no thumbnails",
    (name) => {
      const phone = renderResult(clone(name));
      const phoneOrder = order(phone.container);
      expect(nextRow(phone.container)).toBeNull();
      expect(thumbnails(phone.container)).toHaveLength(0);
      expect(view(phone.container).getAttribute("data-layout")).toBeNull();
      phone.unmount();
      width = 1344;
      const desktop = renderResult(clone(name));
      expect(order(desktop.container)).toEqual(phoneOrder);
    },
  );
});

describe("desktop (≥768px) is unchanged", () => {
  it.each([768, 1024, 1344])("%ipx: Story 4.10 order and chips, no Next row, no thumbnails", (w) => {
    width = w;
    const { container } = renderResult(clone("twoVerifiedFaults"));
    expect(view(container).getAttribute("data-layout")).toBeNull();
    expect(order(container)).toEqual([
      "verdict:early_extension",
      "verdict:loss_of_posture",
      "why:early_extension",
      "practise:early_extension",
      "why:loss_of_posture",
      "practise:loss_of_posture",
      "also-checked",
    ]);
    expect(chipLabels(container)).toEqual([
      "Verdict · Early extension",
      "Verdict · Loss of posture",
      "Why · Early extension",
      "Practise · Early extension",
      "Why · Loss of posture",
      "Practise · Loss of posture",
      "Also checked",
    ]);
    expect(nextRow(container)).toBeNull();
    expect(container.querySelector("[data-slot='verdict-thumbnails']")).toBeNull();
  });
});

describe("the Next: what to practise row", () => {
  it("a full-width card pill: label left, count right, 44px", () => {
    const { container } = renderResult(clone("earlyExtension"));
    const row = nextRow(container)!;
    expect(row.tagName).toBe("BUTTON");
    expect(row.getAttribute("type")).toBe("button");
    expect(classes(row)).toEqual(
      expect.arrayContaining(["bg-card", "border", "border-hairline", "rounded-full", "min-h-11", "w-full", "justify-between"]),
    );
    const [label, count] = Array.from(row.children);
    expect(label.textContent).toBe("Next: what to practise");
    expect(classes(label)).toEqual(expect.arrayContaining(["type-label-strong", "text-ink"]));
    expect(count.textContent).toBe("1 drill · 1 mobility");
    expect(classes(count)).toEqual(expect.arrayContaining(["type-meta", "text-ink-2"]));
    // Directly below the verdict (whose last block is the feel cue).
    const verdict = row.previousElementSibling!;
    expect(verdict.getAttribute("data-slot")).toBe("verdict");
    expect(verdict.lastElementChild!.getAttribute("data-slot")).toBe("feel-cue");
  });

  it("counts only shown exercises: a mobility exercise without its notice is not counted", () => {
    const { container } = renderResult(clone("mobilityNoNotice"));
    expect(nextRow(container)!.lastElementChild!.textContent).toBe("1 drill");
  });

  it("scrolls the first Practise section into view (smooth) and focuses its heading without scrolling", async () => {
    const { container } = renderResult(clone("twoVerifiedFaults"));
    const spy = vi.spyOn(Element.prototype, "scrollIntoView");
    const heading = document.getElementById("jump-practise-early_extension")!;
    const focus = vi.spyOn(heading, "focus");
    await act(async () => nextRow(container)!.click());
    expect(spy).toHaveBeenCalledTimes(1);
    expect(spy.mock.contexts[0]).toBe(heading.closest("section"));
    expect(spy).toHaveBeenCalledWith({ block: "start", behavior: "smooth" });
    expect(focus).toHaveBeenCalledWith({ preventScroll: true });
    expect(document.activeElement).toBe(heading);
    expect(heading.tagName).toBe("H2");
  });

  it("reduced motion: the scroll jumps", async () => {
    reduced = true;
    const { container } = renderResult(clone("earlyExtension"));
    const spy = vi.spyOn(Element.prototype, "scrollIntoView");
    await act(async () => nextRow(container)!.click());
    expect(spy).toHaveBeenCalledWith({ block: "start", behavior: "auto" });
  });
});

describe("the phone verdict card", () => {
  it("the value at 40px below md, 46px from md; mobile lead and feel cue type", () => {
    const { container } = renderResult(clone("earlyExtension"));
    const value = container.querySelector("[data-slot='verdict-value']")!;
    expect(classes(value)).toEqual(expect.arrayContaining(["type-measure-mobile", "md:type-measure-card", "text-evidence-teal"]));
    expect(classes(container.querySelector("[data-slot='verdict-lead']")!)).toEqual(
      expect.arrayContaining(["type-coach-lead-mobile", "md:type-coach-lead"]),
    );
    const cue = container.querySelector("[data-slot='feel-cue']")!;
    expect(classes(cue.querySelector("blockquote")!)).toEqual(expect.arrayContaining(["type-feel-cue-mobile", "md:type-feel-cue"]));
    expect(classes(cue.querySelector("[aria-hidden='true']")!)).toEqual(
      expect.arrayContaining(["type-quote-mark-mobile", "md:type-quote-mark"]),
    );
  });

  it("two key-frame thumbnails beside the fault and value, wrapping under them when narrow", () => {
    const { container } = renderResult(clone("earlyExtension"));
    const card = container.querySelector<HTMLElement>("[data-slot='verdict-card']")!;
    expect(classes(card)).toEqual(expect.arrayContaining(["flex", "flex-wrap", "@container"]));
    const main = card.querySelector("[data-slot='verdict-card-main']")!;
    expect(classes(main)).toEqual(expect.arrayContaining(["min-w-0", "grow", "md:contents"]));
    expect(main.querySelector("[data-slot='verdict-card-fault']")).not.toBeNull();
    expect(main.querySelector("[data-slot='verdict-card-value']")).not.toBeNull();
    const strip = card.querySelector<HTMLElement>("[data-slot='verdict-thumbnails']")!;
    expect(strip.previousElementSibling).toBe(main);
    expect(classes(strip)).toContain("md:hidden");
    const thumbs = thumbnails(card);
    // Early extension cites the address and impact frames: event order.
    expect(thumbs.map((t) => t.getAttribute("data-entry"))).toEqual(["E1", "E2"]);
    for (const t of thumbs) {
      expect(t.tagName).toBe("BUTTON");
      expect(t.getAttribute("aria-haspopup")).toBe("dialog");
      expect(classes(t)).toEqual(expect.arrayContaining(["w-20", "min-h-11", "shrink-0"]));
      expect(t.querySelector("[data-slot='key-frame']")).not.toBeNull();
      expect(t.querySelector("[data-slot='pin']")).not.toBeNull();
      expect(t.querySelector("[data-slot='key-frame-caption']")).not.toBeNull();
    }
  });

  it("a thumbnail opens the frame sheet for its key and shows the cited outline", async () => {
    const { container, getByTestId } = renderResult(clone("earlyExtension"));
    const impact = thumbnails(container)[1];
    await act(async () => impact.click());
    expect(getByTestId("overlay").textContent).toBe("frame|E2");
    expect(thumbnails(container)[1].getAttribute("aria-current")).toBe("true");
    expect(thumbnails(container)[1].querySelector("[data-slot='key-frame-box']")!.className).toContain("outline-evidence-teal");
  });

  it("over the top: its own top and impact frames", () => {
    const { container } = renderResult(clone("twoVerifiedOutOfOrder"));
    const card = container.querySelector<HTMLElement>("[data-slot='verdict'][data-fault='over_the_top'] [data-slot='verdict-card']")!;
    expect(thumbnails(card).map((t) => t.getAttribute("data-entry"))).toEqual(["E7", "E2"]);
  });

  it("no model or no frame entries: no thumbnails", () => {
    const first = renderResult(clone("earlyExtension"), { model: false });
    expect(first.container.querySelector("[data-slot='verdict-thumbnails']")).toBeNull();
    first.unmount();
    const r = clone("earlyExtension");
    r.evidence = (r.evidence ?? []).filter((e) => e.kind !== "key_frame");
    const second = renderResult(r);
    expect(second.container.querySelector("[data-slot='verdict-thumbnails']")).toBeNull();
  });
});

describe("touch targets and tab order on the phone", () => {
  /** A 44px target: min-h-11 / size-11, the phone pin hit area, or the chips' 44px pseudo-element. */
  const isTouchTarget = (el: HTMLElement) => {
    const c = classes(el);
    return (
      c.includes("min-h-11") ||
      c.includes("size-11") ||
      c.includes("max-md:after:-inset-[13px]") ||
      (c.includes("after:-inset-y-[5px]") && c.includes("h-[34px]"))
    );
  };
  const focusables = (root: HTMLElement) =>
    Array.from(root.querySelectorAll<HTMLElement>("a[href], button, [tabindex]:not([tabindex='-1'])"));

  it.each(["earlyExtension", "twoVerifiedFaults", "verifiedWithPossibleAndObservation", "lowBand"] as const)(
    "%s: every interactive element is a 44px target",
    (name) => {
      const { container } = renderResult(clone(name));
      const all = focusables(container);
      expect(all.length).toBeGreaterThan(5);
      const small = all.filter((el) => !isTouchTarget(el)).map((el) => el.outerHTML.slice(0, 120));
      expect(small).toEqual([]);
    },
  );

  it("tab order (DOM order of focusables) follows the section order", () => {
    const { container } = renderResult(clone("twoVerifiedFaults"));
    const blocks = Array.from(view(container).children);
    const blockIndex = focusables(view(container)).map((el) => blocks.findIndex((b) => b.contains(el)));
    expect(blockIndex.every((i) => i >= 0)).toBe(true);
    expect(blockIndex).toEqual([...blockIndex].sort((a, b) => a - b));
    // The Next row comes right after the verdicts' focusables and before the practise sections'.
    const row = nextRow(container)!;
    const list = focusables(view(container));
    const at = list.indexOf(row);
    expect(at).toBeGreaterThan(0);
    expect(list.slice(0, at).every((el) => el.closest("[data-slot='verdict']"))).toBe(true);
    expect(list.slice(at + 1).some((el) => el.closest("[data-slot='verdict']"))).toBe(false);
    expect(list.slice(at + 1).some((el) => el.closest("[data-slot='why']"))).toBe(true);
  });
});
