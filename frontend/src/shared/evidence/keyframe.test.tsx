// The key frame (Story 4.4): fit, overlay per role, caption, alt text, image fallback, the frame
// sheet (activation, close, focus return, replacing the drawer/tray) and the cited outline.
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { OverlayItem } from "@/shared/api";

import {
  EvidenceChip,
  EvidencePanel,
  EvidenceProvider,
  type EvidenceFrame,
  type EvidenceModel,
  fitRect,
  frameTime,
  KeyFrame,
  keyFrameAlt,
  useRegisterEvidence,
} from ".";

const classesOf = (el: Element) => el.getAttribute("class")?.split(/\s+/) ?? [];

// --------------------------------------------------------------------------- fixtures

const P = (x: number, y: number) => ({ x, y });
const seg = (role: OverlayItem["role"], a: { x: number; y: number }, b: { x: number; y: number }, style: "solid" | "dashed" = "solid"): OverlayItem => ({
  kind: "segment",
  role,
  start: a,
  end: b,
  style,
});
const dot = (x: number, y: number): OverlayItem => ({
  kind: "point",
  role: "pose",
  at: P(x, y),
  style: "solid",
  joint: "l_hip",
  visibility: 0.9,
  ring: false,
});
const hip = (x: number, y: number): OverlayItem => ({
  kind: "point",
  role: "hip",
  at: P(x, y),
  style: "solid",
  joint: "mid_hip",
  visibility: 0.9,
  ring: true,
});

const ADDRESS_OVERLAY: OverlayItem[] = [
  seg("address_line", P(0.4, 0), P(0.4, 1), "dashed"),
  seg("pose", P(0.5, 0.2), P(0.4, 0.5)),
  seg("pose", P(0.4, 0.5), P(0.45, 0.8)),
  dot(0.5, 0.2),
  dot(0.4, 0.5),
  dot(0.45, 0.8),
  hip(0.4, 0.5),
];
const IMPACT_OVERLAY: OverlayItem[] = [
  seg("ghost", P(0.5, 0.2), P(0.4, 0.5), "dashed"),
  seg("address_line", P(0.4, 0), P(0.4, 1), "dashed"),
  seg("pose", P(0.55, 0.2), P(0.48, 0.5)),
  dot(0.55, 0.2),
  hip(0.48, 0.5),
  { kind: "arrow", role: "dimension", start: P(0.4, 0.5), end: P(0.48, 0.5), style: "solid", label: "+7% of body height" },
];
const TOP_OVERLAY: OverlayItem[] = [
  seg("pose", P(0.5, 0.2), P(0.4, 0.5)),
  { kind: "polyline", role: "backswing_path", points: [P(0.5, 0.6), P(0.4, 0.3), P(0.45, 0.1)], style: "solid" },
  { kind: "polyline", role: "downswing_path", points: [P(0.45, 0.1), P(0.55, 0.4), P(0.5, 0.6)], style: "dashed" },
];

const IMPACT_FRAME: EvidenceFrame = {
  src: "/api/analyses/a1/keyframes/impact",
  width: 1080,
  height: 1920,
  overlay: IMPACT_OVERLAY,
  name: "Impact frame",
  time: "2.07 s",
  alt: "Impact frame, 2.07 s. Body lines.",
};
const ADDRESS_FRAME: EvidenceFrame = {
  ...IMPACT_FRAME,
  src: "/api/analyses/a1/keyframes/address",
  overlay: ADDRESS_OVERLAY,
  name: "Address frame",
  time: "0.53 s",
  alt: "Address frame, 0.53 s. Body lines.",
};

const RESULT_MODEL: EvidenceModel = {
  subtitle: "3 pins",
  peek: false,
  entries: [
    { kind: "pin", key: "E1", layout: "frame", n: 1, label: "Address frame", frame: ADDRESS_FRAME },
    { kind: "pin", key: "E2", layout: "frame", n: 2, label: "Impact frame", frame: IMPACT_FRAME },
    { kind: "pin", key: "E3", layout: "measurement", n: 3, label: "Hip movement toward the ball" },
  ],
};

// --------------------------------------------------------------------------- viewport stub (as in evidence.test.tsx)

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
});

function Register({ model }: { model: EvidenceModel }) {
  useRegisterEvidence(model);
  return null;
}

function renderArea(model: EvidenceModel) {
  return render(
    <EvidenceProvider>
      <Register model={model} />
      <EvidenceChip />
      <main>
        <p>thread</p>
      </main>
      <EvidencePanel />
    </EvidenceProvider>,
  );
}

// --------------------------------------------------------------------------- pure helpers

describe("fitRect", () => {
  it("portrait: full height, centred horizontally, never cropped", () => {
    const fit = fitRect(1080, 1920);
    expect(fit.height).toBeCloseTo(360);
    expect(fit.width).toBeCloseTo(202.5);
    expect(fit.x).toBeCloseTo((322 - 202.5) / 2);
    expect(fit.y).toBeCloseTo(0);
  });

  it("landscape: full width, centred vertically, never cropped", () => {
    const fit = fitRect(1920, 1080);
    expect(fit.width).toBeCloseTo(322);
    expect(fit.height).toBeCloseTo(181.125);
    expect(fit.x).toBeCloseTo(0);
    expect(fit.y).toBeCloseTo((360 - 181.125) / 2);
  });

  it("a missing size fills the box", () => {
    expect(fitRect(0, 0)).toEqual({ x: 0, y: 0, width: 322, height: 360 });
  });
});

describe("frameTime", () => {
  it("formats the event time with two decimals; no t_ms, no time", () => {
    expect(frameTime(2070)).toBe("2.07 s");
    expect(frameTime(530)).toBe("0.53 s");
    expect(frameTime(null)).toBeUndefined();
    expect(frameTime(undefined)).toBeUndefined();
  });
});

describe("keyFrameAlt", () => {
  it("address: body lines, ringed hip and the dashed address line", () => {
    expect(keyFrameAlt({ name: "Address frame", time: "0.53 s", overlay: ADDRESS_OVERLAY })).toBe(
      "Address frame, 0.53 s. Body lines, hip ringed, dashed line through the address hip.",
    );
  });

  it("impact: adds the dashed address pose and the measurement the arrow shows, verbatim", () => {
    expect(
      keyFrameAlt({
        name: "Impact frame",
        time: "2.07 s",
        overlay: IMPACT_OVERLAY,
        measurementLabel: "Hip movement toward the ball",
      }),
    ).toBe(
      "Impact frame, 2.07 s. Body lines, hip ringed, dashed line through the address hip, address pose dashed. " +
        "Hip movement toward the ball: +7% of body height, measured from the dashed address line.",
    );
  });

  it("top: the hand path, backswing solid and downswing dashed; no time without t_ms", () => {
    expect(keyFrameAlt({ name: "Top frame", overlay: TOP_OVERLAY })).toBe(
      "Top frame. Body lines, hand path: backswing solid, downswing dashed.",
    );
  });

  it("an empty overlay names the frame only", () => {
    expect(keyFrameAlt({ name: "Top frame", time: "1.20 s", overlay: [] })).toBe("Top frame, 1.20 s.");
  });
});

// --------------------------------------------------------------------------- the component

describe("KeyFrame", () => {
  it("letterboxes the JPEG on key-frame ground in a 322:360 box, the overlay on one viewBox", () => {
    const { container } = render(<KeyFrame {...IMPACT_FRAME} />);
    const box = container.querySelector("[data-slot='key-frame-box']")!;
    expect(classesOf(box)).toEqual(expect.arrayContaining(["aspect-[322/360]", "bg-keyframe-ground", "rounded-frame"]));
    const img = box.querySelector("img")!;
    expect(img.getAttribute("src")).toBe("/api/analyses/a1/keyframes/impact");
    expect(img.getAttribute("alt")).toBe("Impact frame, 2.07 s. Body lines.");
    expect(classesOf(img)).toContain("object-contain");
    const svg = box.querySelector("svg")!;
    expect(svg.getAttribute("viewBox")).toBe("0 0 322 360");
    expect(svg.getAttribute("aria-hidden")).toBe("true");
    // No spinner or progress while the JPEG loads.
    expect(container.querySelector("[role='progressbar'], [data-slot='spinner'], .animate-spin")).toBeNull();
  });

  it("maps a normalised point to ox + x·w, oy + y·h", () => {
    const { container } = render(<KeyFrame {...IMPACT_FRAME} overlay={[hip(0.5, 0.25)]} />);
    const fit = fitRect(1080, 1920);
    const ring = container.querySelector("[data-overlay='hip'] circle")!;
    expect(Number(ring.getAttribute("cx"))).toBeCloseTo(fit.x + 0.5 * fit.width, 1);
    expect(Number(ring.getAttribute("cy"))).toBeCloseTo(fit.y + 0.25 * fit.height, 1);
  });

  it("draws each role with its DESIGN.md stroke, dash and opacity", () => {
    const { container } = render(<KeyFrame {...IMPACT_FRAME} overlay={[...IMPACT_OVERLAY, ...TOP_OVERLAY.slice(1)]} />);
    const q = (s: string) => container.querySelector(`[data-overlay='${s}']`)!;
    const all = (s: string) => Array.from(container.querySelectorAll(`[data-overlay='${s}']`));

    const capsules = all("capsule");
    expect(capsules).toHaveLength(1); // one per pose segment
    expect(capsules[0].getAttribute("stroke-width")).toBe("21");
    expect(capsules[0].getAttribute("stroke-linecap")).toBe("round");
    expect(classesOf(capsules[0])).toEqual(expect.arrayContaining(["stroke-ghost-body", "opacity-[.17]"]));

    const skeleton = q("skeleton");
    expect(skeleton.getAttribute("stroke-width")).toBe("3.4");
    expect(skeleton.getAttribute("stroke-linejoin")).toBe("round");
    expect(classesOf(skeleton)).toContain("stroke-body-line");

    const dotEl = q("dot");
    expect(dotEl.getAttribute("r")).toBe("5.6");
    expect(dotEl.getAttribute("stroke-width")).toBe("2.6");
    expect(classesOf(dotEl)).toEqual(expect.arrayContaining(["fill-keyframe-ground", "stroke-body-line"]));

    const [ring, hipDot] = Array.from(q("hip").querySelectorAll("circle"));
    expect(ring.getAttribute("r")).toBe("13");
    expect(ring.getAttribute("stroke-width")).toBe("2");
    expect(classesOf(ring)).toContain("opacity-80");
    expect(hipDot.getAttribute("r")).toBe("6.5");

    const line = q("address_line");
    expect(line.getAttribute("stroke-dasharray")).toBe("9 7");
    expect(line.getAttribute("stroke-width")).toBe("2.4");
    expect(classesOf(line)).toEqual(expect.arrayContaining(["stroke-paper", "opacity-75"]));

    const ghost = q("ghost");
    expect(ghost.getAttribute("stroke-dasharray")).toBe("7 6");
    expect(ghost.getAttribute("stroke-width")).toBe("2.4");
    expect(classesOf(ghost)).toEqual(expect.arrayContaining(["stroke-body-line", "opacity-40"]));

    const arrow = q("dimension");
    arrow.querySelectorAll("line, path").forEach((el) => expect(el.getAttribute("stroke-width")).toBe("3"));
    expect(arrow.querySelector("path")).not.toBeNull(); // the arrowhead
    expect(q("dimension-label").textContent).toBe("+7% of body height");

    expect(q("backswing_path").getAttribute("stroke-dasharray")).toBeNull();
    expect(q("backswing_path").getAttribute("stroke-width")).toBe("2.4");
    expect(q("downswing_path").getAttribute("stroke-dasharray")).toBe("7 6");

    // Never teal inside the overlay; no graph paper, axes or ticks.
    expect(container.querySelector("[data-slot='key-frame-overlay']")!.innerHTML).not.toMatch(/teal/);
    expect(container.querySelector("[data-slot='key-frame-overlay'] pattern")).toBeNull();
  });

  it("skips an unknown role or kind", () => {
    const odd = [
      { kind: "segment", role: "club", start: P(0, 0), end: P(1, 1), style: "solid" },
      { kind: "circle", role: "pose", at: P(0.5, 0.5) },
    ] as unknown as OverlayItem[];
    const { container } = render(<KeyFrame {...IMPACT_FRAME} overlay={odd} />);
    expect(container.querySelector("[data-slot='key-frame-overlay']")!.children).toHaveLength(0);
  });

  it("captions the name in frame-label and the time in mono meta; no time without one", () => {
    const { container, rerender } = render(<KeyFrame {...IMPACT_FRAME} />);
    const caption = container.querySelector("figcaption")!;
    expect(classesOf(within(caption).getByText("Impact frame"))).toContain("type-frame-label");
    expect(classesOf(within(caption).getByText("2.07 s"))).toContain("type-mono-meta");
    rerender(<KeyFrame {...IMPACT_FRAME} time={undefined} />);
    expect(container.querySelector("figcaption")!.textContent).toBe("Impact frame");
  });
});

// --------------------------------------------------------------------------- entries, sheet, outline

describe("key frame entries", () => {
  it("the panel shows the frames with pins and captions, the measurement as a 3.7 entry", () => {
    const { container } = renderArea(RESULT_MODEL);
    const aside = container.querySelector("aside")!;
    const frames = aside.querySelectorAll("[data-slot='evidence-entry'][data-frame]");
    expect(frames).toHaveLength(2);
    const impact = within(aside).getByRole("button", { name: "Evidence 2, impact frame" });
    expect(impact.querySelector("[data-slot='pin']")!.textContent).toBe("2");
    expect(impact.querySelector("img")!.getAttribute("alt")).toBe("Impact frame, 2.07 s. Body lines.");
    expect(impact.getAttribute("aria-describedby")).toBe(impact.querySelector("img")!.id);
    const measurement = within(aside).getByRole("button", { name: "Evidence 3, hip movement toward the ball" });
    expect(measurement.hasAttribute("data-frame")).toBe(false);
  });

  it("an image error falls back to the dashed box with the pin and the frame label", () => {
    const { container } = renderArea(RESULT_MODEL);
    const aside = container.querySelector("aside")!;
    const img = within(aside).getByRole("button", { name: "Evidence 2, impact frame" }).querySelector("img")!;
    fireEvent.error(img);
    const fallback = within(aside).getByRole("button", { name: "Evidence 2, impact frame" });
    expect(fallback.hasAttribute("data-frame")).toBe(false);
    expect(fallback.querySelector("img")).toBeNull();
    expect(classesOf(fallback)).toEqual(expect.arrayContaining(["border-dashed", "bg-paper"]));
    expect(fallback.querySelector("[data-slot='pin']")!.textContent).toBe("2");
    expect(within(fallback).getByText("Impact frame")).toBeTruthy();
  });

  it.each([
    ["click", async (user: ReturnType<typeof userEvent.setup>, el: HTMLElement) => user.click(el)],
    ["Enter", async (user: ReturnType<typeof userEvent.setup>, el: HTMLElement) => {
      el.focus();
      await user.keyboard("{Enter}");
    }],
    ["Space", async (user: ReturnType<typeof userEvent.setup>, el: HTMLElement) => {
      el.focus();
      await user.keyboard(" ");
    }],
  ])("%s on a frame selects it and opens the larger sheet with the same overlay", async (_, activate) => {
    const user = userEvent.setup();
    const { container } = renderArea(RESULT_MODEL);
    const aside = container.querySelector("aside")!;
    const impact = within(aside).getByRole("button", { name: "Evidence 2, impact frame" });
    await activate(user, impact);
    const sheet = await screen.findByRole("dialog", { name: "Impact frame" });
    expect(classesOf(sheet)).toContain("md:max-w-[480px]");
    expect(sheet.querySelector("img")!.getAttribute("src")).toBe(IMPACT_FRAME.src);
    expect(sheet.querySelector("[data-overlay='dimension-label']")!.textContent).toBe("+7% of body height");
    const panelOverlay = impact.querySelector("[data-slot='key-frame-overlay']")!.innerHTML;
    expect(sheet.querySelector("[data-slot='key-frame-overlay']")!.innerHTML).toBe(panelOverlay);
    expect(impact.getAttribute("aria-current")).toBe("true");
  });

  it("the cited frame gets the 3px teal outline outside it; the measurement keeps the 3.7 style", async () => {
    const user = userEvent.setup();
    const { container } = renderArea(RESULT_MODEL);
    const aside = container.querySelector("aside")!;
    const impact = within(aside).getByRole("button", { name: "Evidence 2, impact frame" });
    await user.click(impact);
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    const box = impact.querySelector("[data-slot='key-frame-box']")!;
    expect(classesOf(box)).toEqual(
      expect.arrayContaining(["outline-[3px]", "outline-offset-[3px]", "outline-evidence-teal"]),
    );
    const address = within(aside).getByRole("button", { name: "Evidence 1, address frame" });
    expect(classesOf(address.querySelector("[data-slot='key-frame-box']")!)).not.toContain("outline-[3px]");
    const measurement = within(aside).getByRole("button", { name: "Evidence 3, hip movement toward the ball" });
    await user.click(measurement);
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(classesOf(measurement)).toEqual(expect.arrayContaining(["bg-evidence-tint", "outline-2"]));
  });

  it("Esc closes the sheet and focus returns to the frame; a scrim tap closes it too", async () => {
    const user = userEvent.setup();
    const { container } = renderArea(RESULT_MODEL);
    const aside = container.querySelector("aside")!;
    const impact = within(aside).getByRole("button", { name: "Evidence 2, impact frame" });
    await user.click(impact);
    const sheet = await screen.findByRole("dialog", { name: "Impact frame" });
    await waitFor(() => expect(sheet.contains(document.activeElement)).toBe(true));
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(document.activeElement).toBe(impact));

    await user.click(impact);
    await screen.findByRole("dialog", { name: "Impact frame" });
    await user.click(document.querySelector("[data-slot='sheet-scrim']")!);
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    // Focus after an outside press: Base UI returns it only where `focus({ preventScroll })` is
    // supported, which jsdom does not report; the browser check covers it.
  });

  it("from the drawer: the drawer closes, the sheet opens, and focus returns to the chip", async () => {
    stubWidth(1024);
    const user = userEvent.setup();
    renderArea(RESULT_MODEL);
    const chip = screen.getByRole("button", { name: "Evidence · 3" });
    await user.click(chip);
    const drawer = await screen.findByRole("dialog", { name: "Evidence" });
    await user.click(within(drawer).getByRole("button", { name: "Evidence 1, address frame" }));
    const sheet = await screen.findByRole("dialog", { name: "Address frame" });
    await waitFor(() => expect(screen.queryByRole("dialog", { name: "Evidence" })).toBeNull());
    expect(screen.getAllByRole("dialog")).toEqual([sheet]);
    await waitFor(() => expect(sheet.contains(document.activeElement)).toBe(true));
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(document.activeElement).toBe(chip));
  });

  it("from the phone tray: the tray closes first and the sheet replaces it", async () => {
    stubWidth(390);
    const user = userEvent.setup();
    renderArea(RESULT_MODEL);
    const chip = screen.getByRole("button", { name: "Evidence · 3" });
    await user.click(chip);
    const tray = await screen.findByRole("dialog", { name: "Evidence · pinned live" });
    await user.click(within(tray).getByRole("button", { name: "Evidence 2, impact frame" }));
    const sheet = await screen.findByRole("dialog", { name: "Impact frame" });
    await waitFor(() => expect(screen.queryByRole("dialog", { name: "Evidence · pinned live" })).toBeNull());
    expect(screen.getAllByRole("dialog")).toEqual([sheet]);
    expect(chip.getAttribute("aria-expanded")).toBe("false");
    await waitFor(() => expect(sheet.contains(document.activeElement)).toBe(true));
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(document.activeElement).toBe(chip));
  });

  it("the sheet stays open across a breakpoint change", async () => {
    const user = userEvent.setup();
    const { container } = renderArea(RESULT_MODEL);
    await user.click(within(container.querySelector("aside")!).getByRole("button", { name: "Evidence 2, impact frame" }));
    await screen.findByRole("dialog", { name: "Impact frame" });
    resize(1024);
    expect(screen.getByRole("dialog", { name: "Impact frame" })).toBeTruthy();
  });
});
