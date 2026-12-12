// Story 4.6: follow any pin or citation to its evidence — the cite components, the cite state in the
// provider (select + open at the item + focus return, lit pins), scrolling and accessible names.
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useEffect } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  CitedText,
  CitedValue,
  CitePin,
  EvidenceChip,
  type EvidenceEntry,
  type EvidenceMeasurement,
  type EvidenceModel,
  EvidencePanel,
  EvidenceProvider,
  InlineCitation,
  useEvidence,
  useRegisterEvidence,
} from ".";

const classesOf = (el: Element) => el.getAttribute("class")?.split(/\s+/) ?? [];

// --------------------------------------------------------------------------- viewport + motion stub

let width = 1344;
let reduced = false;
const listeners = new Set<() => void>();
function stubMedia(w: number, reduce = false) {
  width = w;
  reduced = reduce;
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
        addEventListener: (_: string, cb: () => void) => listeners.add(cb),
        removeEventListener: (_: string, cb: () => void) => listeners.delete(cb),
      };
    }),
  );
}

let scrolled: ReturnType<typeof vi.fn>;
beforeEach(() => {
  listeners.clear();
  stubMedia(1344);
  scrolled = vi.fn();
  Element.prototype.scrollIntoView = scrolled as unknown as Element["scrollIntoView"];
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  Reflect.deleteProperty(Element.prototype, "scrollIntoView");
});

// --------------------------------------------------------------------------- model

const frameEntry = (key: string, n: number, label: string, time: string): EvidenceEntry => ({
  kind: "pin",
  key,
  layout: "frame",
  n,
  label,
  frame: { src: `/api/frames/${key}.jpg`, width: 1080, height: 1920, overlay: [], name: label, time, alt: `${label}, ${time}.` },
});

const measurement = (key: string, n: number, label: string, display: string): EvidenceMeasurement => ({
  key,
  n,
  label,
  display,
  ruleDisplay: "9% of body height",
  band: "high",
  value: 0.07,
  possible: false,
});

const E1 = frameEntry("E1", 1, "Address frame", "0.84 s");
const E2 = frameEntry("E2", 2, "Impact frame", "2.07 s");
const NAMES = {
  E1: "Evidence 1, address frame, 0.84 s",
  E2: "Evidence 2, impact frame, 2.07 s",
  E3: "Evidence 3, hip movement toward the ball, 7% of body height, confidence high",
  E4: "Evidence 4, posture angle change, 6°, confidence high",
  E5: "Evidence 5, hand path over the top, 1% of body height, confidence high",
} as const;

const MODEL: EvidenceModel = {
  subtitle: "Every number traces back to a frame.",
  entries: [
    E1,
    E2,
    { kind: "pin", key: "E3", layout: "measurement", n: 3, label: "Hip movement toward the ball" },
    { kind: "pin", key: "E4", layout: "measurement", n: 4, label: "Posture angle change" },
    { kind: "pin", key: "E5", layout: "measurement", n: 5, label: "Hand path over the top" },
  ],
  count: 5,
  result: {
    frames: [E1, E2],
    legend: [],
    measurements: [
      measurement("E3", 3, "Hip movement toward the ball", "7% of body height"),
      measurement("E4", 4, "Posture angle change", "6°"),
      measurement("E5", 5, "Hand path over the top", "1% of body height"),
    ],
    cited: "E3",
    clipChecks: { items: [], passed: 0, total: 0, warning: null },
    otherFrames: [],
  },
  targets: Object.fromEntries(Object.entries(NAMES).map(([key, name]) => [key, { n: Number(key.slice(1)), name }])),
};

const TEXT = "I measured 7% of body height [E3]. Your posture held [E4]. Ignore [E9], [e3], [E0] and [3].";

function Register({ model }: { model: EvidenceModel }) {
  useRegisterEvidence(model);
  return null;
}

function LitControls() {
  const { setLitPins } = useEvidence();
  return (
    <button type="button" onClick={() => setLitPins(["E3", "E5"])}>
      light E3 and E5
    </button>
  );
}

/** The provider, the registered model, a thread with cite elements, the chip and the panel. */
function renderThread(model: EvidenceModel | null = MODEL) {
  return render(
    <EvidenceProvider>
      {model ? <Register model={model} /> : null}
      <EvidenceChip />
      <main data-testid="thread">
        <p data-testid="text">
          <CitedText text={TEXT} />
        </p>
        <CitePin evidenceKey="E1" />
        <CitePin evidenceKey="E4" />
        <CitePin evidenceKey="E8" />
        <CitePin evidenceKey="X1" />
        <CitedValue evidenceKey="E3">
          <span>Hip movement toward the ball</span>
        </CitedValue>
        <LitControls />
      </main>
      <EvidencePanel />
    </EvidenceProvider>,
  );
}

const thread = () => screen.getByTestId("thread");
const citation = (n: number) => within(screen.getByTestId("text")).getByRole("button", { name: NAMES[`E${n}` as keyof typeof NAMES] });
const aside = () => screen.getByRole("complementary", { name: "Evidence" });
const citedValue = () => thread().querySelector<HTMLElement>("[data-slot='cited-value']")!;
const pinOf = (key: string) => thread().querySelector<HTMLElement>(`[data-slot='cite-pin'][data-entry='${key}']`)!;
const cardOf = (root: HTMLElement) => root.querySelector("[data-slot='measurement-card']")!;

// --------------------------------------------------------------------------- rendering and names

describe("CitedText: citations in coach text", () => {
  it("a known citation is a raised teal [n] button named by its target; the rest is plain text", () => {
    renderThread();
    const text = screen.getByTestId("text");
    const buttons = within(text).getAllByRole("button");
    expect(buttons.map((b) => b.textContent)).toEqual(["[3]", "[4]"]);
    const three = citation(3);
    expect(three.getAttribute("type")).toBe("button");
    expect(classesOf(three)).toEqual(
      expect.arrayContaining(["relative", "-top-[7px]", "type-pin", "text-evidence-teal", "max-md:after:-inset-[13px]"]),
    );
    expect(text.textContent).toBe(
      "I measured 7% of body height [3]. Your posture held [4]. Ignore [E9], [e3], [E0] and [3].",
    );
  });

  it("an unknown ID stays its raw token, never a pin number; invalid tokens are plain text", () => {
    renderThread();
    const text = screen.getByTestId("text");
    expect(text.textContent).toContain("[E9]");
    expect(within(text).queryByRole("button", { name: /Evidence 9/ })).toBeNull();
    for (const token of ["[e3]", "[E0]", "[3]."]) expect(text.textContent).toContain(token);
  });

  it("punctuation right after a citation stays on its line (no break before '.')", () => {
    renderThread();
    const glue = citation(3).parentElement as HTMLElement;
    expect(glue.className).toContain("whitespace-nowrap");
    expect(glue.textContent).toBe("[3].");
    expect(screen.getByTestId("text").textContent).toBe(
      "I measured 7% of body height [3]. Your posture held [4]. Ignore [E9], [e3], [E0] and [3].",
    );
  });

  it("without a model every citation is its raw text", () => {
    renderThread(null);
    const text = screen.getByTestId("text");
    expect(within(text).queryAllByRole("button")).toHaveLength(0);
    expect(text.textContent).toBe(TEXT);
  });
});

describe("CitePin and CitedValue", () => {
  it("names: a measurement states number, label, value and band; a key frame its name and time", () => {
    renderThread();
    const pins = Array.from(thread().querySelectorAll("[data-slot='cite-pin']"));
    expect(pins.map((p) => p.getAttribute("aria-label"))).toEqual([NAMES.E1, NAMES.E4]);
    expect(citedValue().getAttribute("aria-label")).toBe(NAMES.E3);
    expect(citedValue().tagName).toBe("BUTTON");
  });

  it("a pin has the 18px pin look and a 44px hit area below 768px", () => {
    renderThread();
    const pin = pinOf("E1");
    expect(pin.getAttribute("type")).toBe("button");
    expect(classesOf(pin)).toEqual(expect.arrayContaining(["relative", "max-md:after:absolute", "max-md:after:-inset-[13px]"]));
    expect(classesOf(pin.querySelector("[data-slot='pin']")!)).toContain("size-[18px]");
    // No class removes the global focus ring.
    expect(classesOf(pin)).not.toContain("outline-none");
  });

  it("a key with no target: the plain pin if numbered, else nothing", () => {
    renderThread();
    const plain = Array.from(thread().querySelectorAll("[data-slot='pin']")).filter((p) => !p.closest("button"));
    expect(plain.map((p) => p.textContent)).toEqual(["8"]);
    expect(within(thread()).queryByRole("button", { name: /Evidence 8/ })).toBeNull();
  });

  it("the panel's pins use the target names", () => {
    renderThread();
    expect(within(aside()).getByRole("button", { name: NAMES.E1 })).toBeTruthy();
    expect(within(aside()).getByRole("button", { name: NAMES.E2 })).toBeTruthy();
  });
});

// --------------------------------------------------------------------------- activation by viewport

describe("at 1344px and wider: the panel", () => {
  it.each([
    ["click", async (user: ReturnType<typeof userEvent.setup>, el: HTMLElement) => user.click(el)],
    [
      "Enter",
      async (user: ReturnType<typeof userEvent.setup>, el: HTMLElement) => {
        el.focus();
        await user.keyboard("{Enter}");
      },
    ],
    [
      "Space",
      async (user: ReturnType<typeof userEvent.setup>, el: HTMLElement) => {
        el.focus();
        await user.keyboard(" ");
      },
    ],
  ])("%s on a citation: the card shows that measurement, aria-current, scrolled into view; no drawer", async (_, act_) => {
    const user = userEvent.setup();
    renderThread();
    await act_(user, citation(4));
    const card = cardOf(aside());
    expect(card.getAttribute("data-entry")).toBe("E4");
    expect(card.getAttribute("aria-current")).toBe("true");
    expect(classesOf(card)).toEqual(expect.arrayContaining(["outline-2", "outline-evidence-teal"]));
    await waitFor(() => expect(scrolled).toHaveBeenCalled());
    expect(scrolled.mock.contexts.at(-1)).toBe(card);
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("citing the same key again scrolls again", async () => {
    const user = userEvent.setup();
    renderThread();
    await user.click(citation(3));
    await waitFor(() => expect(scrolled).toHaveBeenCalled());
    const calls = scrolled.mock.calls.length;
    await user.click(citation(3));
    await waitFor(() => expect(scrolled.mock.calls.length).toBeGreaterThan(calls));
  });

  it("a measurement pin switches the card; a key-frame pin lights the frame (3px outline outside), no sheet", async () => {
    const user = userEvent.setup();
    renderThread();
    await user.click(pinOf("E4"));
    expect(cardOf(aside()).getAttribute("data-entry")).toBe("E4");

    await user.click(pinOf("E1"));
    const frame = within(aside()).getByRole("button", { name: NAMES.E1 });
    expect(frame.getAttribute("aria-current")).toBe("true");
    expect(classesOf(frame.querySelector("[data-slot='key-frame-box']")!)).toEqual(
      expect.arrayContaining(["outline-[3px]", "outline-offset-[3px]", "outline-evidence-teal"]),
    );
    expect(screen.queryByRole("dialog")).toBeNull();
    const pin = pinOf("E1");
    expect(pin.getAttribute("data-lit")).toBe("true");
    expect(classesOf(pin)).toEqual(expect.arrayContaining(["outline-2", "outline-offset-2", "outline-evidence-teal"]));
  });

  it("the cited value activates like a pin and is tinted while lit", async () => {
    const user = userEvent.setup();
    renderThread();
    await user.click(citation(4));
    const value = citedValue();
    expect(value.getAttribute("data-lit")).toBeNull();
    await user.click(value);
    expect(cardOf(aside()).getAttribute("data-entry")).toBe("E3");
    expect(value.getAttribute("data-lit")).toBe("true");
    expect(classesOf(value)).toContain("bg-evidence-tint");
    expect(classesOf(citation(3))).toContain("bg-evidence-tint");
  });
});

describe("at 768–1343px: the drawer", () => {
  beforeEach(() => stubMedia(1100));

  it("a citation opens the drawer at the item; Esc closes it and focus returns to the citation", async () => {
    const user = userEvent.setup();
    renderThread();
    const three = citation(4);
    await user.click(three);
    const drawer = await screen.findByRole("dialog", { name: "Evidence" });
    const card = cardOf(drawer);
    expect(card.getAttribute("data-entry")).toBe("E4");
    expect(card.getAttribute("aria-current")).toBe("true");
    await waitFor(() => expect(scrolled.mock.contexts).toContain(card));
    await waitFor(() => expect(drawer.contains(document.activeElement)).toBe(true));
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(document.activeElement).toBe(three));
  });

  it("the close button closes it and focus returns to the citation", async () => {
    const user = userEvent.setup();
    renderThread();
    const three = citation(3);
    await user.click(three);
    const drawer = await screen.findByRole("dialog", { name: "Evidence" });
    await user.click(within(drawer).getByRole("button", { name: "Close evidence" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(document.activeElement).toBe(three));
  });

  it("the selection stays lit after the drawer closes, until another item is activated", async () => {
    const user = userEvent.setup();
    renderThread();
    await user.click(citation(3));
    await screen.findByRole("dialog", { name: "Evidence" });
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(citation(3).getAttribute("data-lit")).toBe("true");
    expect(citedValue().getAttribute("data-lit")).toBe("true");

    await user.click(citation(4));
    await screen.findByRole("dialog", { name: "Evidence" });
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(citation(3).getAttribute("data-lit")).toBeNull();
    expect(citation(4).getAttribute("data-lit")).toBe("true");
  });

  it("focus moved inside the drawer: Esc still returns it to the citation", async () => {
    const user = userEvent.setup();
    renderThread();
    const four = citation(4);
    // A pointer click that does not focus the button (Safari): focus is elsewhere when the overlay
    // opens, so only the stored opener can bring it back to the citation.
    screen.getByRole("button", { name: "light E3 and E5" }).focus();
    fireEvent.click(four);
    const drawer = await screen.findByRole("dialog", { name: "Evidence" });
    await waitFor(() => expect(drawer.contains(document.activeElement)).toBe(true));
    await user.tab();
    await user.tab();
    expect(drawer.contains(document.activeElement)).toBe(true);
    expect(document.activeElement).not.toBe(four);
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(document.activeElement).toBe(four));
  });

  it("opened from the chip afterwards, focus returns to the chip, not to an old citation", async () => {
    const user = userEvent.setup();
    renderThread();
    await user.click(citation(3));
    await screen.findByRole("dialog", { name: "Evidence" });
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    const chip = screen.getByRole("button", { name: "Evidence · 5" });
    await user.click(chip);
    await screen.findByRole("dialog", { name: "Evidence" });
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(document.activeElement).toBe(chip));
  });
});

describe("below 768px: the tray", () => {
  beforeEach(() => stubMedia(390));

  it("a citation opens the tray at the item, its row scrolled to it", async () => {
    const user = userEvent.setup();
    renderThread();
    await user.click(citation(4));
    const tray = await screen.findByRole("dialog", { name: "Evidence · pinned live" });
    const card = tray.querySelector("[data-slot='measurement-card'][aria-current='true']")!;
    expect(card.getAttribute("data-entry")).toBe("E4");
    await waitFor(() => expect(scrolled.mock.contexts).toContain(card));
    // Opening at the item is instant: a smooth scroll is cut short when the sheet moves focus in.
    const call = scrolled.mock.contexts.indexOf(card);
    expect(scrolled.mock.calls[call][0]).toMatchObject({ inline: "nearest", behavior: "auto" });
    // Focus goes to the title, not the row's first entry (whose focus would scroll the row back).
    await waitFor(() => expect(document.activeElement?.textContent).toBe("Evidence · pinned live"));
  });

  it("focus moved inside the tray: Esc returns it to the citation", async () => {
    const user = userEvent.setup();
    renderThread();
    const four = citation(4);
    // A pointer click that does not focus the button (Safari): focus is elsewhere when the overlay
    // opens, so only the stored opener can bring it back to the citation.
    screen.getByRole("button", { name: "light E3 and E5" }).focus();
    fireEvent.click(four);
    const tray = await screen.findByRole("dialog", { name: "Evidence · pinned live" });
    await waitFor(() => expect(tray.contains(document.activeElement)).toBe(true));
    await user.tab();
    expect(tray.contains(document.activeElement)).toBe(true);
    expect(document.activeElement).not.toBe(four);
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(document.activeElement).toBe(four));
  });
});

describe("overlayReturnFocus", () => {
  it("returns the citing element while it is in the document, else true", async () => {
    const user = userEvent.setup();
    const probe: { returnFocus: () => HTMLElement | true } = { returnFocus: () => true };
    function Probe() {
      const { overlayReturnFocus } = useEvidence();
      useEffect(() => {
        probe.returnFocus = overlayReturnFocus;
      }, [overlayReturnFocus]);
      return null;
    }
    function Opener({ show }: { show: boolean }) {
      const { cite } = useEvidence();
      return show ? (
        <button type="button" onClick={(event) => cite("E3", event.currentTarget)}>
          opener
        </button>
      ) : null;
    }
    const tree = (show: boolean) => (
      <EvidenceProvider>
        <Register model={MODEL} />
        <Opener show={show} />
        <Probe />
      </EvidenceProvider>
    );
    const { rerender } = render(tree(true));
    const opener = screen.getByRole("button", { name: "opener" });
    await user.click(opener);
    expect(probe.returnFocus()).toBe(opener);
    act(() => rerender(tree(false)));
    expect(opener.isConnected).toBe(false);
    expect(probe.returnFocus()).toBe(true);
  });
});

// --------------------------------------------------------------------------- lit pins and motion

describe("lit pins (Epic 6 hand-off)", () => {
  it("setLitPins lights several keys without changing the selection", async () => {
    const user = userEvent.setup();
    renderThread();
    await user.click(citation(4));
    await user.click(screen.getByRole("button", { name: "light E3 and E5" }));
    expect(citation(3).getAttribute("data-lit")).toBe("true");
    expect(citation(4).getAttribute("data-lit")).toBe("true");
    expect(citedValue().getAttribute("data-lit")).toBe("true");
    expect(cardOf(aside()).getAttribute("data-entry")).toBe("E4");
  });

  it("no pulse or animation class on lit elements", async () => {
    const user = userEvent.setup();
    renderThread();
    await user.click(citation(3));
    for (const el of thread().querySelectorAll("[data-lit]")) {
      expect(classesOf(el).some((c) => /animate|transition|pulse/.test(c))).toBe(false);
    }
  });
});

describe("scroll motion", () => {
  it("smooth without reduced motion", async () => {
    const user = userEvent.setup();
    renderThread();
    await user.click(citation(3));
    await waitFor(() => expect(scrolled).toHaveBeenCalled());
    expect(scrolled.mock.calls.at(-1)![0]).toEqual({ block: "nearest", inline: "nearest", behavior: "smooth" });
  });

  it("instant under prefers-reduced-motion: reduce", async () => {
    stubMedia(1344, true);
    const user = userEvent.setup();
    renderThread();
    await user.click(citation(3));
    await waitFor(() => expect(scrolled).toHaveBeenCalled());
    expect(scrolled.mock.calls.at(-1)![0]).toEqual({ block: "nearest", inline: "nearest", behavior: "auto" });
  });
});

describe("page unmount", () => {
  it("clears the selection and the lit pins", async () => {
    const user = userEvent.setup();
    function Toggle({ show }: { show: boolean }) {
      return show ? <Register model={MODEL} /> : null;
    }
    function Probe() {
      const { selected, litPins } = useEvidence();
      return <output data-testid="probe">{`${selected ?? "-"}|${litPins.join(",")}`}</output>;
    }
    function Controls() {
      const { cite, setLitPins } = useEvidence();
      return (
        <button type="button" onClick={() => (cite("E3"), setLitPins(["E5"]))}>
          go
        </button>
      );
    }
    const { rerender } = render(
      <EvidenceProvider>
        <Toggle show />
        <Controls />
        <Probe />
      </EvidenceProvider>,
    );
    await user.click(screen.getByRole("button", { name: "go" }));
    expect(screen.getByTestId("probe").textContent).toBe("E3|E5");
    act(() =>
      rerender(
        <EvidenceProvider>
          <Toggle show={false} />
          <Controls />
          <Probe />
        </EvidenceProvider>,
      ),
    );
    expect(screen.getByTestId("probe").textContent).toBe("-|");
  });
});

// --------------------------------------------------------------------------- Story 6.6: lit entries

function LightOnMount({ keys }: { keys: readonly string[] }) {
  const { model, setLitPins } = useEvidence();
  const ready = model !== null;
  useEffect(() => {
    if (ready) setLitPins(keys);
  }, [ready, keys, setLitPins]);
  return null;
}

const LIT_KEYS = ["E2", "E3"] as const;

function renderLit() {
  return render(
    <EvidenceProvider>
      <Register model={MODEL} />
      <EvidenceChip />
      <LightOnMount keys={LIT_KEYS} />
      <EvidencePanel />
    </EvidenceProvider>,
  );
}

const PULSE = "motion-safe:animate-lit-pulse";

describe("lit entries in the Evidence panel, drawer and tray (Story 6.6)", () => {
  it.each([
    ["panel", 1344],
    ["drawer", 1000],
    ["tray", 390],
  ] as const)("%s: the lit frame and measurement carry data-lit, a teal outline and one pulse; others not", async (where, w) => {
    stubMedia(w);
    const user = userEvent.setup();
    renderLit();
    let root: HTMLElement;
    if (where === "panel") {
      root = aside();
    } else {
      await user.click(document.querySelector<HTMLElement>("[data-slot='evidence-chip']")!);
      root = await screen.findByRole("dialog");
    }
    const frame = root.querySelector<HTMLElement>("[data-slot='evidence-entry'][data-entry='E2']")!;
    const card = root.querySelector<HTMLElement>("[data-slot='measurement-card'][data-entry='E3']")!;
    // The pulse moves the teal outline: on the card itself, on the frame's image box.
    expect(classesOf(card)).toContain(PULSE);
    expect(frame.querySelector(`[class*="animate-lit-pulse"]`)).not.toBeNull();
    for (const el of [frame, card]) {
      expect(el.getAttribute("data-lit")).toBe("true");
      // Lit is not selected.
      expect(el.getAttribute("aria-current")).toBeNull();
    }
    expect(classesOf(card)).toContain("outline-evidence-teal");
    expect(frame.querySelector("[class*='outline-evidence-teal']")).not.toBeNull();
    const unlit = root.querySelector<HTMLElement>("[data-slot='evidence-entry'][data-entry='E1']")!;
    expect(unlit.hasAttribute("data-lit")).toBe(false);
    expect(classesOf(unlit)).not.toContain(PULSE);
    expect(unlit.querySelector("[class*='outline-evidence-teal']")).toBeNull();
  });

  it("a lit row in 'n more measurements' is lit too", async () => {
    const user = userEvent.setup();
    render(
      <EvidenceProvider>
        <Register model={MODEL} />
        <LightOnMount keys={["E4"]} />
        <EvidencePanel />
      </EvidenceProvider>,
    );
    await user.click(within(aside()).getByRole("button", { name: /more measurements/ }));
    const row = aside().querySelector<HTMLElement>("[data-slot='more-measurement'][data-entry='E4']")!;
    expect(row.getAttribute("data-lit")).toBe("true");
    expect(classesOf(row)).toEqual(expect.arrayContaining(["bg-evidence-tint", "outline-evidence-teal", PULSE]));
    const other = aside().querySelector<HTMLElement>("[data-slot='more-measurement'][data-entry='E5']")!;
    expect(other.hasAttribute("data-lit")).toBe(false);
  });

  it.each([
    ["panel", 1344],
    ["tray", 390],
  ] as const)("no pulse under prefers-reduced-motion: reduce (%s), still lit", async (where, w) => {
    stubMedia(w, true);
    const user = userEvent.setup();
    renderLit();
    let root: HTMLElement;
    if (where === "panel") {
      root = aside();
    } else {
      await user.click(document.querySelector<HTMLElement>("[data-slot='evidence-chip']")!);
      root = await screen.findByRole("dialog");
    }
    const lit = Array.from(root.querySelectorAll<HTMLElement>("[data-lit]"));
    expect(lit.length).toBeGreaterThanOrEqual(2);
    for (const el of lit) {
      expect(classesOf(el).some((c) => /animate|pulse/.test(c))).toBe(false);
      expect(el.querySelector(`[class*="animate"]`)).toBeNull();
    }
  });

  it.each([false, true])("a lit dashed-box entry (no frame, or its image failed) is lit; reduced motion %s", (reduce) => {
    stubMedia(1344, reduce);
    const { entries, count, subtitle, targets } = MODEL;
    const model: EvidenceModel = { entries, count, subtitle, targets };
    render(
      <EvidenceProvider>
        <Register model={model} />
        <LightOnMount keys={LIT_KEYS} />
        <EvidencePanel />
      </EvidenceProvider>,
    );
    // E2's image fails: it falls back to the dashed box.
    fireEvent.error(aside().querySelector("[data-entry='E2'] img")!);
    for (const key of LIT_KEYS) {
      const box = aside().querySelector<HTMLElement>(`[data-slot='evidence-entry'][data-entry='${key}']`)!;
      expect(box.hasAttribute("data-frame")).toBe(false);
      expect(box.getAttribute("data-lit")).toBe("true");
      expect(classesOf(box)).toEqual(expect.arrayContaining(["bg-evidence-tint", "outline-evidence-teal"]));
      if (reduce) expect(classesOf(box).some((c) => /animate|pulse/.test(c))).toBe(false);
      else expect(classesOf(box)).toContain(PULSE);
    }
    const unlit = aside().querySelector<HTMLElement>("[data-slot='evidence-entry'][data-entry='E4']")!;
    expect(unlit.hasAttribute("data-lit")).toBe(false);
    expect(classesOf(unlit)).not.toContain("bg-evidence-tint");
  });

  it("InlineCitation raised={false} is not raised", () => {
    render(
      <EvidenceProvider>
        <Register model={MODEL} />
        <p data-testid="foot">
          <InlineCitation evidenceKey="E3" raw="[3]" raised={false} />
        </p>
      </EvidenceProvider>,
    );
    const button = within(screen.getByTestId("foot")).getByRole("button");
    expect(button.textContent).toBe("[3]");
    expect(classesOf(button)).not.toContain("-top-[7px]");
    expect(classesOf(button)).toContain("text-evidence-teal");
  });
});
