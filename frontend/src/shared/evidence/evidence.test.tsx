// The shared Evidence area: confidence band, chip, pins, panel, drawer, tray and peek (Story 3.7).
import { act, cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  ConfidenceBand,
  EvidenceChip,
  EvidencePanel,
  EvidencePeekSpacer,
  EvidenceProvider,
  type EvidenceModel,
  pinName,
  pinNumber,
  useRegisterEvidence,
} from ".";

const classesOf = (el: Element) => el.getAttribute("class")?.split(/\s+/) ?? [];

// A matchMedia stub driven by a viewport width, with change listeners so a test can resize.
let width = 1344;
const listeners = new Set<() => void>();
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
        addEventListener: (_: string, cb: () => void) => listeners.add(cb),
        removeEventListener: (_: string, cb: () => void) => listeners.delete(cb),
      };
    }),
  );
}
function resize(w: number) {
  act(() => {
    width = w;
    listeners.forEach((cb) => cb());
  });
}

beforeEach(() => {
  listeners.clear();
  stubWidth(1344);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  Reflect.deleteProperty(Element.prototype, "scrollIntoView");
});

const PLACEHOLDERS: EvidenceModel = {
  subtitle: "0 pins · Nothing measured yet.",
  diagram: true,
  peek: false,
  entries: [
    { kind: "placeholder", key: "address", layout: "frame", name: "Address frame" },
    { kind: "placeholder", key: "impact", layout: "frame", name: "Impact frame" },
    { kind: "placeholder", key: "measurement", layout: "measurement", name: "Measurement", status: "measuring…" },
  ],
};

const PINNED: EvidenceModel = {
  subtitle: "3 pins so far",
  peek: true,
  entries: [
    { kind: "pin", key: "E1", layout: "frame", n: 1, label: "Address frame" },
    { kind: "pin", key: "E2", layout: "frame", n: 2, label: "Impact frame" },
    { kind: "placeholder", key: "measurement", layout: "measurement", name: "Measurement", status: "measuring…" },
    { kind: "pin", key: "E7", layout: "frame", n: 7, label: "Top of backswing" },
  ],
};

function Register({ model }: { model: EvidenceModel }) {
  useRegisterEvidence(model);
  return null;
}

/** The provider, a page that registers `model` (unless null), the chip and the panel. */
function renderArea(model: EvidenceModel | null) {
  return render(
    <EvidenceProvider>
      {model ? <Register model={model} /> : null}
      <EvidenceChip />
      <main>
        <p>thread</p>
        <EvidencePeekSpacer />
      </main>
      <EvidencePanel />
    </EvidenceProvider>,
  );
}

describe("ConfidenceBand", () => {
  it.each([
    ["high", 3],
    ["medium", 2],
    ["low", 1],
  ] as const)("%s: three bars, %i lit, the word in the same colour, bars hidden from screen readers", (level, lit) => {
    const { container } = render(<ConfidenceBand level={level} />);
    const band = container.querySelector("[data-slot='confidence-band']")!;
    expect(band.textContent).toBe(`confidence: ${level}`);
    expect(classesOf(band)).toEqual(expect.arrayContaining([`text-confidence-${level}`, "type-confidence-word"]));
    const bars = band.querySelectorAll("[data-lit]");
    expect(bars).toHaveLength(3);
    expect(band.querySelectorAll("[data-lit='true']")).toHaveLength(lit);
    band.querySelectorAll("[data-lit='false']").forEach((bar) => expect(classesOf(bar)).toContain("opacity-25"));
    bars.forEach((bar) => expect(classesOf(bar)).toEqual(expect.arrayContaining(["h-[11px]", "w-[4px]", "bg-current"])));
    expect(bars[0].parentElement!.getAttribute("aria-hidden")).toBe("true");
    expect(band.textContent).not.toMatch(/%/);
  });
});

describe("pin numbers and names", () => {
  it("parses E<n> and nothing else", () => {
    expect(pinNumber("E1")).toBe(1);
    expect(pinNumber("E12")).toBe(12);
    expect(pinNumber("E0")).toBeNull();
    expect(pinNumber("e3")).toBeNull();
    expect(pinNumber("X3")).toBeNull();
    expect(pinNumber("E3a")).toBeNull();
  });

  it("names a pin with its label's first letter lower-cased", () => {
    expect(pinName(3, "Hip movement toward the ball")).toBe("Evidence 3, hip movement toward the ball");
  });
});

describe("EvidenceChip", () => {
  it("renders nothing without a registered model, or without a provider", () => {
    const { container } = renderArea(null);
    expect(container.querySelector("[data-slot='evidence-chip']")).toBeNull();
    cleanup();
    const bare = render(<EvidenceChip />);
    expect(bare.container.innerHTML).toBe("");
  });

  it("is idle at 0 pins and teal from the first pin, a 30px pill in a 44px hit area", () => {
    renderArea(PLACEHOLDERS);
    let chip = screen.getByRole("button", { name: "Evidence · 0" });
    expect(chip.getAttribute("aria-haspopup")).toBe("dialog");
    expect(chip.getAttribute("aria-expanded")).toBe("false");
    expect(classesOf(chip)).toContain("min-h-11");
    let pill = chip.firstElementChild!;
    expect(classesOf(pill)).toEqual(expect.arrayContaining(["h-[30px]", "rounded-full", "bg-paper-2", "text-evidence-idle"]));
    cleanup();
    renderArea(PINNED);
    chip = screen.getByRole("button", { name: "Evidence · 3" });
    pill = chip.firstElementChild!;
    expect(classesOf(pill)).toEqual(expect.arrayContaining(["bg-evidence-tint", "text-evidence-teal"]));
  });
});

describe("EvidencePanel at 1344px and wider", () => {
  it("renders nothing (no third column) while no model is registered", () => {
    const { container } = renderArea(null);
    expect(container.querySelector("aside")).toBeNull();
    expect(document.querySelector("[data-slot^='evidence']")).toBeNull();
  });

  it("shows the title, the count, the subtitle, the diagram and the placeholders", () => {
    const { container } = renderArea(PLACEHOLDERS);
    const aside = container.querySelector("aside[data-slot='evidence']")!;
    expect(classesOf(aside)).toEqual(
      expect.arrayContaining(["sticky", "w-evidence-width", "bg-card", "border-l", "border-hairline", "p-panel-padding", "min-[1344px]:block"]),
    );
    const panel = within(aside as HTMLElement);
    expect(panel.getByRole("heading", { level: 2, name: "Evidence" })).toBeTruthy();
    expect(screen.getByRole("complementary", { name: "Evidence" })).toBe(aside);
    const count = aside.querySelector("[data-slot='evidence-count']")!;
    expect(count.textContent).toBe("0");
    expect(count.getAttribute("aria-hidden")).toBe("true");
    expect(classesOf(count)).toEqual(expect.arrayContaining(["type-mono-meta", "text-evidence-teal"]));
    expect(panel.getByText("0 pins · Nothing measured yet.")).toBeTruthy();
    expect(panel.getByRole("heading", { name: "Where to put the phone" })).toBeTruthy();
    expect(aside.querySelector("[data-slot='placement-diagram']")).not.toBeNull();
    const boxes = aside.querySelectorAll("[data-slot='evidence-placeholder']");
    expect(Array.from(boxes).map((b) => b.textContent)).toEqual(["Address frame", "Impact frame", "Measurementmeasuring…"]);
    boxes.forEach((b) =>
      expect(classesOf(b)).toEqual(expect.arrayContaining(["border-dashed", "border-[1.4px]", "border-hairline", "bg-paper", "rounded-frame"])),
    );
    expect(classesOf(boxes[2])).toContain("col-span-2");
    expect(classesOf(boxes[0])).not.toContain("col-span-2");
  });

  it("never shows a spinner or a progress bar while placeholders wait", () => {
    const { container } = renderArea(PINNED);
    expect(screen.queryByRole("progressbar")).toBeNull();
    expect(container.querySelector("[class*='animate-']")).toBeNull();
    const status = container.querySelector("[data-slot='evidence-status']")!;
    expect(status.textContent).toBe("measuring…");
    expect(classesOf(status)).toEqual(expect.arrayContaining(["type-meta", "text-ink-2"]));
  });

  it("shows pins in model order, numbered from the model, and a pin click selects it", async () => {
    const user = userEvent.setup();
    const { container } = renderArea(PINNED);
    const aside = container.querySelector("aside")!;
    expect(aside.querySelector("[data-slot='evidence-diagram']")).toBeNull();
    expect(aside.querySelector("[data-slot='evidence-count']")!.textContent).toBe("3");
    const names = within(aside).getAllByRole("button").map((b) => b.getAttribute("aria-label"));
    expect(names).toEqual(["Evidence 1, address frame", "Evidence 2, impact frame", "Evidence 7, top of backswing"]);
    const top = within(aside).getByRole("button", { name: "Evidence 7, top of backswing" });
    expect(top.querySelector("[data-slot='pin']")!.textContent).toBe("7");
    expect(top.getAttribute("aria-current")).toBeNull();
    await user.click(top);
    expect(top.getAttribute("aria-current")).toBe("true");
    expect(classesOf(top)).toEqual(expect.arrayContaining(["bg-evidence-tint", "outline-evidence-teal", "outline-2"]));
    // On the wide panel a pin only selects: no drawer, no tray.
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});

describe("EvidencePanel at 768–1343px (drawer)", () => {
  beforeEach(() => stubWidth(1024));

  it("has no column; the chip opens the drawer with focus inside, and Esc returns focus to the chip", async () => {
    const user = userEvent.setup();
    const { container } = renderArea(PINNED);
    expect(container.querySelector("aside")).toBeNull();
    const chip = screen.getByRole("button", { name: "Evidence · 3" });
    await user.click(chip);
    const dialog = await screen.findByRole("dialog");
    expect(chip.getAttribute("aria-expanded")).toBe("true");
    expect(within(dialog).getByRole("heading", { name: "Evidence" })).toBeTruthy();
    expect(within(dialog).getByText("3 pins so far")).toBeTruthy();
    expect(classesOf(dialog)).toEqual(expect.arrayContaining(["w-evidence-width", "h-dvh", "bg-card", "right-0"]));
    await waitFor(() => expect(dialog.contains(document.activeElement)).toBe(true));
    expect(within(dialog).getByRole("button", { name: "Close evidence" })).toBeTruthy();
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(document.activeElement).toBe(chip));
  });

  it("closes on a scrim click and on the close button", async () => {
    const user = userEvent.setup();
    renderArea(PINNED);
    await user.click(screen.getByRole("button", { name: "Evidence · 3" }));
    await screen.findByRole("dialog");
    const scrim = document.querySelector("[data-slot='evidence-scrim']")!;
    expect(classesOf(scrim)).toContain("bg-scrim");
    await user.click(scrim);
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await user.click(screen.getByRole("button", { name: "Evidence · 3" }));
    const dialog = await screen.findByRole("dialog");
    await user.click(within(dialog).getByRole("button", { name: "Close evidence" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("a pin in the drawer selects it; widening to 1344px closes the drawer", async () => {
    const user = userEvent.setup();
    renderArea(PINNED);
    await user.click(screen.getByRole("button", { name: "Evidence · 3" }));
    const dialog = await screen.findByRole("dialog");
    const pin = within(dialog).getByRole("button", { name: "Evidence 2, impact frame" });
    await user.click(pin);
    expect(pin.getAttribute("aria-current")).toBe("true");
    resize(1344);
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(document.querySelector("aside[data-slot='evidence']")).not.toBeNull();
  });

  it("narrowing to a phone closes the drawer", async () => {
    const user = userEvent.setup();
    renderArea(PINNED);
    await user.click(screen.getByRole("button", { name: "Evidence · 3" }));
    await screen.findByRole("dialog");
    resize(390);
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("a page replacing another directly takes no open drawer or selection with it", async () => {
    const user = userEvent.setup();
    const NEXT: EvidenceModel = { ...PINNED, subtitle: "3 pins" };
    const area = (page: "a" | "b") => (
      <EvidenceProvider>
        <Register key={page} model={page === "a" ? PINNED : NEXT} />
        <EvidenceChip />
        <EvidencePanel />
      </EvidenceProvider>
    );
    const { rerender } = render(area("a"));
    await user.click(screen.getByRole("button", { name: "Evidence · 3" }));
    const dialog = await screen.findByRole("dialog");
    await user.click(within(dialog).getByRole("button", { name: "Evidence 2, impact frame" }));
    expect(within(dialog).getByRole("button", { name: "Evidence 2, impact frame" }).getAttribute("aria-current")).toBe("true");
    rerender(area("b"));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    resize(1344);
    const aside = document.querySelector("aside[data-slot='evidence']")!;
    expect(within(aside as HTMLElement).getByText("3 pins")).toBeTruthy();
    expect(aside.querySelector("[aria-current]")).toBeNull();
  });
});

describe("EvidencePanel below 768px (tray and peek)", () => {
  beforeEach(() => stubWidth(390));

  it("the chip opens the tray titled 'Evidence · pinned live' in teal, entries in one scrolling row", async () => {
    const user = userEvent.setup();
    renderArea(PINNED);
    await user.click(screen.getByRole("button", { name: "Evidence · 3" }));
    const tray = await screen.findByRole("dialog", { name: "Evidence · pinned live" });
    expect(classesOf(within(tray).getByText("Evidence · pinned live"))).toContain("text-evidence-teal");
    expect(tray.querySelector("[data-slot='sheet-handle']")).not.toBeNull();
    const row = tray.querySelector("[data-slot='evidence-tray-row']")!;
    expect(classesOf(row)).toEqual(expect.arrayContaining(["flex", "overflow-x-auto"]));
    expect(row.children).toHaveLength(4);
  });

  it("peeks only while the model says so, and reserves its height in the thread", () => {
    const { container } = renderArea(PLACEHOLDERS);
    expect(document.querySelector("[data-slot='evidence-peek']")).toBeNull();
    expect(container.querySelector("[data-slot='evidence-peek-spacer']")).toBeNull();
    cleanup();
    const pinned = renderArea(PINNED);
    const peek = document.querySelector("[data-slot='evidence-peek']")!;
    expect(classesOf(peek)).toEqual(expect.arrayContaining(["fixed", "bottom-0", "bg-card", "border-t", "border-hairline"]));
    expect(within(peek as HTMLElement).getByText("Evidence · pinned live")).toBeTruthy();
    expect(within(peek as HTMLElement).getByRole("button", { name: "Open evidence" })).toBeTruthy();
    const spacer = pinned.container.querySelector("main [data-slot='evidence-peek-spacer']")!;
    const height = classesOf(peek).find((c) => c.startsWith("h-["));
    expect(classesOf(spacer)).toContain(height);
  });

  it("a peek pin opens the tray with that entry selected", async () => {
    const user = userEvent.setup();
    const scrolled = vi.fn();
    Element.prototype.scrollIntoView = scrolled;
    renderArea(PINNED);
    const peek = document.querySelector("[data-slot='evidence-peek']") as HTMLElement;
    await user.click(within(peek).getByRole("button", { name: "Evidence 7, top of backswing" }));
    const tray = await screen.findByRole("dialog", { name: "Evidence · pinned live" });
    const entry = within(tray).getByRole("button", { name: "Evidence 7, top of backswing" });
    expect(entry.getAttribute("aria-current")).toBe("true");
    await waitFor(() => expect(scrolled).toHaveBeenCalled());
    expect(classesOf(document.querySelector("[data-slot='evidence-peek']")!)).toContain("invisible");
  });
});

describe("count and load failure (Story 4.5)", () => {
  it("the chip and the header use the model's evidence count when it is set", () => {
    const { container } = renderArea({ ...PINNED, count: 9 });
    expect(container.querySelector("[data-slot='evidence-chip']")!.textContent).toBe("Evidence · 9");
    expect(container.querySelector("[data-slot='evidence-count']")!.textContent).toBe("9");
  });

  it("a failed load: the shared failure line under the header, Try again calls the retry, no spinner", async () => {
    const onRetry = vi.fn();
    const { container } = renderArea({ subtitle: "0 pins · Nothing measured yet.", entries: [], failed: { onRetry } });
    const aside = screen.getByRole("complementary", { name: "Evidence" });
    expect(within(aside).getByText("Couldn't load this. Try again.")).toBeTruthy();
    await userEvent.setup().click(within(aside).getByRole("button", { name: "Try again" }));
    expect(onRetry).toHaveBeenCalledOnce();
    expect(container.querySelector(".animate-spin, [role='progressbar']")).toBeNull();
  });
});

describe("tray load failure (Story 4.5)", () => {
  it("on a phone the tray shows the shared failure line, and Try again calls the retry", async () => {
    stubWidth(390);
    const user = userEvent.setup();
    const onRetry = vi.fn();
    renderArea({ subtitle: "0 pins · Nothing measured yet.", entries: [], failed: { onRetry } });
    await user.click(screen.getByRole("button", { name: "Evidence · 0" }));
    const tray = await screen.findByRole("dialog", { name: "Evidence · pinned live" });
    expect(within(tray).getByText("Couldn't load this. Try again.")).toBeTruthy();
    await user.click(within(tray).getByRole("button", { name: "Try again" }));
    expect(onRetry).toHaveBeenCalledOnce();
  });
});
