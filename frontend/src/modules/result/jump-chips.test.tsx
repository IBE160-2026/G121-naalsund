// Story 4.10: the "Jump to" chip bar over a rendered ResultView; Story 6.5: the chat slot, the
// "Ask the coach" chip and the no-fault "Ask the coach about this".
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, render, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { AnalysisResult } from "@/shared/api";
import { EvidenceProvider, MD_QUERY } from "@/shared/evidence";
import { RESULT_FIXTURES } from "@/test/fixtures/results";

import { JumpChips, ResultView } from ".";

type Config = Record<string, unknown> | "pending";
let config: Config;
let reduced: boolean;

beforeEach(() => {
  config = { mock_mode: true, chat_enabled: false, guide_steps: [] };
  reduced = false;
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string) => {
      if (url !== "/api/config") throw new Error(`unexpected ${url}`);
      if (config === "pending") return new Promise(() => {});
      return Promise.resolve(
        new Response(JSON.stringify(config), { status: 200, headers: { "Content-Type": "application/json" } }),
      );
    }),
  );
  vi.stubGlobal(
    "matchMedia",
    vi.fn((query: string) => ({
      // A 1024px window: the desktop reading order (the phone order is pinned in phone.test.tsx).
      matches: query.includes("prefers-reduced-motion") ? reduced : query === MD_QUERY,
      media: query,
      addEventListener: () => {},
      removeEventListener: () => {},
    })),
  );
  // jsdom has no scrollIntoView; the tests spy on this stand-in.
  if (typeof Element.prototype.scrollIntoView !== "function") Element.prototype.scrollIntoView = () => {};
  // rAF runs on the next macrotask, like a frame.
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

function renderResult(result: AnalysisResult) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <EvidenceProvider>
        <JumpChips result={result} />
        <ResultView result={result} time="18:03" />
      </EvidenceProvider>
    </QueryClientProvider>,
  );
}

const bar = (root: HTMLElement) => root.querySelector<HTMLElement>("[data-slot='jump-chips']")!;
const chips = (root: HTMLElement) => Array.from(bar(root).querySelectorAll<HTMLButtonElement>("button"));
const labels = (root: HTMLElement) => chips(root).map((c) => c.textContent);
const chip = (root: HTMLElement, label: string) => chips(root).find((c) => c.textContent === label)!;
const activeLabel = (root: HTMLElement) => chips(root).find((c) => c.getAttribute("aria-current") === "true")?.textContent;

async function frame() {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 10));
  });
}

describe("chip labels and order", () => {
  it("one verified fault: Verdict · Why · Practise · Also checked; Verdict is active", () => {
    const { container } = renderResult(clone("earlyExtension"));
    const nav = bar(container);
    expect(nav.tagName).toBe("NAV");
    expect(nav.getAttribute("aria-label")).toBe("Jump to");
    expect(nav.firstElementChild!.textContent).toBe("Jump to");
    expect(nav.firstElementChild!.className).toMatch(/\btype-meta\b/);
    expect(nav.firstElementChild!.className).toMatch(/\btext-ink-2\b/);
    expect(labels(container)).toEqual(["Verdict", "Why", "Practise", "Also checked"]);
    expect(activeLabel(container)).toBe("Verdict");
  });

  it("two verified faults: the verdicts first, then each fault's Why and Practise, then Also checked", () => {
    const { container } = renderResult(clone("twoVerifiedFaults"));
    expect(labels(container)).toEqual([
      "Verdict · Early extension",
      "Verdict · Loss of posture",
      "Why · Early extension",
      "Practise · Early extension",
      "Why · Loss of posture",
      "Practise · Loss of posture",
      "Also checked",
    ]);
  });

  it.each(["noFaultNoObservation", "noFaultWithObservation", "possibleFault"] as const)(
    "%s: one Verdict chip on the no-fault heading",
    (name) => {
      const { container } = renderResult(clone(name));
      expect(labels(container)).toEqual(["Verdict"]);
      const heading = document.getElementById(chips(container)[0].dataset.target!)!;
      expect(heading.tagName).toBe("H2");
      expect(heading.textContent).toBe("No verified fault found");
      expect(heading.getAttribute("data-slot")).toBe("no-fault-title");
    },
  );

  it("a missing section has no chip", () => {
    const r = clone("earlyExtension");
    r.faults = r.faults.filter((f) => f.outcome === "verified");
    r.faults[0].chain = [];
    const { container } = renderResult(r);
    expect(labels(container)).toEqual(["Verdict", "Practise"]);
  });

  it.each(Object.keys(RESULT_FIXTURES) as Name[])("%s: every chip leads to a focusable h2 in the result", (name) => {
    const { container } = renderResult(clone(name));
    const view = container.querySelector<HTMLElement>("[data-slot='result-view']")!;
    expect(chips(container).length).toBeGreaterThan(0);
    for (const c of chips(container)) {
      const heading = view.querySelector<HTMLElement>(`#${c.dataset.target}`);
      expect(heading, c.dataset.target).not.toBeNull();
      expect(heading!.tagName).toBe("H2");
      expect(heading!.tabIndex).toBe(-1);
      expect(heading!.className).toMatch(/\boutline-none\b/);
      expect(heading!.className).toMatch(/\bscroll-mt-16\b/);
    }
    expect(container.textContent).not.toMatch(/Ask the coach/);
  });

  it("the hidden headings carry the full label; the sections keep their names and slots", () => {
    const { container } = renderResult(clone("earlyExtension"));
    const verdict = document.getElementById("jump-verdict-early_extension")!;
    expect(verdict.className).toMatch(/\bsr-only\b/);
    expect(verdict.textContent).toBe("Verdict · Early extension");
    expect(document.getElementById("jump-why-early_extension")!.textContent).toBe("Why · Early extension");
    expect(document.getElementById("jump-practise-early_extension")!.textContent).toBe("Practise · Early extension");
    const also = document.getElementById("jump-also-checked")!;
    expect(also.className).not.toMatch(/\bsr-only\b/);
    expect(also.className).toMatch(/\btype-card-title-sm\b/);
    expect(verdict.closest("section")!.getAttribute("data-slot")).toBe("verdict");
    expect(verdict.closest("section")!.getAttribute("aria-label")).toBe("Early extension");
    expect(container.querySelector("[data-slot='why']")!.getAttribute("aria-label")).toBe("Why · Early extension");
  });
});

describe("chip look", () => {
  it("active: ink pill with aria-current; others: card pill with hairline; both 34px, rounded, chip type, 44px hit area", () => {
    const { container } = renderResult(clone("earlyExtension"));
    const [active, ...others] = chips(container);
    expect(active.getAttribute("data-slot")).toBe("jump-chip-active");
    expect(active.getAttribute("aria-current")).toBe("true");
    expect(active.className).toMatch(/\bbg-ink\b/);
    expect(active.className).toMatch(/\btext-ink-on-dark\b/);
    expect(active.className).not.toMatch(/\bborder\b/);
    for (const c of others) {
      expect(c.getAttribute("data-slot")).toBe("jump-chip");
      expect(c.hasAttribute("aria-current")).toBe(false);
      expect(c.className).toMatch(/\bbg-card\b/);
      expect(c.className).toMatch(/\bborder-hairline\b/);
      expect(c.className).toMatch(/\btext-ink\b/);
    }
    for (const c of chips(container)) {
      expect(c.type).toBe("button");
      expect(c.className).toContain("h-[34px]");
      expect(c.className).toMatch(/\brounded-full\b/);
      expect(c.className).toMatch(/\bpx-3\.5\b/);
      expect(c.className).toMatch(/\btype-chip\b/);
      expect(c.className).toMatch(/\bshrink-0\b/);
      expect(c.className).toContain("after:-inset-y-[5px]");
    }
    // The row scrolls sideways and leaves room for the hit area; the bar sticks with paper fill.
    const row = chips(container)[0].parentElement!;
    expect(row.className).toMatch(/\boverflow-x-auto\b/);
    expect(row.className).toContain("py-[5px]");
    const nav = bar(container);
    for (const cls of ["sticky", "top-0", "bg-paper", "border-b", "border-hairline"]) expect(nav.className.split(" ")).toContain(cls);
  });
});

describe("activate", () => {
  it("click Practise: smooth scroll of its section, focus on its h2, chip active", async () => {
    const scroll = vi.fn();
    vi.spyOn(Element.prototype, "scrollIntoView").mockImplementation(function (this: Element, arg) {
      scroll(this, arg);
    });
    const { container } = renderResult(clone("earlyExtension"));
    await act(async () => chip(container, "Practise").click());
    const heading = document.getElementById("jump-practise-early_extension")!;
    expect(scroll).toHaveBeenCalledTimes(1);
    expect(scroll).toHaveBeenCalledWith(heading.closest("section"), { block: "start", behavior: "smooth" });
    expect(document.activeElement).toBe(heading);
    expect(activeLabel(container)).toBe("Practise");
    expect(chip(container, "Practise").getAttribute("data-slot")).toBe("jump-chip-active");
  });

  it("reduced motion: the scroll is instant", async () => {
    reduced = true;
    const spy = vi.spyOn(Element.prototype, "scrollIntoView").mockImplementation(() => {});
    const { container } = renderResult(clone("earlyExtension"));
    await act(async () => chip(container, "Also checked").click());
    expect(spy).toHaveBeenCalledWith({ block: "start", behavior: "auto" });
    expect(document.activeElement).toBe(document.getElementById("jump-also-checked"));
  });

  it("no fault: the Verdict chip scrolls to and focuses the no-fault heading", async () => {
    const spy = vi.spyOn(Element.prototype, "scrollIntoView").mockImplementation(() => {});
    const { container } = renderResult(clone("noFaultWithObservation"));
    await act(async () => chip(container, "Verdict").click());
    expect(spy).toHaveBeenCalledTimes(1);
    expect(document.activeElement).toBe(document.getElementById("jump-no-fault"));
  });
});

describe("active chip follows the scroll", () => {
  function placeHeadings(tops: Record<string, number>) {
    for (const [id, top] of Object.entries(tops)) {
      const el = document.getElementById(id)!;
      el.getBoundingClientRect = () => ({ top, bottom: top + 1, left: 0, right: 0, width: 0, height: 1, x: 0, y: top, toJSON: () => ({}) });
    }
  }

  it("the last heading at or above the bar's bottom edge wins; before the first, the first", async () => {
    const { container } = renderResult(clone("earlyExtension"));
    placeHeadings({
      "jump-verdict-early_extension": -900,
      "jump-why-early_extension": -400,
      "jump-practise-early_extension": 4,
      "jump-also-checked": 300,
    });
    await act(async () => window.dispatchEvent(new Event("scroll")));
    await frame();
    expect(activeLabel(container)).toBe("Practise");

    placeHeadings({
      "jump-verdict-early_extension": 100,
      "jump-why-early_extension": 600,
      "jump-practise-early_extension": 1200,
      "jump-also-checked": 1800,
    });
    await act(async () => window.dispatchEvent(new Event("resize")));
    await frame();
    expect(activeLabel(container)).toBe("Verdict");
  });

  it("at the end of the page, the last chip", async () => {
    const { container } = renderResult(clone("earlyExtension"));
    placeHeadings({
      "jump-verdict-early_extension": -900,
      "jump-why-early_extension": -400,
      "jump-practise-early_extension": 100,
      "jump-also-checked": 400,
    });
    vi.spyOn(window, "scrollY", "get").mockReturnValue(1000);
    vi.spyOn(document.documentElement, "scrollHeight", "get").mockReturnValue(1000 + window.innerHeight);
    await act(async () => window.dispatchEvent(new Event("scroll")));
    await frame();
    expect(activeLabel(container)).toBe("Also checked");
  });

  it("a page restored mid-scroll: the active chip is computed on mount, before any scroll event", async () => {
    const { container } = renderResult(clone("earlyExtension"));
    placeHeadings({
      "jump-verdict-early_extension": -600,
      "jump-why-early_extension": -50,
      "jump-practise-early_extension": 500,
      "jump-also-checked": 1100,
    });
    await frame();
    expect(activeLabel(container)).toBe("Why");
  });

  it("after a jump: the clicked chip stays active through the lock and once the scroll ends at its landing spot", async () => {
    vi.spyOn(Element.prototype, "scrollIntoView").mockImplementation(() => {});
    const { container } = renderResult(clone("earlyExtension"));
    await frame();
    await act(async () => chip(container, "Practise").click());
    // Where the browser leaves things: the bar's bottom at 53px, the section at its 64px scroll margin.
    bar(container).getBoundingClientRect = () =>
      ({ top: 0, bottom: 53, left: 0, right: 0, width: 0, height: 53, x: 0, y: 0, toJSON: () => ({}) }) as DOMRect;
    placeHeadings({
      "jump-verdict-early_extension": -1400,
      "jump-why-early_extension": -700,
      "jump-practise-early_extension": 64,
      "jump-also-checked": 600,
    });
    await act(async () => window.dispatchEvent(new Event("scroll")));
    await frame();
    expect(activeLabel(container)).toBe("Practise");
    await act(async () => window.dispatchEvent(new Event("scrollend")));
    await frame();
    expect(activeLabel(container)).toBe("Practise");
  });

  it("removes its listeners on unmount", () => {
    const remove = vi.spyOn(window, "removeEventListener");
    const { unmount } = renderResult(clone("earlyExtension"));
    unmount();
    const events = remove.mock.calls.map(([type]) => type);
    expect(events).toContain("scroll");
    expect(events).toContain("resize");
    expect(events).toContain("scrollend");
  });
});

describe("chat slot (Story 6.5)", () => {
  const findView = (container: HTMLElement) => container.querySelector<HTMLElement>("[data-slot='result-view']")!;
  const Chat = () => (
    <section data-slot="slot-chat">
      <textarea id="test-composer" aria-label="Composer" />
    </section>
  );
  function renderWithSlot(result: AnalysisResult, askCoachTarget?: string) {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    return render(
      <QueryClientProvider client={client}>
        <EvidenceProvider>
          <JumpChips result={result} askCoachTarget={askCoachTarget} />
          <ResultView result={result} time="18:03" chat={<Chat />} askCoachTarget={askCoachTarget} />
        </EvidenceProvider>
      </QueryClientProvider>,
    );
  }

  it.each(["earlyExtension", "twoVerifiedFaults", "noFaultNoObservation"] as const)(
    "%s: the chat node is the last element of the result",
    (name) => {
      const { container } = renderWithSlot(clone(name));
      expect(findView(container).lastElementChild).toBe(container.querySelector("[data-slot='slot-chat']"));
    },
  );

  it("no chat node and no askCoachTarget: no chat UI, no chip and no link", async () => {
    config = { mock_mode: true, chat_enabled: true, guide_steps: [] };
    for (const name of ["earlyExtension", "noFaultNoObservation"] as const) {
      const { container, unmount } = renderResult(clone(name));
      await frame();
      expect(container.querySelector("textarea, [data-slot='disabled-composer']")).toBeNull();
      expect(container.textContent).not.toMatch(/Ask the coach/);
      unmount();
    }
  });

  it("with askCoachTarget: 'Ask the coach' is the last chip, never active, and focuses the composer", async () => {
    const scroll = vi.spyOn(Element.prototype, "scrollIntoView");
    const { container } = renderWithSlot(clone("earlyExtension"), "test-composer");
    expect(labels(container)).toEqual(["Verdict", "Why", "Practise", "Also checked", "Ask the coach"]);
    const ask = chip(container, "Ask the coach");
    expect(ask.getAttribute("aria-current")).toBeNull();
    await act(async () => ask.click());
    const composer = document.getElementById("test-composer")!;
    expect(document.activeElement).toBe(composer);
    expect(scroll).toHaveBeenLastCalledWith({ block: "center", behavior: "smooth" });
    expect(scroll.mock.contexts.at(-1)).toBe(composer);
    expect(activeLabel(container)).not.toBe("Ask the coach");
    expect(ask.getAttribute("aria-current")).toBeNull();
  });

  it("reduced motion: the chip jumps to the composer without a smooth scroll", async () => {
    reduced = true;
    const scroll = vi.spyOn(Element.prototype, "scrollIntoView");
    const { container } = renderWithSlot(clone("earlyExtension"), "test-composer");
    await act(async () => chip(container, "Ask the coach").click());
    expect(scroll).toHaveBeenLastCalledWith({ block: "center", behavior: "auto" });
  });

  it("no-fault with askCoachTarget: a secondary 'Ask the coach about this' after the Checked line focuses the composer", async () => {
    const { container } = renderWithSlot(clone("noFaultNoObservation"), "test-composer");
    const button = within(container).getByRole("button", { name: "Ask the coach about this" });
    expect(button.getAttribute("data-variant")).toBe("secondary");
    const checked = container.querySelector("[data-slot='checked-line']")!;
    expect(checked.compareDocumentPosition(button) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    await act(async () => button.click());
    expect(document.activeElement).toBe(document.getElementById("test-composer"));
  });

  it("a missing composer: the chip does nothing", async () => {
    const scroll = vi.spyOn(Element.prototype, "scrollIntoView");
    const { container } = renderWithSlot(clone("earlyExtension"), "no-such-composer");
    await act(async () => chip(container, "Ask the coach").click());
    expect(scroll).not.toHaveBeenCalled();
  });
});
